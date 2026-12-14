#!/bin/sh
# Starts the terminal version of Rom Cleanup Workbench in its Docker container.
#
#   sh start-container.sh [-m FOLDER]... [FOLDER]
#
# The options are those of workbench-docker.sh: FOLDER is the folder to open (a game repository or a
# collection), -m FOLDER one more folder the container may see. Without options the script takes them
# from start-container.conf next to it, if there is one: one option or folder per line, # starts a
# comment, for example
#
#   -m
#   /volume1/games/Test
#
# It asks for sudo where needed; the program still runs with your user id and keeps your settings in
# your home folder. If the image is missing, run sh rebuild-container.sh first.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd -P)
IMAGE="${WORKBENCH_IMAGE:-rom-cleanup-workbench}"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"

if [ $# -eq 0 ] && [ -f "$HERE/start-container.conf" ]; then
    # one argument per line, so that folders with spaces stay whole
    OLD_IFS="$IFS"
    IFS='
'
    set -f
    for line in $(grep -v '^[[:space:]]*#' "$HERE/start-container.conf" | sed 's/[[:space:]]*$//' | tr -d '\r'); do
        [ -n "$line" ] && set -- "$@" "$line"
    done
    set +f
    IFS="$OLD_IFS"
fi

if ! $SUDO docker image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "The image $IMAGE is missing: run sh rebuild-container.sh first." >&2
    exit 2
fi
exec $SUDO sh "$HERE/workbench-docker.sh" "$@"
