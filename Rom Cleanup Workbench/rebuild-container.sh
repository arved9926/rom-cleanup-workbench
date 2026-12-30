#!/bin/sh
# Builds the Docker image of Rom Cleanup Workbench anew, after a new version of the program was copied
# to the NAS. Call it from anywhere:
#
#   sh rebuild-container.sh
#
# It changes into its own folder (the program folder with the Dockerfile), asks for sudo where needed,
# builds the image rom-cleanup-workbench (WORKBENCH_IMAGE to change) and then removes the image left
# over from the build before, which no container uses any more. Settings and collections stay untouched.
set -eu

IMAGE="${WORKBENCH_IMAGE:-rom-cleanup-workbench}"
HERE=$(cd "$(dirname "$0")" && pwd -P)
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"

cd "$HERE"
if [ ! -f Dockerfile ]; then
    echo "No Dockerfile in $HERE: copy the whole program folder to the NAS." >&2
    exit 2
fi
echo "Building the image $IMAGE in $HERE ..."
# Without the stage that takes the access to ScreenScraper, which only the released image has: it needs BuildKit,
# and the Docker of a Synology comes without it.
sed -e '/ AS access$/,/^$/d' -e '/--from=access/d' Dockerfile | $SUDO docker build -t "$IMAGE" -f - .
# the old image lost its name to the new one: without a name it only takes room
$SUDO docker image prune -f >/dev/null
echo "Done. Start the program with: sh start-container.sh"
