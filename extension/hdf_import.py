import json
import os
import subprocess
import tempfile

import uno
import unohelper
from com.sun.star.task import XJobExecutor


SERVICE = "org.yigithsyn.calc.hdfreader.Import"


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
        if os.name != "nt":
            raise RuntimeError("Bu eklenti paketi yalnizca Windows icindir.")
        worker = os.path.join(os.path.dirname(__file__), "hdf_worker.exe")
        if not os.path.isfile(worker):
            raise RuntimeError("Paketlenmis HDF5 okuyucu bulunamadi. Eklentiyi yeniden kurun.")
        environment = os.environ.copy()
        environment.pop("PYTHONHOME", None)
        environment.pop("PYTHONPATH", None)
        environment["PYTHONUTF8"] = "1"
        process = subprocess.run(
            [worker] + args,
            stdout=output, stderr=subprocess.PIPE, env=environment,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if process.returncode:
            error = process.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(error or "HDF5 okuyucu basarisiz oldu (kod {}).".format(process.returncode))

    def import_file(self, path, dataset):
        with tempfile.TemporaryFile(mode="w+b") as output:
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
                    item = json.loads(line.decode("utf-8"))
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

    def trigger(self, args):
        try:
            path = self.pick_file("HDF5 dosyasi secin", "HDF5", "*.hdf;*.h5;*.hdf5;*.he5")
            if not path:
                return
            with tempfile.TemporaryFile(mode="w+b") as output:
                self.run_worker(["list", path], output)
                output.seek(0)
                datasets = json.load(output)
            if not datasets:
                raise ValueError("Dosyada veri kumesi bulunamadi.")
            selected = self.select_dataset(datasets)
            if selected:
                self.import_file(path, selected)
        except Exception as exc:
            self.message("HDF5 ice aktarma hatasi", str(exc))


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Importer, SERVICE, (SERVICE,))
