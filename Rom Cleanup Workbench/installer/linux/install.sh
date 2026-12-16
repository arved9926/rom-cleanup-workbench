#!/bin/sh
# Rom Cleanup Workbench for Linux (Merkliste 116): puts the program into the menu of the desktop and makes
# "rom-cleanup-workbench" a command, for this user only and without sudo. The program stays in this folder.
#
#   ./install.sh            set up
#   ./install.sh --remove   take the menu entry and the command away again (this folder stays)
set -eu

name=rom-cleanup-workbench
here=$(cd "$(dirname "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
bin="$HOME/.local/bin"
entry="$data/applications/$name.desktop"
icon="$data/icons/hicolor/256x256/apps/$name.png"

if [ "${1:-}" = "--remove" ]; then
    rm -f "$entry" "$icon" "$bin/$name"
    echo "Removed the menu entry and the command. The program folder $here stays; delete it yourself."
    exit 0
fi

mkdir -p "$(dirname "$entry")" "$(dirname "$icon")" "$bin"
cp "$here/$name.png" "$icon"
sed "s|^Exec=$name|Exec=\"$here/$name\"|" "$here/$name.desktop" > "$entry"
ln -sf "$here/$name" "$bin/$name"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$data/applications" || true
echo "Rom Cleanup Workbench is in the menu now; in a terminal start it with: $name"
case ":$PATH:" in
    *":$bin:"*) ;;
    *) echo "($bin is not in PATH yet: log in again, or start it with $bin/$name)" ;;
esac
