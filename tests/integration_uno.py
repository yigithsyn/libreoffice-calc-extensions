"""Run with LibreOffice's Python against an isolated listening LibreOffice."""
import importlib.util
import math
import os
from pathlib import Path

import uno

root = Path(__file__).resolve().parents[1]
extension_dir = Path(os.environ.get("HDF5_EXTENSION_DIR", root / "extension"))
spec = importlib.util.spec_from_file_location("hdf_import", extension_dir / "hdf_import.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
context = resolver.resolve("uno:socket,host=127.0.0.1,port=23989;urp;StarOffice.ComponentContext")
manager = context.ServiceManager
assert manager.createInstanceWithContext(module.SERVICE, context) is not None, "Extension service is not registered"
importer = module.Importer(context)

class TriggerTest(module.Importer):
    def pick_file(self, title, filter_name, pattern):
        assert filter_name == "ADF / HDF5", "Unexpected Python file picker"
        return str(root / "test.hdf")

    def select_dataset(self, datasets):
        assert any(item["path"] == "/Radiation Pattern/Radiation Pattern" for item in datasets)
        return None

    def message(self, title, message):
        raise AssertionError(f"{title}: {message}")

TriggerTest(context).trigger("")
document = importer.import_file(str(root / "test.hdf"), "/Radiation Pattern/Radiation Pattern")
try:
    data = document.Sheets.getByName("Data")
    attrs = document.Sheets.getByName("Attributes")
    assert data.getCellByPosition(9, 0).String == "im"
    assert data.getCellByPosition(7, 1).Value == 9512500000
    assert abs(data.getCellByPosition(8, 1).Value - (-0.0008160336292348802)) < 1e-15
    assert data.getCellByPosition(0, 205758).Value == 1
    assert data.getCellByPosition(6, 205758).Value == 20
    assert attrs.getCellByPosition(0, 1).String
    assert attrs.getCellByPosition(0, 354).String
    print("UNO integration OK: 205758 data rows, 354 attributes")
finally:
    document.close(True)

frequency_document = importer.import_frequency_file(
    str(root / "test.hdf"), "/Radiation Pattern/Radiation Pattern"
)
try:
    frequency_sheets = frequency_document.Sheets
    assert frequency_sheets.getCount() == 22
    assert frequency_sheets.getByIndex(0).Name == "Attributes"
    assert frequency_sheets.getByIndex(1).Name == "9.5125 GHz"
    first_frequency = frequency_sheets.getByName("9.5125 GHz")
    assert first_frequency.getCellByPosition(0, 0).String == "Pol"
    assert first_frequency.getCellByPosition(1, 0).String == "x"
    assert first_frequency.getCellByPosition(2, 0).String == "y"
    assert first_frequency.getCellByPosition(3, 0).String == "re"
    assert first_frequency.getCellByPosition(4, 0).String == "im"
    assert first_frequency.getCellByPosition(5, 0).String == "amp"
    assert first_frequency.getCellByPosition(6, 0).String == "dB"
    assert first_frequency.getCellRangeByPosition(0, 0, 6, 0).CharWeight == 150
    assert abs(first_frequency.getCellByPosition(3, 1).Value - (-0.0008160336292348802)) < 1e-15
    assert abs(first_frequency.getCellByPosition(4, 1).Value - 0.0023485326673835516) < 1e-15
    expected_amp = (first_frequency.getCellByPosition(3, 1).Value ** 2 + first_frequency.getCellByPosition(4, 1).Value ** 2) ** 0.5
    assert abs(first_frequency.getCellByPosition(5, 1).Value - expected_amp) < 1e-15
    assert abs(first_frequency.getCellByPosition(6, 1).Value - 20 * math.log10(expected_amp)) < 1e-12
    assert frequency_sheets.getByName("10.0125 GHz")
    assert frequency_sheets.getByName("Attributes").getCellByPosition(0, 354).String
    print("UNO frequency integration OK: 21 frequency sheets, 354 attributes")
finally:
    frequency_document.close(True)
