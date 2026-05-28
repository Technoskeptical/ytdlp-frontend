# yt-dlp / frontend

A clean, dark-themed web UI for [yt-dlp](https://github.com/yt-dlp/yt-dlp) — paste a URL, pick a folder, set your options, and download. No more memorizing command-line flags.

<img width="1327" height="861" alt="ytdlp-frontend-screenshot" src="https://github.com/user-attachments/assets/f1d37470-2670-47e7-8b51-c46357a48d7f" />


---

## Features

- Paste any URL supported by yt-dlp (YouTube, Vimeo, Twitter/X, and [1,000+ more](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md))
- Output format selector: MP4, MKV, 720p, 480p, MP3, M4A
- Folder browser to pick your download destination
- Customizable filename template
- Rate limiting
- Cookie extraction from Firefox, Chrome, Safari, Brave, or Edge (useful for age-gated or private content)
- Toggle options: single video vs. full playlist, subtitles, auto-generated subtitles, embed subtitles, embed thumbnail, embed metadata, SponsorBlock segment removal, skip HLS streams (fixes YouTube 403 loops), verbose output
- Live streaming output console with progress bar
- One-click **Update to Stable** and **Update to Nightly** buttons
- Exit button that closes the browser tab and terminates the server

---

## Requirements

- Python 3.10 or higher
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) installed via pip or Homebrew
- Flask (`pip install flask`)
- macOS (the Exit button uses `osascript`; everything else is cross-platform)

---

## Installation

### 1. Clone the repo

```bash
git clone https://github.com/Technoskeptical/ytdlp-frontend.git
cd ytdlp-frontend
```

### 2. Install dependencies

```bash
pip3 install flask yt-dlp
```

> **macOS note:** If you get an `ImportError` mentioning `pyexpat` or `libexpat`, run:
> ```bash
> brew install expat
> brew link expat --force
> ```
> Then retry the pip install. This is caused by a mismatch between Homebrew's Python builds and the `libexpat` version bundled with macOS.

### 3. Launch

```bash
bash launch.command
```

Or double-click `launch.command` in Finder. The app will open in your browser at `http://localhost:5200` after a short delay.

> **First launch on macOS:** If you get a permissions error double-clicking the file, run this once in Terminal:
> ```bash
> chmod +x launch.command
> xattr -d com.apple.quarantine launch.command
> ```

---

## Usage

1. Paste a video or playlist URL into the **Source URL** field
2. Choose a **destination folder** using the Browse button or by typing a path
3. Select your preferred **output format** (MP4, MP3, etc.)
4. Toggle any options you need
5. Click **Download**

Output streams live to the console. If a download fails with a YouTube 403 error, a **Retry with Browser Cookies** button will appear automatically — clicking it sets cookies from Firefox and enables the **Skip HLS** option, which resolves most YouTube 403 issues.

---

## Updating yt-dlp

Use the buttons in the top bar:

- **Update to Stable** — installs the latest stable release via pip
- **Update to Nightly** — installs the latest nightly/pre-release via pip

Both stream output to the console so you can see what's happening.

---

## License

MIT — see [LICENSE](LICENSE) for details.

---

*Built with Flask. Inspired by the need to never type `--merge-output-format mp4` again.*
