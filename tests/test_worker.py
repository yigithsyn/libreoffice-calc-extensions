import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

import h5py
import numpy as np


spec = importlib.util.spec_from_file_location("hdf_worker", Path(__file__).resolve().parents[1] / "extension" / "hdf_worker.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class WorkerTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
