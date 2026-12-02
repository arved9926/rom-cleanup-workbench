#!/bin/sh
# fix_case_twins.sh - joins folders and files whose names differ only in upper and lower case
# (mame and MAME, "Qix (USA).zip" and "QIX (USA).zip").
#
# Windows cannot keep such names apart on a network drive: it shows the files of one with the size or
# date of the other and reads one in place of the other. Run this on the NAS itself (Linux), where the
# names count as two.
#
#   sh fix_case_twins.sh ROMS_FOLDER            shows what would happen; changes nothing
#   sh fix_case_twins.sh --apply ROMS_FOLDER    does it
#
# What it does, folder by folder, all the way down:
#   - Folders: the one with the fewest capital letters stays (mame before MAME); the contents of the
#     others are moved into it, and the empty folders are removed.
#   - Files with the same content: one stays (again the one with the fewest capitals); the others are
#     moved to ROMS_FOLDER/.case-twins/, keeping their path. Nothing is deleted: when all is well,
#     delete that folder yourself.
#   - Files with different content: both stay; the others get " [2]" (" [3]" ...) before the
#     extension, so that Windows can tell them apart.
#   - A file and a folder of the same name: the file gets " [2]".
# Hidden names (starting with ".") are left alone. Only POSIX sh, find-free; runs with busybox too.

set -u

APPLY=0
if [ "${1:-}" = "--apply" ]; then
    APPLY=1
    shift
fi
if [ $# -ne 1 ] || [ ! -d "$1" ]; then
    echo "Usage: sh $0 [--apply] ROMS_FOLDER" >&2
    exit 2
fi
ROOT=${1%/}
[ -n "$ROOT" ] || ROOT=/
QUARANTINE="$ROOT/.case-twins"
TAB=$(printf '\t')
CHANGES=0

say() {
    if [ "$APPLY" -eq 1 ]; then
        printf '%s\n' "$*"
    else
        printf '[dry run] %s\n' "$*"
    fi
    CHANGES=$((CHANGES + 1))
}

relative() {
    case $1 in
        "$ROOT"/*) printf '%s' "${1#"$ROOT"/}" ;;
        *) printf '%s' "$1" ;;
    esac
}

# A free name for $1 in its folder: "name [2].ext", "name [3].ext" ... (compared without case).
free_name() {
    _dir=${1%/*}
    _base=${1##*/}
    case $_base in
        ?*.*) _stem=${_base%.*}; _ext=.${_base##*.} ;;
        *) _stem=$_base; _ext= ;;
    esac
    _n=2
    while :; do
        _candidate="$_stem [$_n]$_ext"
        if ! taken "$_dir" "$_candidate"; then
            printf '%s' "$_candidate"
            return
        fi
        _n=$((_n + 1))
    done
}

# Whether folder $1 holds a name equal to $2 without regard to case.
taken() {
    for _entry in "$1"/* "$1"/.[!.]* "$1"/..?*; do
        [ -e "$_entry" ] || [ -L "$_entry" ] || continue
        printf '%s
' "${_entry##*/}"
    done | awk -v want="$2" 'tolower($0) == tolower(want) { found = 1 } END { exit !found }'
}

# Moves file $1 out of the way, into the quarantine folder, keeping its path.
quarantine() {
    _target="$QUARANTINE/$(relative "$1")"
    say "same content as $(relative "$2"): moving $(relative "$1") to .case-twins/"
    if [ "$APPLY" -eq 1 ]; then
        mkdir -p "${_target%/*}" && mv -- "$1" "$_target"
    fi
}

# Renames $1 to a free " [n]" name in its folder.
rename_apart() {
    _new=$(free_name "$1")
    say "different content: renaming $(relative "$1") to $_new"
    [ "$APPLY" -eq 1 ] && mv -- "$1" "${1%/*}/$_new"
}

