#!/bin/zsh
set -eu
base="$(cd "$(dirname "$0")" && pwd)"
entry="$base/review_start.py"
[[ -f "$entry" ]] || entry="$base/../tools/jewel/review_start.py"
app="${BLENDER:-}"
if [[ -z "$app" ]]; then
    for path in "/Applications/Blender.app" "$HOME/Applications/Blender.app" "/Applications/Blender 5.2.app"; do
        if [[ -x "$path/Contents/MacOS/Blender" ]]; then
            app="$path/Contents/MacOS/Blender"
            break
        fi
    done
fi
if [[ -z "$app" ]]; then
    app="$(command -v blender || true)"
fi
if [[ ! -x "$app" ]]; then
    bundle="$(osascript -e 'POSIX path of (choose file of type {"com.apple.application-bundle"} with prompt "Choose Blender 5.2")')" || exit 1
    app="$bundle/Contents/MacOS/Blender"
fi
if [[ ! -x "$app" ]]; then
    echo 'Set BLENDER to the Blender 5.2 executable or install the add-on from the included ZIP.'
    exit 1
fi
exec "$app" --factory-startup --disable-autoexec "$base/Soul.blend" --python "$entry"
