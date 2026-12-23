import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import h5py
import numpy as np


spec = importlib.util.spec_from_file_location("hdf_worker", Path(__file__).resolve().parents[1] / "extension" / "hdf_worker.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class WorkerTests(unittest.TestCase):
    def test_reads_hdf5_data_from_adf_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.adf"
            with h5py.File(path, "w") as file:
                file.create_dataset("values", data=[4, 9])

            datasets = worker.list_datasets(str(path))
            output = io.StringIO()
            worker.export_path(str(path), "/values", output)

        self.assertEqual(datasets[0]["path"], "/values")
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(
            [record["values"] for record in records if record["type"] == "data"],
            [[0, 4], [1, 9]],
        )

    def test_scales_complex_and_attributes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.h5"
            with h5py.File(path, "w") as file:
                axis = file.create_dataset("frequency", data=[10, 20])
                axis.make_scale("frequency")
                data = file.create_dataset("values", data=np.array([1 + 2j, 3 + 4j]))
                data.dims[0].label = "frequency"
                data.dims[0].attach_scale(axis)
                data.attrs["unit"] = "V"
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    worker.export(file, "/values")
                lines = [json.loads(line) for line in output.getvalue().splitlines()]
            self.assertEqual(lines[0]["values"], ["frequency [index]", "frequency", "real", "imag"])
            self.assertEqual([x["values"] for x in lines if x["type"] == "data"], [[0, 10, 1.0, 2.0], [1, 20, 3.0, 4.0]])
            self.assertIn(["/values", "unit", "V"], [x["values"] for x in lines if x["type"] == "attribute"])

    def test_scalar_and_large_integer(self):
        with tempfile.TemporaryDirectory() as directory:
            with h5py.File(Path(directory) / "scalar.h5", "w") as file:
                file.create_dataset("value", data=np.uint64(2 ** 63))
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    worker.export(file, "/value")
                lines = [json.loads(line) for line in output.getvalue().splitlines()]
                self.assertEqual(lines[1]["values"], [str(2 ** 63)])

    def test_rejects_too_many_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            with h5py.File(Path(directory) / "large.h5", "w") as file:
                file.create_dataset("large", shape=(worker.MAX_ROWS,), dtype="i1", chunks=True)
                with self.assertRaisesRegex(ValueError, "satir"):
                    worker.export(file, "/large")

    def test_array_datatype_keeps_one_row_per_element(self):
        with tempfile.TemporaryDirectory() as directory:
            with h5py.File(Path(directory) / "array.h5", "w") as file:
                data = file.create_dataset("array", shape=(2,), dtype=np.dtype(("i4", (3,))))
                data[:] = [[1, 2, 3], [4, 5, 6]]
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    worker.export(file, "/array")
                lines = [json.loads(line) for line in output.getvalue().splitlines()]
                rows = [x["values"] for x in lines if x["type"] == "data"]
                self.assertEqual(rows, [[0, "[1, 2, 3]"], [1, "[4, 5, 6]"]])

    def test_frequency_export_splits_dimension_into_sheet_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frequency.h5"
            with h5py.File(path, "w") as file:
                axes = {}
                for name, values in (
                    ("Pol", [0, 90]),
                    ("x", [-1.0, 1.0]),
                    ("y", [-2.0, 2.0]),
                    ("Frequency", [10_000_000_000.0, 20_000_000_000.0]),
                ):
                    axes[name] = file.create_dataset(name, data=values)
                    axes[name].make_scale(name)
                data = file.create_dataset(
                    "Radiation Pattern/Radiation Pattern",
                    data=np.arange(16).reshape(2, 2, 2, 2)
                    + 1j * np.arange(16).reshape(2, 2, 2, 2),
                )
                for index, name in enumerate(("Pol", "x", "y", "Frequency")):
                    data.dims[index].label = name
                    data.dims[index].attach_scale(axes[name])
                data.attrs["unit"] = "V"
                output = io.StringIO()
                worker.export_by_frequency(file, data.name, output)

            records = [json.loads(line) for line in output.getvalue().splitlines()]
            headers = [record for record in records if record["type"] == "frequency_header"]
            rows = [record["values"] for record in records if record["type"] == "data"]
            self.assertEqual([header["frequency"] for header in headers], [10.0, 20.0])
            self.assertEqual(
                headers[0]["values"],
                ["Pol", "x", "y", "real", "imag"],
            )
            self.assertEqual(rows[0], [0, -1.0, -2.0, 0.0, 0.0])
            self.assertEqual(rows[8], [0, -1.0, -2.0, 1.0, 1.0])
            self.assertIn(
                ["/Radiation Pattern/Radiation Pattern", "unit", "V"],
                [record["values"] for record in records if record["type"] == "attribute"],
            )

    def test_frequency_export_cli_command(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frequency.h5"
            with h5py.File(path, "w") as file:
                frequency = file.create_dataset("Frequency", data=[10_000_000_000.0])
                frequency.make_scale("Frequency")
                data = file.create_dataset(
                    "Radiation Pattern/Radiation Pattern", data=np.array([1 + 2j])
                )
                data.dims[0].label = "Frequency"
                data.dims[0].attach_scale(frequency)
            output = io.StringIO()
            with patch.object(
                sys,
                "argv",
                [
                    "hdf_worker.py",
                    "frequency_export",
                    str(path),
                    "/Radiation Pattern/Radiation Pattern",
                ],
            ), contextlib.redirect_stdout(output):
                worker.main()

        records = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(records[0]["type"], "frequency_header")
        self.assertEqual(records[0]["frequency"], 10.0)
        self.assertEqual(records[1], {"type": "data", "values": [1.0, 2.0]})


if __name__ == "__main__":
    unittest.main()
