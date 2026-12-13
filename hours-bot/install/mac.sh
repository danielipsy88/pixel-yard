#!/bin/bash
# התקנה במק: יוצר שירות (launchd) שרץ כשהמחשב נדלק / מתעורר, וכל שעה אחר כך.
# הרצה מהטרמינל, מתוך התיקייה hours-bot:   bash install/mac.sh
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
NODE="$(command -v node || true)"
[ -z "$NODE" ] && { echo 'לא נמצא Node.js. התקן מ-https://nodejs.org (גרסת LTS) ונסה שוב.'; exit 1; }
[ -f "$DIR/.env" ] || { echo 'חסר קובץ .env. העתק את .env.example ל-.env ומלא את הפרטים.'; exit 1; }

cd "$DIR" && npm ci && npx playwright install chromium
mkdir -p "$DIR/debug"
PLIST="$HOME/Library/LaunchAgents/com.hoursbot.fill.plist"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.hoursbot.fill</string>
  <key>ProgramArguments</key><array>
    <string>$NODE</string><string>--env-file-if-exists=.env</string><string>src/local.js</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>3600</integer>
  <key>StandardOutPath</key><string>$DIR/debug/log.txt</string>
  <key>StandardErrorPath</key><string>$DIR/debug/log.txt</string>
</dict></plist>
PL
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "מותקן! ירוץ כשהמחשב נדלק וכל שעה. יומן: $DIR/debug/log.txt"
echo "להסרה: launchctl unload \"$PLIST\" && rm \"$PLIST\""
