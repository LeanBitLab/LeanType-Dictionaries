#!/bin/bash
# Waydroid replay for one language. The throwaway note must be open; it is cleared before and after.
# Usage: replay_lang.sh LANG PICKER_Y   (PICKER_Y = tap height of the language in the keyboard picker: long-press space, 1080x2340)
cd "$(dirname "$0")/.."
l=$1; y=$2; W=${WAYDROID:-192.168.240.112:5555}; S="adb -s $W"; out=eval/$l/replay_out.txt
clear_note() { $S shell "input keycombination 113 29; input keyevent 67"; sleep 1; }
$S shell input tap 540 900; sleep 2; $S shell input swipe 540 2143 540 2143 900; sleep 2; $S shell input tap 162 $y; sleep 2
clear_note
$S exec-out screencap -p > eval/$l/replay_keyboard.png   # check the space bar label here
pipeline/replay.sh eval/$l/all_in.txt $out || exit 1
python3 pipeline/score_replay.py eval/$l $out | head -n 12
clear_note
