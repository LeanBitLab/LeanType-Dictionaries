#!/bin/bash
# Usage: replay.sh WORDS.txt OUT.txt  - types each word + space + Enter into the focused Waydroid text field, dumps the field once at the end.
# The field must be an empty throwaway note with the keyboard (right language) active.
W=${WAYDROID:-192.168.240.112:5555}; i=0; n=$(wc -l < "$1")
# preflight: refuse to type unless the keyboard has its dictionary and the note is empty (a run without the dictionary is worthless)
adb -s $W shell rm -f /sdcard/u.xml </dev/null; adb -s $W shell uiautomator dump /sdcard/u.xml </dev/null >/dev/null 2>&1
X=$(adb -s $W shell cat /sdcard/u.xml </dev/null)
if echo "$X" | grep -qiE 'Download [A-Za-z]+ dic'; then echo "ABORT: toolbar asks to download a dictionary; the base dictionary is not installed" >&2; exit 1; fi
if ! echo "$X" | grep -q 'text="Insert text here"'; then echo "ABORT: the note is not empty (or not focused)" >&2; exit 1; fi
cmd=""; while read -u 3 w; do cmd="$cmd input text $w; input keyevent 62; input keyevent 66; sleep 0.5;"; i=$((i+1)); if [ $((i%10)) -eq 0 ]; then adb -s $W shell "$cmd" </dev/null; cmd=""; echo "PROGRESS word $i/$n"; fi; done 3< "$1"
[ -n "$cmd" ] && adb -s $W shell "$cmd" </dev/null
for try in 1 2 3 4 5 6; do sleep 2; adb -s $W shell rm -f /sdcard/u.xml </dev/null; adb -s $W shell uiautomator dump /sdcard/u.xml </dev/null >/dev/null 2>&1; adb -s $W shell ls /sdcard/u.xml </dev/null >/dev/null 2>&1 && break; done
adb -s $W shell cat /sdcard/u.xml </dev/null | grep -o '<node index="0" text="[^"]*"[^>]*EditText' | sed 's/^<node index="0" text="//; s/" resource.*//; s/&#10;/\n/g' > "$2"
echo "lines: $(wc -l < "$2") of $n"
