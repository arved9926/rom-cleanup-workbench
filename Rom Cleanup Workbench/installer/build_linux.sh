#!/bin/sh
# Builds the Linux program of Rom Cleanup Workbench (Merkliste 116): a folder made by PyInstaller, packed
# as AppImage, for x86_64. It puts itself into the desktop's menu (workbench_menu.py, Merkliste 188).
#
#   sh installer/build_linux.sh [version]
#
# Build on an old Linux (Ubuntu 22.04): the program then runs on the distributions from about 2022 on.
# Needs: Python 3.10 or newer with tkinter (python3-tk), and in it PyInstaller, Textual and Pillow
# (pip install pyinstaller textual==8.2.8 pillow); PYTHON names that Python (default python3).
# The build happens in BUILD_DIR (default /tmp/rom-cleanup-workbench-build), on a Linux file system, so that
# the files keep their execute bits; appimagetool is fetched once into it, APPIMAGETOOL names another one.
# Without a version the last Git tag gives it (v0.32 -> 0.32).
# Result in installer/Output: RomCleanupWorkbench-<version>-x86_64.AppImage. Nothing of it belongs in the repository.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
program=$(dirname "$here")
python=${PYTHON:-python3}
version=${1:-}
if [ -z "$version" ]; then
    version=$(git -C "$program" describe --tags --abbrev=0 2>/dev/null | sed 's/^v//') || true
    [ -n "$version" ] || version=0.0
fi
arch=$(uname -m)
name=rom-cleanup-workbench
base=${BUILD_DIR:-/tmp/rom-cleanup-workbench-build}
work="$base/work"
dist="$base/dist"
output="$here/Output"
echo "Rom Cleanup Workbench $version ($arch)"

rm -rf "$work" "$dist"
mkdir -p "$work" "$dist" "$output"
"$python" -m PyInstaller --noconfirm --clean --distpath "$dist" --workpath "$work/pyinstaller" \
    "$here/$name-linux.spec"

# the icon (drawn by make_icon.py, Merkliste 117)
cp "$here/../icon.png" "$work/$name.png"

desktop="[Desktop Entry]
Type=Application
Name=Rom Cleanup Workbench
Comment=Clean up ROM collections and build a golden copy
Exec=$name %F
Icon=$name
Terminal=false
Categories=Utility;Game;
Actions=Tutorial;

[Desktop Action Tutorial]
Name=Tutorial
Name[fr]=Tutoriel
Name[ja]=チュートリアル
Exec=$name --tutorial"

# AppImage: the program folder, the icon and the menu entry in an AppDir
appdir="$work/AppDir"
mkdir -p "$appdir/usr/lib"
cp -a "$dist/$name" "$appdir/usr/lib/$name"
cp "$work/$name.png" "$appdir/$name.png"
printf '%s\n' "$desktop" > "$appdir/$name.desktop"
cat > "$appdir/AppRun" <<EOF
#!/bin/sh
exec "\$(dirname "\$(readlink -f "\$0")")/usr/lib/$name/$name" "\$@"
EOF
chmod +x "$appdir/AppRun"
tool=${APPIMAGETOOL:-$base/appimagetool-$arch.AppImage}
if [ ! -x "$tool" ]; then
    wget -q -O "$tool" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$arch.AppImage"
    chmod +x "$tool"
fi
appimage="$output/RomCleanupWorkbench-$version-$arch.AppImage"
# extract-and-run: also without FUSE (WSL, containers)
ARCH=$arch "$tool" --appimage-extract-and-run --no-appstream "$appdir" "$appimage"

ls -la "$appimage"
