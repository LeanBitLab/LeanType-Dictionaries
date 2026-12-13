#!/bin/bash
# Push the built main dictionary and 3.5 MB overlay to the debug keyboard (its DevDictImporter installs them on next start).
# Usage: push_dev.sh LANG...   (WAYDROID=ip:port or another adb serial; PKG overrides the debug package)
cd "$(dirname "$0")/.."
S=${WAYDROID:-192.168.240.112:5555}; PKG=${PKG:-com.leanbitlab.leantype.debug}; base=/sdcard/Android/data/$PKG/files/devdicts
for l in "$@"; do
  m=arms/${l}_mainfull/main_$l.dict; o=arms/${l}35/main_$l/main_$l/main_$l
  [ -s $m ] && [ -s $o.body ] || { echo "$l: not built" >&2; exit 1; }
  d=${l/_/-}; [ $l = en ] && d=en-US   # the app keeps US English in its own folder, which wins over "en"
  adb -s $S shell "mkdir -p $base/$d/ngram.dict" || exit 1
  adb -s $S push $m $base/$d/main_leantype_user.dict >/dev/null && adb -s $S push $o.header $base/$d/ngram.dict/ngram.dict.header >/dev/null &&
    adb -s $S push $o.body $base/$d/ngram.dict/ngram.dict.body >/dev/null || exit 1
  echo "pushed $l ($(stat -c %s $m) + $(stat -c %s $o.body) bytes)"
done
adb -s $S shell am force-stop $PKG; adb -s $S shell monkey -p $PKG -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; for i in 1 2 3 4 5 6 7 8; do sleep 2; adb -s $S shell "[ -d $base ]" || break; done
adb -s $S shell "[ -d $base ]" && echo "WARNING: devdicts not consumed; restart the keyboard" || echo "imported"
adb -s $S shell ime set $PKG/helium314.keyboard.latin.LatinIME
