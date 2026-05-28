#!/bin/bash
cd "$(dirname "$0")"

echo ""
echo "  yt-dlp frontend"
echo "  ─────────────────────────────────"
echo "  Open: http://localhost:5200"
echo "  Stop: Ctrl+C"
echo ""

python3 app.py &
sleep 2
open http://localhost:5200
wait