# Moves the contents of folder $1 into folder $2 (same name except for case), then removes $1.
merge_into() {
    say "moving the contents of $(relative "$1") into $(relative "$2")"
    [ "$APPLY" -eq 1 ] || return 0
    for _entry in "$1"/* "$1"/.[!.]* "$1"/..?*; do
        [ -e "$_entry" ] || [ -L "$_entry" ] || continue
        _name=${_entry##*/}
        _there="$2/$_name"
        if [ ! -e "$_there" ] && [ ! -L "$_there" ]; then
            mv -- "$_entry" "$_there"  # twins in other spellings are joined when $2 is gone through
        elif [ -d "$_entry" ] && [ ! -L "$_entry" ] && [ -d "$_there" ] && [ ! -L "$_there" ]; then
            merge_into "$_entry" "$_there"
        elif [ -f "$_entry" ] && [ -f "$_there" ] && cmp -s -- "$_entry" "$_there"; then
            quarantine "$_entry" "$_there"
        else
            _new=$(free_name "$_there")
            say "different content: $(relative "$_entry") goes in as $_new"
            mv -- "$_entry" "$2/$_new"
        fi
    done
    rmdir -- "$1" 2>/dev/null || say "could not remove $(relative "$1") (not empty)"
}

# Joins the twins in folder $1, then goes into each of its folders. $2 = "again": the second pass over a
# folder after joining (merged contents may bring new twins with them); there is no third.
fix_folder() {
    # One line per name: lower case, number of capitals, name; sorted, the fewest capitals first.
    _groups=$(
        for _entry in "$1"/*; do
            [ -e "$_entry" ] || [ -L "$_entry" ] || continue
            printf '%s\n' "${_entry##*/}"
        done | awk -v OFS="$TAB" '{ caps = gsub(/[A-Z]/, "&"); print tolower($0), caps, $0 }' |
            sort -t "$TAB" -k1,1 -k2,2n -k3,3 |
            awk -F "$TAB" '{ count[$1]++; line[NR] = $0; key[NR] = $1 }
                           END { for (i = 1; i <= NR; i++) if (count[key[i]] > 1) print line[i] }'
    )
    if [ -n "$_groups" ]; then
        _last_key=
        _keeper=
        printf '%s\n' "$_groups" | {
            while IFS="$TAB" read -r _key _caps _name; do
                _path="$1/$_name"
                if [ "$_key" != "$_last_key" ]; then
                    _last_key=$_key
                    _keeper=$_path
                    continue
                fi
                if [ -d "$_keeper" ] && [ ! -L "$_keeper" ] && [ -d "$_path" ] && [ ! -L "$_path" ]; then
                    merge_into "$_path" "$_keeper"
                elif [ -f "$_keeper" ] && [ -f "$_path" ]; then
                    if cmp -s -- "$_keeper" "$_path"; then
                        quarantine "$_path" "$_keeper"
                    else
                        rename_apart "$_path"
                    fi
                elif [ -f "$_path" ]; then
                    rename_apart "$_path"  # a file named like a folder
                else
                    rename_apart "$_keeper"  # the folder stays, the file moves aside
                    _keeper=$_path
                fi
            done
            echo "$CHANGES" > "$COUNT_FILE"
        }
        CHANGES=$(cat "$COUNT_FILE")
        if [ "$APPLY" -eq 1 ] && [ "${2:-}" != again ]; then
            fix_folder "$1" again
            return
        fi
    fi
    for _entry in "$1"/*; do
        if [ -d "$_entry" ] && [ ! -L "$_entry" ]; then
            fix_folder "$_entry"
        fi
    done
}

COUNT_FILE=$(mktemp) || exit 1
trap 'rm -f "$COUNT_FILE"' EXIT
fix_folder "$ROOT"
if [ "$CHANGES" -eq 0 ]; then
    echo "No names that differ only in upper and lower case."
elif [ "$APPLY" -eq 1 ]; then
    echo "Done: $CHANGES change(s). Files with the same content are in $QUARANTINE; delete it when all is well."
    echo "Then scan the changed platforms in the Rom Cleanup Workbench again."
else
    echo "$CHANGES change(s) planned. Nothing was changed; run again with --apply to do it."
fi
