#!/bin/bash
# Build the host tool against the HeliBoardL native core. Usage: build.sh [OBJ_DIR]
set -e
JNI=${JNI:-$HOME/extra/Projects/HeliboardL/app/src/main/jni}
HERE=$(cd "$(dirname "$0")" && pwd)
OBJ=${1:-$HERE/build}
mkdir -p "$OBJ"
printf 'include NativeFileList.mk\nall:\n\t@echo $(addprefix src/,$(LATIN_IME_CORE_SRC_FILES))\n' > "$OBJ/lf.mk"
SRCS=$(make -s -f "$OBJ/lf.mk" -C "$JNI")
cd "$JNI"
for f in $SRCS; do echo "$f"; done | xargs -P2 -I{} sh -c 'o="'$OBJ'/$(echo {} | tr / _).o"; [ "$o" -nt {} ] || g++ -std=c++14 -O1 -w -DHOST_TOOL -Isrc -I${JDK:-/usr/lib/jvm/java-21-openjdk-amd64}/include -I${JDK:-/usr/lib/jvm/java-21-openjdk-amd64}/include/linux -c {} -o "$o"'
g++ -std=c++14 -O1 -w -DHOST_TOOL -Isrc -I${JDK:-/usr/lib/jvm/java-21-openjdk-amd64}/include -I${JDK:-/usr/lib/jvm/java-21-openjdk-amd64}/include/linux -c "$HERE/ldict_build.cpp" -o "$OBJ/main.o"
g++ -o "$OBJ/ldict_build" "$OBJ"/*.o
echo built "$OBJ/ldict_build"
