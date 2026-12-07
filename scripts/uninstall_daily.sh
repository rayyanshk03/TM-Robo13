#!/bin/bash
# Removes the daily forward-test job installed by install_daily.sh.
PLIST="$HOME/Library/LaunchAgents/com.tmrobo.forward.plist"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
rm -f "$PLIST"
echo "Removed the daily job."
