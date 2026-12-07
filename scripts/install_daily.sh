#!/bin/bash
# Installs a daily macOS job (launchd) that runs the forward-test checker at 05:45 local time,
# just after Binance's daily candle closes (00:00 UTC = 05:30 India time).
# If the Mac is asleep at that time, macOS runs it when it wakes up.
# Remove it any time with: scripts/uninstall_daily.sh
set -euo pipefail
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.tmrobo.forward.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$PROJECT/forward"
cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.tmrobo.forward</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PROJECT/.venv/bin/python</string><string>-m</string><string>tmrobo.forward</string>
  </array>
  <key>WorkingDirectory</key><string>$PROJECT</string>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>5</integer><key>Minute</key><integer>45</integer></dict>
  <key>StandardOutPath</key><string>$PROJECT/forward/daily.log</string>
  <key>StandardErrorPath</key><string>$PROJECT/forward/daily.log</string>
</dict>
</plist>
PLIST
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Installed: runs daily at 05:45. Log: $PROJECT/forward/daily.log"
