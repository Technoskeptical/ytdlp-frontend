import os
import subprocess
import threading
import queue
import json
import shutil
from flask import Flask, render_template, request, jsonify, Response, stream_with_context

app = Flask(__name__)

# Per-session download output queues
download_queues = {}
download_lock = threading.Lock()

def find_ytdlp():
    """Find yt-dlp executable in common locations."""
    candidates = [
        shutil.which("yt-dlp"),
        "/usr/local/bin/yt-dlp",
        "/opt/homebrew/bin/yt-dlp",
        os.path.expanduser("~/.local/bin/yt-dlp"),
        "/usr/bin/yt-dlp",
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return "yt-dlp"  # fallback: hope it's on PATH


@app.route("/")
def index():
    home = os.path.expanduser("~")
    downloads = os.path.join(home, "Downloads")
    default_folder = downloads if os.path.isdir(downloads) else home
    return render_template("index.html", default_folder=default_folder)


@app.route("/browse", methods=["POST"])
def browse():
    """List subdirectories for the folder browser."""
    data = request.json or {}
    path = data.get("path", os.path.expanduser("~"))
    path = os.path.expanduser(path)
    if not os.path.isdir(path):
        return jsonify({"error": "Not a directory", "path": path}), 400

    try:
        entries = []
        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            if os.path.isdir(full) and not name.startswith("."):
                entries.append(name)
        parent = os.path.dirname(path) if path != "/" else None
        return jsonify({"path": path, "entries": entries, "parent": parent})
    except PermissionError:
        return jsonify({"error": "Permission denied", "path": path}), 403


@app.route("/download", methods=["POST"])
def start_download():
    data = request.json or {}
    url = data.get("url", "").strip()
    folder = data.get("folder", os.path.expanduser("~/Downloads")).strip()
    options = data.get("options", {})

    if not url:
        return jsonify({"error": "No URL provided"}), 400
    if not os.path.isdir(folder):
        return jsonify({"error": f"Destination folder does not exist: {folder}"}), 400

    session_id = threading.get_ident().__str__() + str(id(data))
    q = queue.Queue()
    with download_lock:
        download_queues[session_id] = q

    def run_download():
        ytdlp = find_ytdlp()
        cmd = [ytdlp]

        # Format / conversion
        fmt = options.get("format", "best")
        if fmt == "mp4":
            cmd += ["-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "--merge-output-format", "mp4"]
        elif fmt == "mp3":
            cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
        elif fmt == "m4a":
            cmd += ["-x", "--audio-format", "m4a"]
        elif fmt == "best_video":
            cmd += ["-f", "bestvideo+bestaudio/best", "--merge-output-format", "mkv"]
        elif fmt == "720p":
            cmd += ["-f", "bestvideo[height<=720]+bestaudio/best[height<=720]",
                    "--merge-output-format", "mp4"]
        elif fmt == "480p":
            cmd += ["-f", "bestvideo[height<=480]+bestaudio/best[height<=480]",
                    "--merge-output-format", "mp4"]
        # else: "best" = default, no extra flags

        # Subtitles
        if options.get("subs"):
            cmd += ["--write-subs", "--sub-langs", "en"]
        if options.get("auto_subs"):
            cmd += ["--write-auto-subs", "--sub-langs", "en"]
        if options.get("embed_subs"):
            cmd += ["--embed-subs"]

        # Metadata / thumbnail
        if options.get("embed_thumbnail"):
            cmd += ["--embed-thumbnail"]
        if options.get("embed_metadata"):
            cmd += ["--embed-metadata", "--add-metadata"]

        # Playlist
        if options.get("no_playlist"):
            cmd += ["--no-playlist"]
        elif options.get("playlist"):
            cmd += ["--yes-playlist"]

        # Rate limit
        rate = options.get("rate_limit", "").strip()
        if rate:
            cmd += ["-r", rate]

        # Filename template
        template = options.get("filename_template", "%(title)s.%(ext)s").strip()
        if not template:
            template = "%(title)s.%(ext)s"
        cmd += ["-o", os.path.join(folder, template)]

        # Sponsorblock
        if options.get("sponsorblock"):
            cmd += ["--sponsorblock-remove", "default"]

        # Cookies from browser
        browser = options.get("cookies_browser", "")
        if browser:
            cmd += ["--cookies-from-browser", browser]

        # Skip HLS (avoids 403 fragment loops on YouTube)
        if options.get("skip_hls"):
            cmd += ["--extractor-args", "youtube:skip=hls"]

        # Verbose
        if options.get("verbose"):
            cmd += ["--verbose"]

        cmd.append(url)

        q.put({"type": "cmd", "data": " ".join(cmd)})
        q.put({"type": "status", "data": "starting"})

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            for line in proc.stdout:
                line = line.rstrip()
                if line:
                    q.put({"type": "line", "data": line})
            proc.wait()
            if proc.returncode == 0:
                q.put({"type": "status", "data": "done"})
            else:
                q.put({"type": "status", "data": "error", "code": proc.returncode})
        except FileNotFoundError:
            q.put({"type": "line", "data": "ERROR: yt-dlp not found. Install it with: brew install yt-dlp"})
            q.put({"type": "status", "data": "error", "code": 1})
        except Exception as e:
            q.put({"type": "line", "data": f"ERROR: {str(e)}"})
            q.put({"type": "status", "data": "error", "code": 1})
        finally:
            q.put(None)  # sentinel

    t = threading.Thread(target=run_download, daemon=True)
    t.start()

    return jsonify({"session_id": session_id})


@app.route("/stream/<session_id>")
def stream(session_id):
    with download_lock:
        q = download_queues.get(session_id)
    if q is None:
        return jsonify({"error": "Unknown session"}), 404

    def generate():
        try:
            while True:
                item = q.get(timeout=120)
                if item is None:
                    yield f"data: {json.dumps({'type': 'done'})}\n\n"
                    break
                yield f"data: {json.dumps(item)}\n\n"
        except queue.Empty:
            yield f"data: {json.dumps({'type': 'timeout'})}\n\n"
        finally:
            with download_lock:
                download_queues.pop(session_id, None)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@app.route("/update", methods=["POST"])
def update_ytdlp():
    data = request.json or {}
    channel = data.get("channel", "nightly")  # "nightly" or "stable"
    session_id = "update-" + str(id(update_ytdlp))
    q = queue.Queue()
    with download_lock:
        download_queues[session_id] = q

    def run_cmd(cmd):
        lines = []
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                lines.append(line)
                q.put({"type": "line", "data": line})
        proc.wait()
        return proc.returncode, lines

    def pip_installed(lines):
        return any("pip" in l and ("installed" in l or "wheel" in l) for l in lines)

    def find_pip():
        for candidate in ["pip3", "pip"]:
            path = shutil.which(candidate)
            if path:
                return path
        return None

    def run_update():
        ytdlp = find_ytdlp()
        q.put({"type": "status", "data": "starting"})
        try:
            # First attempt: native yt-dlp updater (only meaningful for binary installs)
            native_channel = "nightly" if channel == "nightly" else "stable"
            cmd = [ytdlp, "--update-to", native_channel]
            q.put({"type": "cmd", "data": " ".join(cmd)})
            returncode, lines = run_cmd(cmd)

            if returncode == 0:
                q.put({"type": "status", "data": "done"})
                return

            # Exit code 100 = pip-managed install; fall back to pip
            if returncode == 100 or pip_installed(lines):
                pip = find_pip()
                if not pip:
                    q.put({"type": "line", "data": "ERROR: pip not found. Please update yt-dlp manually."})
                    q.put({"type": "status", "data": "error", "code": 1})
                    return
                q.put({"type": "line", "data": "\u2192 pip-managed install detected, retrying with pip..."})
                if channel == "nightly":
                    pip_cmd = [pip, "install", "-U", "--pre", "yt-dlp"]
                else:
                    pip_cmd = [pip, "install", "-U", "yt-dlp"]
                q.put({"type": "cmd", "data": " ".join(pip_cmd)})
                returncode, _ = run_cmd(pip_cmd)
                if returncode == 0:
                    q.put({"type": "status", "data": "done"})
                else:
                    q.put({"type": "status", "data": "error", "code": returncode})
                return

            q.put({"type": "status", "data": "error", "code": returncode})

        except FileNotFoundError:
            q.put({"type": "line", "data": "ERROR: yt-dlp not found."})
            q.put({"type": "status", "data": "error", "code": 1})
        except Exception as e:
            q.put({"type": "line", "data": f"ERROR: {str(e)}"})
            q.put({"type": "status", "data": "error", "code": 1})
        finally:
            q.put(None)

    threading.Thread(target=run_update, daemon=True).start()
    return jsonify({"session_id": session_id})


@app.route("/ytdlp-version")
def ytdlp_version():
    try:
        ytdlp = find_ytdlp()
        result = subprocess.run([ytdlp, "--version"], capture_output=True, text=True, timeout=5)
        return jsonify({"version": result.stdout.strip(), "path": ytdlp})
    except Exception as e:
        return jsonify({"version": None, "error": str(e)})


@app.route("/shutdown", methods=["POST"])
def shutdown():
    def kill():
        import time, signal
        time.sleep(0.3)
        subprocess.Popen([
            "osascript", "-e",
            'tell application "Terminal" to close (every window whose name contains "launch.command")'
        ])
        os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=kill, daemon=True).start()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True, port=5200, threaded=True)
