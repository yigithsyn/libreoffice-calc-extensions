import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "collect_licenses.py"


class LicenseCollectionTests(unittest.TestCase):
    def run_collector(self, root):
        source = root / "dependency-license.txt"
        source.write_text("dependency license", encoding="utf-8")
        distribution = SimpleNamespace(
            files=[Path("package.dist-info/licenses/LICENSE")],
            locate_file=lambda _: source,
        )
        base = root / "LibreOffice" / "program" / "python-core"
        base.mkdir(parents=True)
        destination = root / "output"
        with (
            patch.object(sys, "base_prefix", str(base)),
            patch.object(sys, "argv", [str(SCRIPT), str(destination)]),
            patch("importlib.metadata.distribution", return_value=distribution),
        ):
            runpy.run_path(str(SCRIPT))
        return destination

    def test_uses_libreoffice_license_for_bundled_python(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "LibreOffice").mkdir()
            notice = "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2"
            (root / "LibreOffice" / "license.txt").write_text(notice, encoding="utf-8")
            output = self.run_collector(root)
            self.assertEqual((output / "python.txt").read_text(encoding="utf-8"), notice)

    def test_rejects_unrelated_libreoffice_license(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "LibreOffice").mkdir()
            (root / "LibreOffice" / "license.txt").write_text("unrelated", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "No Python license file found"):
                self.run_collector(root)


if __name__ == "__main__":
    unittest.main()
