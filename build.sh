#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
output_dir="$root/dist"
hdf_output="$output_dir/hdf5-import-linux.oxt"
calendar_output="$output_dir/calc-calendar.oxt"
hdf_temporary="$hdf_output.tmp"
calendar_temporary="$calendar_output.tmp"

if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--force" ]; }; then
    echo "Kullanim: $0 [--force]" >&2
    exit 2
fi
for output in "$hdf_output" "$calendar_output"; do
    if [ -e "$output" ] && [ "${1:-}" != "--force" ]; then
        echo "Cikti zaten mevcut: $output. Yeniden olusturmak icin --force kullanin." >&2
        exit 1
    fi
done

trap 'rm -f "$hdf_temporary" "$calendar_temporary"' EXIT HUP INT TERM
mkdir -p "$output_dir"
python3 - "$root" "$hdf_temporary" "$calendar_temporary" <<'PY'
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(sys.argv[1])
hdf_files = ("META-INF/manifest.xml", "Addons.xcu", "description.xml", "hdf_import.py", "hdf_worker.py")
with ZipFile(sys.argv[2], "w", ZIP_DEFLATED) as archive:
    for name in hdf_files:
        archive.write(root / "extension" / name, name)

calendar_files = ("META-INF/manifest.xml", "Addons.xcu", "Jobs.xcu", "description.xml", "calc_calendar.py", "calendar_core.py")
with ZipFile(sys.argv[3], "w", ZIP_DEFLATED) as archive:
    for name in calendar_files:
        archive.write(root / "calendar-extension" / name, name)
PY
python3 "$root/pycalc-extension/build.py"
mv -f "$hdf_temporary" "$hdf_output"
mv -f "$calendar_temporary" "$calendar_output"
echo "Olusturuldu: $hdf_output"
echo "Olusturuldu: $calendar_output"
echo "Olusturuldu: $output_dir/calc-python-functions.oxt"
