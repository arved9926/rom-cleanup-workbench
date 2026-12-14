#!/bin/sh
# Builds the Linux program of Rom Cleanup Workbench (Merkliste 116): a folder made by PyInstaller, packed
# as .tar.gz (with install.sh for the menu entry) and as AppImage, for x86_64.
#
#   sh installer/build_linux.sh [version]
#
# Build on an old Linux (Ubuntu 22.04): the program then runs on the distributions from about 2022 on.
# Needs: Python 3.10 or newer with tkinter (python3-tk), and in it PyInstaller, Textual and Pillow
# (pip install pyinstaller textual==8.2.8 pillow); PYTHON names that Python (default python3).
# The build happens in BUILD_DIR (default /tmp/rom-cleanup-workbench-build), on a Linux file system, so that
# the files keep their execute bits; appimagetool is fetched once into it, APPIMAGETOOL names another one.
# Without a version the last Git tag gives it (v0.32 -> 0.32).
# Results in installer/Output: rom-cleanup-workbench-<version>-linux-x86_64.tar.gz and
# RomCleanupWorkbench-<version>-x86_64.AppImage. Nothing of it belongs in the repository.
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

# the icon: drawn here, so that no picture has to lie in the repository
"$python" - "$work/$name.png" <<'EOF'
import sys
from PIL import Image, ImageDraw, ImageFont

size = 256
icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(icon)
draw.rounded_rectangle((8, 8, size - 8, size - 8), radius=40, fill=(30, 132, 58, 255))
font = ImageFont.load_default(size=96)
draw.text((size / 2, size / 2), "RCW", font=font, fill="white", anchor="mm")
icon.save(sys.argv[1])
EOF

desktop="[Desktop Entry]
Type=Application
Name=Rom Cleanup Workbench
Comment=Clean up ROM collections and build a golden copy
Exec=$name %F
Icon=$name
Terminal=false
Categories=Utility;Game;"

# .tar.gz: the program folder, the icon, the menu entry and install.sh
package="$work/$name"
cp -a "$dist/$name" "$package"
cp "$work/$name.png" "$package/$name.png"
printf '%s\n' "$desktop" > "$package/$name.desktop"
cp "$here/linux/install.sh" "$package/install.sh"
chmod +x "$package/install.sh" "$package/$name"
tarball="$output/$name-$version-linux-$arch.tar.gz"
tar -C "$work" --owner=0 --group=0 -czf "$tarball" "$name"

# AppImage: the same folder in an AppDir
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

ls -la "$tarball" "$appimage"
