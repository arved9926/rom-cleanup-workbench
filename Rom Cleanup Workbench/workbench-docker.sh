#!/bin/sh
# Starts the terminal version of Rom Cleanup Workbench in its Docker container (Merkliste 99).
#
#   sudo sh workbench-docker.sh [-m FOLDER]... [FOLDER]
#
# FOLDER: the folder to open (a game repository or a collection); without it the program opens the
#         one opened last. -m FOLDER: one more folder the container may see, such as the folder that
#         holds the collections and their game repository. Every folder is seen under its own path,
#         so that the paths the database keeps stay the same from one start to the next.
#
# The settings stay in ~/.rom-cleanup-workbench of the user who calls sudo (WORKBENCH_CONFIG to change);
# the program runs with that user's id, so the golden copy and the exports belong to that user, not root.
# WORKBENCH_IMAGE: the image (default rom-cleanup-workbench, built with
# sudo docker build -t rom-cleanup-workbench . in the program folder).
set -eu

IMAGE="${WORKBENCH_IMAGE:-rom-cleanup-workbench}"
USER_ID="${SUDO_UID:-$(id -u)}"
GROUP_ID="${SUDO_GID:-$(id -g)}"
if [ -n "${SUDO_USER:-}" ]; then
    HOME_DIR=$(eval echo "~$SUDO_USER")
else
    HOME_DIR="$HOME"
fi
CONFIG="${WORKBENCH_CONFIG:-$HOME_DIR/.rom-cleanup-workbench}"

usage() {
    echo "usage: sudo sh $0 [-m FOLDER]... [FOLDER]" >&2
    exit 2
}

absolute() {  # the folder's full path, or an error
    if [ ! -d "$1" ]; then
        echo "not a folder: $1" >&2
        exit 2
    fi
    (cd "$1" && pwd -P)
}

MOUNTS=""  # the -v options, one per line
add_mount() {
    MOUNTS="$MOUNTS
$1"
}

while getopts m:h option; do
    case "$option" in
        m) add_mount "$(absolute "$OPTARG")" ;;
        *) usage ;;
    esac
done
shift $((OPTIND - 1))
[ $# -le 1 ] || usage
OPEN=""
if [ $# -eq 1 ]; then
    OPEN=$(absolute "$1")
    add_mount "$OPEN"
fi

if [ ! -t 0 ] || [ ! -t 1 ]; then
    echo "The terminal version needs a terminal: start this script in an SSH session." >&2
    exit 2
fi

mkdir -p "$CONFIG"
if [ -n "${SUDO_UID:-}" ]; then
    chown "$USER_ID:$GROUP_ID" "$CONFIG"
fi

# The docker command line, built up in "$@" (sh has no arrays).
set -- run -it --rm --user "$USER_ID:$GROUP_ID" -v "$CONFIG:/config"
# the time zone of the NAS: without it the container counts in UTC, and scan times are an hour or two off
[ -f /etc/localtime ] && set -- "$@" -v /etc/localtime:/etc/localtime:ro
OLD_IFS="$IFS"
IFS='
'
set -f  # names such as "Mario [USA]" are no patterns
for folder in $MOUNTS; do
    [ -n "$folder" ] && set -- "$@" -v "$folder:$folder"
done
set +f
IFS="$OLD_IFS"
set -- "$@" "$IMAGE"
[ -n "$OPEN" ] && set -- "$@" "$OPEN"
exec docker "$@"
