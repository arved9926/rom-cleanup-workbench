#!/bin/sh
# In a bare container of a distribution (appimage.yml): does the AppImage start there, scan and build a golden copy?
# No FUSE and no screen here: the window and the start by double click need a real computer.
set -eu
export APPIMAGE_EXTRACT_AND_RUN=1 ROM_CLEANUP_WORKBENCH_CONFIG=/tmp/config PYTHONUTF8=1
mkdir -p /tmp/config
app=$(ls app/*.AppImage)
"./$app" "$PWD/smoke/Repository" --scan-all
"./$app" "$PWD/smoke/Repository" --yes
[ "$(find "smoke/Repository/Golden Copy" -type f | wc -l)" -ge 10 ]
echo "starts and works"
