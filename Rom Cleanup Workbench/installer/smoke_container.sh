#!/bin/sh
# smoke_container.sh IMAGE: tries the finished image the way it is used on a NAS (container.yml).
set -eu
image=$1
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
name=rcw-smoke
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$work" 2>/dev/null || sudo rm -rf "$work"' EXIT
mkdir "$work/config" "$work/games"
chmod -R 777 "$work"
run() { docker run --rm --init --user 12345:12345 -v "$work/config:/config" -v "$here/smoke.py:/smoke.py:ro" \
    -e RCW_PROGRAM=/app --entrypoint python "$@"; }

run "$image" /smoke.py container
run -v "$work/games:/games" "$image" /smoke.py prepare /games
# the collection can only be read, as recommended
run -v "$work/games:/games" -v "$work/games/Practice:/games/Practice:ro" "$image" /app/rom_cleanup_workbench.py /games/Repository --scan-all
run -v "$work/games:/games" -v "$work/games/Practice:/games/Practice:ro" "$image" /app/rom_cleanup_workbench.py /games/Repository --yes
run -v "$work/games:/games" "$image" /smoke.py check /games

# the waiting container: the program starts, survives a lost connection and ends with docker stop
docker run -d --init --name "$name" --user 12345:12345 -v "$work/config:/config" -v "$work/games:/games" "$image" wait
script -qec "docker exec -it $name workbench /games/Repository" /dev/null </dev/null >/dev/null 2>&1 &
client=$!
sleep 10
docker exec "$name" tmux -L rcw capture-pane -p -t rcw | grep -q . || { echo "the program shows nothing"; exit 1; }
kill -9 "$client" 2>/dev/null || true
sleep 2
docker exec "$name" tmux -L rcw has-session -t rcw || { echo "the program did not survive"; exit 1; }
before=$(date +%s)
docker stop "$name" >/dev/null
[ $(($(date +%s) - before)) -lt 8 ] || { echo "docker stop had to kill it"; exit 1; }
echo "the image works"
