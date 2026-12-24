#!/bin/bash
# usage: run.sh <Sensea.app> <out>
set -x
APP=$1; OUT=$2; ID=com.alimertyasar.sensea
HERE=$(cd "$(dirname "$0")" && pwd)
xcrun simctl list devices available | grep -i iphone
defaults write com.apple.iphonesimulator ConnectHardwareKeyboard -bool false
UDID=$(xcrun simctl list devices available -j | python3 -c "
import json,sys
d=[x for v in json.load(sys.stdin)['devices'].values() for x in v if x['isAvailable']]
for want in sys.argv[1].split('|'):
    for x in d:
        if x['name']==want: print(x['udid']); sys.exit()
" "$DEVICE")
xcrun simctl boot "$UDID"; xcrun simctl bootstatus "$UDID" -b
xcrun simctl ui "$UDID" appearance light
xcrun simctl install "$UDID" "$APP"
mkdir -p "$OUT"; cd "$OUT"
flow() { maestro --udid "$UDID" test "$HERE/$1" 2>&1 | tail -40 || true; xcrun simctl io "$UDID" screenshot "$OUT/end-$1.png"; }
show() { # pictures and crash reports into the job log
  set +x
  python3 "$HERE/crash.py"
  for p in "$OUT"/*.png; do
    sips -s format jpeg -s formatOptions 60 --resampleWidth 420 "$p" --out /tmp/p.jpg > /dev/null
    echo "@@SHOT $(basename "$OUT")/$(basename "$p" .png)"; base64 -i /tmp/p.jpg | fold -w 1000; echo "@@END"
  done
  set -x
}
flow 1-login.yaml; sleep 20
if ls ~/Library/Logs/DiagnosticReports/Sensea* > /dev/null 2>&1; then
  xcrun simctl spawn "$UDID" log show --last 4m --style compact --predicate 'process == "Sensea"' | grep -iE "error|fault|exception|fatal|assert" | tail -40 | cut -c1-400
  show; xcrun simctl shutdown "$UDID"; exit
fi
for f in 2-home-keyboard 3-report 4-tabs 5-piece 6-plan; do flow $f.yaml; done
data() { xcrun simctl get_app_container "$UDID" $ID data; }
xcrun simctl terminate "$UDID" $ID
before=$(data); ls -la "$before/Documents" "$before/Documents/renders"
# what iOS does on an update or a restore: the same files under a new folder name; old addresses lead nowhere
xcrun simctl install "$UDID" "$APP"
after=$(data); echo "container before: $before"; echo "container after:  $after"
store="$after/Library/Application Support/$ID/RCTAsyncLocalStorage_V1"
ls -la "$store"
python3 - "$store" "$(basename "$after")" <<'P'
import sys, pathlib
for f in pathlib.Path(sys.argv[1]).iterdir():
    s = f.read_text(); n = s.count(sys.argv[2]); print(f.name, 'own folder mentioned', n)
    f.write_text(s.replace(sys.argv[2], '00000000-0000-4000-8000-000000000000'))
P
flow 7-after-update.yaml
show
xcrun simctl shutdown "$UDID"
