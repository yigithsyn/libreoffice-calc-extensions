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

    def test_saves_ods_next_to_source_with_ods_filter(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "measurements.hdf5"
            document = Mock()

            self.importer.save_as_ods(document, str(source))

            saved_url, properties = document.storeAsURL.call_args.args
            self.assertEqual(
                module.uno.fileUrlToSystemPath(saved_url),
                str(source.with_suffix(".ods")),
            )
            self.assertEqual(
                {property_value.Name: property_value.Value for property_value in properties},
                {"FilterName": "calc8", "Overwrite": False},
            )

    def test_saves_with_incrementing_suffix_when_ods_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "measurements.hdf5"
            source.with_suffix(".ods").touch()
            source.with_name("measurements_2.ods").touch()
            document = Mock()

            self.importer.save_as_ods(document, str(source))

            saved_url, _ = document.storeAsURL.call_args.args
            self.assertEqual(
                module.uno.fileUrlToSystemPath(saved_url),
                str(source.with_name("measurements_3.ods")),
            )

    def test_trigger_saves_both_import_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "measurements.hdf5"
            for args in ("", "import_frequency"):
                with self.subTest(args=args):
                    document = Mock()
                    self.importer.pick_file = Mock(return_value=str(source))
                    self.importer.run_worker = Mock(
                        side_effect=lambda worker_args, output: output.write(
                            json.dumps([{"path": "/values"}])
                        )
                    )
                    self.importer.select_dataset = Mock(return_value="/values")
                    self.importer.import_file = Mock(return_value=document)
                    self.importer.import_frequency_file = Mock(return_value=document)
                    self.importer.save_as_ods = Mock()
                    self.importer.message = Mock()

                    self.importer.trigger(args)

                    self.importer.pick_file.assert_called_once_with(
                        "ADF veya HDF5 dosyasi secin",
                        "ADF / HDF5",
                        "*.adf;*.hdf;*.h5;*.hdf5;*.he5",
                    )
                    self.importer.save_as_ods.assert_called_once_with(document, str(source))
                    self.importer.message.assert_not_called()


if __name__ == "__main__":
    unittest.main()
