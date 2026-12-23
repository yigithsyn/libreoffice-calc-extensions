import json
import os
import importlib.util
import subprocess
import sys
import tempfile

import uno
import unohelper
from com.sun.star.task import XJobExecutor


SERVICE = "org.yigithsyn.calc.hdfreader.Import"
FREQUENCY_DATASET = "/Radiation Pattern/Radiation Pattern"


class Importer(unohelper.Base, XJobExecutor):
    def __init__(self, context):
        self.context = context
        self.manager = context.ServiceManager

    def service(self, name):
        return self.manager.createInstanceWithContext(name, self.context)

    def message(self, title, message):
        toolkit = self.service("com.sun.star.awt.Toolkit")
        box = toolkit.createMessageBox(None, uno.Enum("com.sun.star.awt.MessageBoxType", "ERRORBOX"), 1, title, message)
        box.execute()

    def pick_file(self, title, filter_name, pattern):
        picker = self.service("com.sun.star.ui.dialogs.FilePicker")
        picker.initialize((uno.getConstantByName("com.sun.star.ui.dialogs.TemplateDescription.FILEOPEN_SIMPLE"),))
        picker.setTitle(title)
        picker.appendFilter(filter_name, pattern)
        picker.appendFilter("All files", "*.*")
        if not picker.execute():
            return None
        return uno.fileUrlToSystemPath(picker.getFiles()[0])

    def select_dataset(self, datasets):
        model = self.service("com.sun.star.awt.UnoControlDialogModel")
        model.PositionX, model.PositionY = 100, 100
        model.Width, model.Height, model.Title = 310, 180, "HDF5 veri kumesi secin"
        label = model.createInstance("com.sun.star.awt.UnoControlFixedTextModel")
        label.PositionX, label.PositionY, label.Width, label.Height = 8, 6, 290, 12
        label.Label = "Veri kumesi (yol, boyutlar, tur):"
        model.insertByName("label", label)
        items = model.createInstance("com.sun.star.awt.UnoControlListBoxModel")
        items.PositionX, items.PositionY, items.Width, items.Height = 8, 20, 294, 125
        items.StringItemList = tuple("{}   {}   {}".format(item["path"], item["shape"], item["dtype"]) for item in datasets)
        items.SelectedItems = (0,)
        model.insertByName("datasets", items)
        for name, title, x, button_type in (("ok", "Tamam", 190, 1), ("cancel", "Iptal", 247, 2)):
            button = model.createInstance("com.sun.star.awt.UnoControlButtonModel")
            button.PositionX, button.PositionY, button.Width, button.Height = x, 153, 55, 16
            button.Label, button.PushButtonType = title, button_type
            model.insertByName(name, button)
        dialog = self.service("com.sun.star.awt.UnoControlDialog")
        dialog.setModel(model)
        dialog.createPeer(self.service("com.sun.star.awt.Toolkit"), None)
        try:
            if dialog.execute() != 1:
                return None
            index = dialog.getControl("datasets").getSelectedItemPos()
            return datasets[index]["path"] if index >= 0 else None
        finally:
            dialog.dispose()

    def run_worker(self, args, output):
        if os.name == "nt":
            worker_path = os.path.join(os.path.dirname(__file__), "hdf_worker.exe")
            if not os.path.isfile(worker_path):
                raise RuntimeError("Paketlenmis HDF5 okuyucu bulunamadi. Eklentiyi yeniden kurun.")
            environment = os.environ.copy()
            environment.pop("PYTHONHOME", None)
            environment.pop("PYTHONPATH", None)
            environment["PYTHONUTF8"] = "1"
            process = subprocess.run(
                [worker_path] + args,
                stdout=output,
                stderr=subprocess.PIPE,
                env=environment,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if process.returncode:
                error = process.stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError(error or "HDF5 okuyucu basarisiz oldu (kod {}).".format(process.returncode))
            return
        if not sys.platform.startswith("linux"):
            raise RuntimeError("Bu eklenti Windows ve Linux ortamlarini destekler.")

        worker_path = os.path.join(os.path.dirname(__file__), "hdf_worker.py")
        spec = importlib.util.spec_from_file_location("hdf_worker", worker_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("HDF5 okuyucu dosyasi yuklenemedi. Eklentiyi yeniden kurun.")
        worker = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(worker)
        except ModuleNotFoundError as exc:
            if exc.name in ("h5py", "numpy"):
                raise RuntimeError(
                    "HDF5 aktarimi icin LibreOffice Python ortaminda h5py ve NumPy gereklidir."
                ) from exc
            raise

        if args[0] == "list" and len(args) == 2:
            output.write(json.dumps(worker.list_datasets(args[1]), ensure_ascii=False))
            return
        if args[0] == "export" and len(args) == 3:
            worker.export_path(args[1], args[2], output)
            return
        if args[0] == "frequency_export" and len(args) == 3:
            worker.export_by_frequency_path(args[1], args[2], output)
            return
        raise ValueError("Gecersiz HDF5 okuyucu islemi.")

    def import_file(self, path, dataset):
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
            self.run_worker(["export", path, dataset], output)
            output.seek(0)
            desktop = self.service("com.sun.star.frame.Desktop")
            document = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
            if document is None:
                raise RuntimeError("Yeni Calc belgesi olusturulamadi.")
            try:
                sheets = document.getSheets()
                data_sheet = sheets.getByIndex(0)
                data_sheet.setName("Data")
                sheets.insertNewByName("Attributes", 1)
                attr_sheet = sheets.getByName("Attributes")
                current = data_sheet
                batch = []
                row_number = 0

                def flush():
                    nonlocal row_number
                    if batch:
                        width = len(batch[0])
                        current.getCellRangeByPosition(0, row_number, width - 1, row_number + len(batch) - 1).setDataArray(tuple(batch))
                        row_number += len(batch)
                        batch.clear()

                for line in output:
                    item = json.loads(line)
                    if item["type"] == "attributes_header":
                        flush()
                        current, row_number = attr_sheet, 0
                    values = tuple(float(value) if isinstance(value, (int, float)) else value for value in item["values"])
                    batch.append(values)
                    if len(batch) == 1000:
                        flush()
                flush()
                return document
            except Exception:
                document.close(True)
                raise

    @staticmethod
    def frequency_sheet_name(value, index, used_names):
        name = format(value, ".15g") + " GHz"
        for character in '[]:*?/\\':
            name = name.replace(character, "_")
        name = name.strip().strip("'")[:31]
        if not name:
            name = "Frequency {}".format(index + 1)

        candidate = name
        suffix_number = 2
        while candidate.casefold() in used_names:
            suffix = " ({})".format(suffix_number)
            candidate = name[:31 - len(suffix)] + suffix
            suffix_number += 1
        used_names.add(candidate.casefold())
        return candidate

    def import_frequency_file(self, path, dataset):
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
            self.run_worker(["frequency_export", path, dataset], output)
            output.seek(0)
            desktop = self.service("com.sun.star.frame.Desktop")
            document = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
            if document is None:
                raise RuntimeError("Yeni Calc belgesi olusturulamadi.")
            try:
                sheets = document.getSheets()
                attributes_sheet = sheets.getByIndex(0)
                attributes_sheet.setName("Attributes")
                current = attributes_sheet
                existing_names = {"attributes"}
                frequency_index = 0
                complex_columns = False
                amp_column = 0
                batch = []
                formula_batch = []
                row_number = 0

                def flush():
                    nonlocal row_number
                    if batch:
                        width = len(batch[0])
                        current.getCellRangeByPosition(
                            0, row_number, width - 1, row_number + len(batch) - 1
                        ).setDataArray(tuple(batch))
                        if formula_batch and formula_batch[0] is not None:
                            current.getCellRangeByPosition(
                                amp_column, row_number, amp_column + 1, row_number + len(batch) - 1
                            ).setFormulaArray(tuple(formula_batch))
                        row_number += len(batch)
                        batch.clear()
                        formula_batch.clear()

                def column_name(index):
                    name = ""
                    while index >= 0:
                        index, remainder = divmod(index, 26)
                        name = chr(65 + remainder) + name
                        index -= 1
                    return name

                for line in output:
                    item = json.loads(line)
                    if item["type"] == "frequency_header":
                        flush()
                        sheet_name = self.frequency_sheet_name(
                            item["frequency"], frequency_index, existing_names
                        )
                        sheets.insertNewByName(sheet_name, sheets.getCount())
                        current = sheets.getByName(sheet_name)
                        row_number = 0
                        headers = list(item["values"])
                        complex_columns = (
                            len(headers) >= 2
                            and [str(value).casefold() for value in headers[-2:]] == ["re", "im"]
                        )
                        if complex_columns:
                            amp_column = len(headers)
                            headers.extend(("amp", "dB"))
                        batch.append(tuple(headers))
                        formula_batch.append(None)
                        flush()
                        header_range = current.getCellRangeByPosition(
                            0, 0, len(headers) - 1, 0
                        )
                        header_range.CharWeight = uno.getConstantByName(
                            "com.sun.star.awt.FontWeight.BOLD"
                        )
                        frequency_index += 1
                        continue
                    elif item["type"] == "attributes_header":
                        flush()
                        current = attributes_sheet
                        complex_columns = False
                        row_number = 0
                    values = tuple(
                        float(value) if isinstance(value, (int, float)) else value
                        for value in item["values"]
                    )
                    formulas = None
                    if item["type"] == "data" and complex_columns:
                        spreadsheet_row = row_number + len(batch) + 1
                        real_column = column_name(len(values) - 2)
                        imaginary_column = column_name(len(values) - 1)
                        amp_column_name = column_name(amp_column)
                        formulas = (
                            "=SQRT({}{}^2+{}{}^2)".format(
                                real_column, spreadsheet_row, imaginary_column, spreadsheet_row
                            ),
                            "=20*LOG10({}{})".format(amp_column_name, spreadsheet_row),
                        )
                        values += ("", "")
                    batch.append(values)
                    formula_batch.append(formulas)
                    if len(batch) == 1000:
                        flush()
                flush()
                return document
            except Exception:
                document.close(True)
                raise

    def save_as_ods(self, document, source_path):
        base_path = os.path.splitext(source_path)[0]
        output_path = base_path + ".ods"
        suffix = 2
        while os.path.exists(output_path):
            output_path = "{}_{}.ods".format(base_path, suffix)
            suffix += 1

        filter_property = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        filter_property.Name = "FilterName"
        filter_property.Value = "calc8"
        overwrite_property = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        overwrite_property.Name = "Overwrite"
        overwrite_property.Value = False
        document.storeAsURL(
            uno.systemPathToFileUrl(output_path),
            (filter_property, overwrite_property),
        )

    def trigger(self, args):
        try:
            path = self.pick_file("ADF veya HDF5 dosyasi secin", "ADF / HDF5", "*.adf;*.hdf;*.h5;*.hdf5;*.he5")
            if not path:
                return
            if args == "import_frequency":
                document = self.import_frequency_file(path, FREQUENCY_DATASET)
            else:
                with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
                    self.run_worker(["list", path], output)
                    output.seek(0)
                    datasets = json.load(output)
                if not datasets:
                    raise ValueError("Dosyada veri kumesi bulunamadi.")
                selected = self.select_dataset(datasets)
                if not selected:
                    return
                document = self.import_file(path, selected)
            self.save_as_ods(document, path)
        except Exception as exc:
            self.message("HDF5 ice aktarma hatasi", str(exc))


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Importer, SERVICE, (SERVICE,))
