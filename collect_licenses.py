"""Collect license notices for the bundled Windows reader."""
import importlib.metadata
from pathlib import Path
import sys

destination = Path(sys.argv[1])
destination.mkdir(parents=True, exist_ok=True)
for name in ("h5py", "numpy", "pyinstaller"):
    distribution = importlib.metadata.distribution(name)
    files = [
        file for file in distribution.files or ()
        if any(part.endswith(".dist-info") for part in file.parts)
        and ("licenses" in file.parts or file.name.lower().startswith(("license", "copying")))
        and distribution.locate_file(file).is_file()
    ]
    if not files:
        raise RuntimeError(f"No license files found for {name}")
    with (destination / f"{name}.txt").open("w", encoding="utf-8") as output:
        for file in files:
            output.write(f"\n===== {file} =====\n\n")
            output.write(distribution.locate_file(file).read_text(encoding="utf-8"))
            output.write("\n")

base = Path(sys.base_prefix)
python_license = next((base / name for name in ("LICENSE.txt", "LICENSE_PYTHON.txt") if (base / name).is_file()), None)
if python_license is None:
    libreoffice_license = base.parent.parent / "license.txt"
    if not libreoffice_license.is_file() or "PYTHON SOFTWARE FOUNDATION LICENSE" not in libreoffice_license.read_text(encoding="utf-8"):
        raise RuntimeError(f"No Python license file found in {base} or {libreoffice_license}")
    python_license = libreoffice_license
(destination / "python.txt").write_text(python_license.read_text(encoding="utf-8"), encoding="utf-8")
