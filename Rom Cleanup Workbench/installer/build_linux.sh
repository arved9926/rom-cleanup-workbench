#!/bin/sh
# Builds the Linux program of Rom Cleanup Workbench (Merkliste 116): a folder made by PyInstaller, packed
# as AppImage, for the processor it runs on: x86_64 or aarch64 (Merkliste 189). It puts itself into the
# desktop's menu (workbench_menu.py, Merkliste 188).
#
#   sh installer/build_linux.sh [version]
#
# Build on an old Linux (Ubuntu 22.04): the program then runs on the distributions from about 2022 on.
# Needs: Python 3.10 or newer with tkinter (python3-tk), and in it PyInstaller, Textual and Pillow
# (pip install pyinstaller==6.22.3 textual==8.2.8 pillow==12.3.0, the last Pillow for Python 3.10); PYTHON names
# that Python (default python3).
# The build happens in BUILD_DIR (default /tmp/rom-cleanup-workbench-build), on a Linux file system, so that
# the files keep their execute bits; appimagetool and the start part of the AppImage
# are fetched once into it, in fixed versions with a checksum; APPIMAGETOOL and RUNTIME name others.
# Without a version the last Git tag gives it (v0.32 -> 0.32).
# Result in installer/Output: RomCleanupWorkbench-<version>-<processor>.AppImage. Nothing of it belongs in the repository.
set -eu

fetch() {  # address, file, checksum: a file that does not fit is never used
    if [ ! -f "$2" ]; then
        wget -q -O "$2.part" "$1"
        mv "$2.part" "$2"
    fi
    echo "$3  $2" | sha256sum -c - >/dev/null || { rm -f "$2"; echo "wrong checksum: $1" >&2; exit 1; }
}

page_sizes() {  # every program and library in the folder must fit pages of 16 KB (Raspberry Pi 5)
    find "$1" -type f | while IFS= read -r file; do
        readelf -lW "$file" 2>/dev/null | awk -v name="$file" '
            function hex(text,  value, i) {
                value = 0; text = tolower(substr(text, 3))
                for (i = 1; i <= length(text); i++) value = value * 16 + index("0123456789abcdef", substr(text, i, 1)) - 1
                return value
            }
            $1 == "LOAD" && hex($NF) < 16384 { bad = 1 }
            END { if (bad) print name }'
    done
}

here=$(cd "$(dirname "$0")" && pwd)
program=$(dirname "$here")
python=${PYTHON:-python3}
version=${1:-}
if [ -z "$version" ]; then
    version=$(git -C "$program" describe --tags --abbrev=0 2>/dev/null | sed 's/^v//') || true
    [ -n "$version" ] || version=0.0
fi
arch=$(uname -m)
case "$arch" in
    x86_64)
        tool_sum=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
        runtime_sum=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d ;;
    aarch64)
        tool_sum=f0837e7448a0c1e4e650a93bb3e85802546e60654ef287576f46c71c126a9158
        runtime_sum=00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444 ;;
    *) echo "No AppImage for $arch" >&2; exit 1 ;;
esac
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
if [ "$arch" = aarch64 ]; then
    bad=$(page_sizes "$dist/$name")
    [ -z "$bad" ] || { echo "These files do not start on a Raspberry Pi 5 (pages of 16 KB):" >&2; echo "$bad" >&2; exit 1; }
fi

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
tool=${APPIMAGETOOL:-$base/appimagetool-1.9.1-$arch.AppImage}
[ -n "${APPIMAGETOOL:-}" ] || fetch \
    "https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-$arch.AppImage" "$tool" "$tool_sum"
chmod +x "$tool"
runtime=${RUNTIME:-$base/runtime-20251108-$arch}
[ -n "${RUNTIME:-}" ] || fetch \
    "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-$arch" "$runtime" "$runtime_sum"
appimage="$output/RomCleanupWorkbench-$version-$arch.AppImage"
# extract-and-run: also without FUSE (WSL, containers)
ARCH=$arch "$tool" --appimage-extract-and-run --no-appstream --runtime-file "$runtime" "$appdir" "$appimage"

ls -la "$appimage"
