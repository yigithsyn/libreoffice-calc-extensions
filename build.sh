#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
output_dir="$root/dist"
output="$output_dir/hdf5-import-linux.oxt"
temporary="$output.tmp"

if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--force" ]; }; then
    echo "Kullanim: $0 [--force]" >&2
    exit 2
fi
if [ -e "$output" ] && [ "${1:-}" != "--force" ]; then
    echo "Cikti zaten mevcut: $output. Yeniden olusturmak icin --force kullanin." >&2
    exit 1
fi

trap 'rm -f "$temporary"' EXIT HUP INT TERM
mkdir -p "$output_dir"
cd "$root/extension"
python3 - "$temporary" <<'PY'
import sys
from zipfile import ZIP_DEFLATED, ZipFile

files = ("META-INF/manifest.xml", "Addons.xcu", "description.xml", "hdf_import.py", "hdf_worker.py")
with ZipFile(sys.argv[1], "w", ZIP_DEFLATED) as archive:
    for name in files:
        archive.write(name, name)
PY
mv -f "$temporary" "$output"
echo "Olusturuldu: $output"
