import io
import json
import importlib.util
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock

import h5py

spec = importlib.util.spec_from_file_location(
    "hdf_import", Path(__file__).resolve().parents[1] / "extension" / "hdf_import.py"
)
if spec is None or spec.loader is None:
    raise RuntimeError("Unable to load hdf_import.py for tests.")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class WorkerLaunchTests(unittest.TestCase):
    def setUp(self):
        self.importer = module.Importer(Mock(ServiceManager=Mock()))

    def test_lists_datasets_in_current_python(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.h5"
            with h5py.File(path, "w") as file:
                file.create_dataset("values", data=[4, 9])
            output = io.StringIO()
            self.importer.run_worker(["list", str(path)], output)

        self.assertEqual(json.loads(output.getvalue())[0]["path"], "/values")
        self.assertEqual(json.loads(output.getvalue())[0]["shape"], [2])

    def test_exports_with_current_python(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.h5"
            with h5py.File(path, "w") as file:
                file.create_dataset("values", data=[4, 9])
            output = io.StringIO()
            self.importer.run_worker(["export", str(path), "/values"], output)

        records = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(records[0]["values"], ["axis_0 [index]", "value"])
        self.assertEqual([record["values"] for record in records if record["type"] == "data"], [[0, 4], [1, 9]])

    def test_frequency_sheet_names_are_valid_and_unique(self):
        used_names = {"attributes"}
        first = module.Importer.frequency_sheet_name(9.5125, 0, used_names)
        duplicate = module.Importer.frequency_sheet_name(9.5125, 1, used_names)

        self.assertEqual(first, "9.5125 GHz")
        self.assertEqual(duplicate, "9.5125 GHz (2)")


if __name__ == "__main__":
    unittest.main()
