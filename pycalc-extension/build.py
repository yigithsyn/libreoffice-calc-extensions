#!/usr/bin/env python3
"""Build the Calc Python functions extension."""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def program_dir():
    configured = os.environ.get("LIBREOFFICE_PROGRAM_DIR")
    candidates = [Path(configured)] if configured else []

    for executable in ("soffice", "soffice.exe", "libreoffice", "libreoffice.exe"):
        path = shutil.which(executable)
        if path:
            candidates.append(Path(path).resolve().parent)

    for base in (
        os.environ.get("PROGRAMFILES"),
        os.environ.get("PROGRAMFILES(X86)"),
        os.environ.get("PROGRAMW6432"),
    ):
        if base:
            candidates.append(Path(base) / "LibreOffice" / "program")

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Programs" / "LibreOffice" / "program")

    if sys.platform == "win32":
        try:
            import winreg

            roots = (
                (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_READ),
                (
                    winreg.HKEY_LOCAL_MACHINE,
                    winreg.KEY_READ | getattr(winreg, "KEY_WOW64_32KEY", 0),
                ),
                (winreg.HKEY_CURRENT_USER, winreg.KEY_READ),
            )
            for root, access in roots:
                try:
                    with winreg.OpenKey(
                        root, r"SOFTWARE\LibreOffice\UNO\InstallPath", 0, access
                    ) as key:
                        install_path, _ = winreg.QueryValueEx(key, "")
                        candidates.append(Path(install_path) / "program")
                except OSError:
                    pass
        except ImportError:
            pass

    candidates.extend(
        (
            Path("/usr/lib/libreoffice/program"),
            Path("/usr/lib64/libreoffice/program"),
            Path("/usr/local/lib/libreoffice/program"),
        )
    )
    for candidate in candidates:
        if (candidate / "types.rdb").is_file():
            return candidate

    raise SystemExit(
        "LibreOffice types.rdb not found; set LIBREOFFICE_PROGRAM_DIR to "
        "LibreOffice's program directory."
    )


def unoidl_writer(libreoffice_program_dir):
    configured = os.environ.get("LIBREOFFICE_SDK_BIN")
    candidates = [Path(configured)] if configured else []
    candidates.extend(
        (
            libreoffice_program_dir.parent / "sdk" / "bin",
            libreoffice_program_dir / "sdk" / "bin",
            libreoffice_program_dir,
        )
    )
    for directory in candidates:
        for name in ("unoidl-write", "unoidl-write.exe"):
            executable = directory / name
            if executable.is_file():
                return executable
    for name in ("unoidl-write", "unoidl-write.exe"):
        executable = shutil.which(name)
        if executable:
            return Path(executable)

    raise SystemExit(
        "LibreOffice SDK unoidl-write not found; install the SDK or set "
        "LIBREOFFICE_SDK_BIN to its bin directory."
    )


def build():
    libreoffice_program_dir = program_dir()
    writer = unoidl_writer(libreoffice_program_dir)
    output_dir = ROOT.parent / "dist"
    output_dir.mkdir(exist_ok=True)
    package_path = output_dir / "calc-python-functions.oxt"

    with tempfile.TemporaryDirectory(prefix="calc-python-functions-") as temp_dir:
        registry_path = Path(temp_dir) / "PyCalc.rdb"
        subprocess.run(
            [
                str(writer),
                str(libreoffice_program_dir / "types.rdb"),
                str(ROOT / "PyCalc.idl"),
                str(registry_path),
            ],
            check=True,
        )
        if not registry_path.is_file() or registry_path.stat().st_size == 0:
            raise RuntimeError("UNO type registry generation produced no output.")

        with zipfile.ZipFile(package_path, "w", zipfile.ZIP_DEFLATED) as package:
            package.write(ROOT / "META-INF" / "manifest.xml", "META-INF/manifest.xml")
            package.write(ROOT / "description.xml", "description.xml")
            package.write(ROOT / "CalcAddIn.xcu", "CalcAddIn.xcu")
            package.write(ROOT / "PyCalc.py", "PyCalc.py")
            package.write(ROOT / "PyCalc.idl", "PyCalc.idl")
            package.write(registry_path, "PyCalc.rdb")

    print("Built {}".format(package_path))


if __name__ == "__main__":
    build()
