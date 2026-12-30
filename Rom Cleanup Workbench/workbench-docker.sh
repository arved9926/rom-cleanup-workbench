#!/bin/sh
# Starts the terminal version of Rom Cleanup Workbench in its Docker container (Merkliste 99, 189).
#
#   sudo sh workbench-docker.sh [-m FOLDER]... [-r FOLDER]... [FOLDER]
#
# FOLDER: the folder to open (a game repository or a collection); without it the program opens the
#         one opened last. -m FOLDER: one more folder the container may see, such as the folder that
#         holds the collections and their game repository. -r FOLDER: the same, but it can only be read,
#         for the collection itself. Every folder is seen under its own path, so that the paths the
#         database keeps stay the same from one start to the next.
#
# If the connection breaks, the program goes on: call the script again and it shows the program as it was.
#
# The settings stay in ~/.rom-cleanup-workbench of the user who calls sudo (WORKBENCH_CONFIG to change);
# the program runs with that user's id and groups, so the golden copy and the exports belong to that user,
# not root. WORKBENCH_IMAGE: another image, such as one built with rebuild-container.sh.
set -eu

VERSION=0.55.2  # the same as in workbench_version.py; container.yml checks it
IMAGE="${WORKBENCH_IMAGE:-ghcr.io/arved9926/rom-cleanup-workbench:$VERSION}"
NAME="${WORKBENCH_NAME:-rom-cleanup-workbench}"
USER_ID="${SUDO_UID:-$(id -u)}"
GROUP_ID="${SUDO_GID:-$(id -g)}"
if [ -n "${SUDO_USER:-}" ]; then
    HOME_DIR=$(eval echo "~$SUDO_USER")
else
    HOME_DIR="$HOME"
fi
CONFIG="${WORKBENCH_CONFIG:-$HOME_DIR/.rom-cleanup-workbench}"

usage() {
    echo "usage: sudo sh $0 [-m FOLDER]... [-r FOLDER]... [FOLDER]" >&2
    exit 2
}

absolute() {  # the folder's full path, or an error
    if [ ! -d "$1" ]; then
        echo "not a folder: $1" >&2
        exit 2
    fi
    path=$(cd "$1" && pwd -P)
    case "$path" in
        *:*) echo "Docker cannot take a folder with a colon in its name: $path" >&2; exit 2 ;;
        /) echo "not the whole disk: name a folder" >&2; exit 2 ;;
    esac
    printf '%s\n' "$path"
}

FOLDERS=""  # one per line, to give none twice: Docker refuses that
MOUNTS=""   # the values of -v, one per line
add_mount() {  # folder, "" or ":ro"
    case "$FOLDERS
" in
        *"
$1
"*) return 0 ;;
    esac
    FOLDERS="$FOLDERS
$1"
    MOUNTS="$MOUNTS
$1:$1$2"
}

while getopts m:r:h option; do
    case "$option" in
        m) folder=$(absolute "$OPTARG"); add_mount "$folder" "" ;;
        r) folder=$(absolute "$OPTARG"); add_mount "$folder" ":ro" ;;
        *) usage ;;
    esac
done
shift $((OPTIND - 1))
[ $# -le 1 ] || usage
OPEN=""
if [ $# -eq 1 ]; then
    OPEN=$(absolute "$1")
    add_mount "$OPEN" ""
fi

if [ ! -t 0 ] || [ ! -t 1 ]; then
    echo "The terminal version needs a terminal: start this script in an SSH session." >&2
    exit 2
fi

show() {
    set -- exec -it "$NAME" workbench
    [ -n "$OPEN" ] && set -- "$@" "$OPEN"
    exec docker "$@"
}

RUNNING=$(docker container inspect -f '{{.State.Running}}' "$NAME" 2>/dev/null || true)
if [ "$RUNNING" = true ]; then
    echo "The program is still running and is shown again. New folders count only after it was closed." >&2
    show
fi
[ -z "$RUNNING" ] || docker rm "$NAME" >/dev/null  # left over, for example from a power cut

mkdir -p "$CONFIG"
if [ -n "${SUDO_UID:-}" ]; then
    chown "$USER_ID:$GROUP_ID" "$CONFIG"
fi

# The docker command line, built up in "$@" (sh has no arrays).
set -- run -d --rm --init --name "$NAME" --hostname "$(hostname 2>/dev/null || echo nas)" \
    --user "$USER_ID:$GROUP_ID"
# --user leaves out the further groups: a folder open to one of them only would be closed
for group in $(id -G ${SUDO_USER:+"$SUDO_USER"}); do
    [ "$group" = "$GROUP_ID" ] || set -- "$@" --group-add "$group"
done
set -- "$@" -v "$CONFIG:/config"
[ -n "${LANG:-}" ] && set -- "$@" -e "LANG=$LANG"
# the time zone of the NAS: without it the container counts in UTC, and scan times are an hour or two off
[ -f /etc/localtime ] && set -- "$@" -v /etc/localtime:/etc/localtime:ro
OLD_IFS="$IFS"
IFS='
'
set -f  # names such as "Mario [USA]" are no patterns
for folder in $MOUNTS; do
    [ -n "$folder" ] && set -- "$@" -v "$folder"
done
set +f
IFS="$OLD_IFS"
docker "$@" "$IMAGE" once >/dev/null  # fetches the image the first time
show
