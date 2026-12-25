"""Run with LibreOffice Python against an isolated listening LibreOffice."""
import os
from pathlib import Path
import sys
import tempfile
import time

import uno


root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "ipython-extension"))
from console_history import GlobalHistory, HISTORY_MARKER, HISTORY_SHEET, WorkbookHistory
from ipython_console import SidebarPanel


local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext(
    "com.sun.star.bridge.UnoUrlResolver", local
)
context = resolver.resolve(os.environ["CALC_TEST_UNO_URL"])
desktop = context.ServiceManager.createInstanceWithContext(
    "com.sun.star.frame.Desktop", context
)
hidden = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
hidden.Name, hidden.Value = "Hidden", True
document = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, (hidden,))


def wait_value(cell, expected):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if cell.getValue() == expected:
            return
        time.sleep(0.05)
    raise AssertionError("Expected {}, got {}".format(expected, cell.getValue()))


try:
    sheets = document.getSheets()
    sheets.insertNewByName(HISTORY_SHEET, sheets.getCount())
    original = sheets.getByName(HISTORY_SHEET)
    original.getCellByPosition(0, 0).setString("user data")
    frame = document.getCurrentController().getFrame()
    panel = SidebarPanel(context, frame, frame.getContainerWindow(), "test")
    assert panel._output.getText().startswith(
        "IPython konsolu (LibreOffice Python)\n"
        "Komutu Enter veya Çalıştır ile gönderin.\n"
        "Kısa yardım için %calc_yardim yazın.\n"
    )

    with tempfile.TemporaryDirectory() as directory:
        panel._global_history = GlobalHistory(Path(directory) / "global.jsonl")
        panel._command.setText("%calc_yardim")
        panel._run_command(None)
        assert "Calc IPython Konsolu - kısa yardım" in panel._output.getText()
        panel._command.setText("print('history-test')")
        panel._run_command(None)
        store = WorkbookHistory(document)
        store.append("=1+1")
        assert store.read() == ["%calc_yardim", "print('history-test')", "=1+1"]
        assert original.getCellByPosition(0, 0).getString() == "user data"
        sheet = sheets.getByName(HISTORY_SHEET + "_1")
        assert sheet.getCellByPosition(0, 0).getString() == HISTORY_MARKER
        assert sheet.getCellByPosition(0, 3).getString() == "=1+1"
        assert sheet.getCellByPosition(0, 3).getType() == uno.Enum(
            "com.sun.star.table.CellContentType", "TEXT"
        )
        panel._command.setText("draft")
        panel._previous_command()
        assert panel._command.getText() == "=1+1"
        panel._next_command()
        assert panel._command.getText() == "draft"
        panel._set_command("math.sq")
        panel._complete_command()
        assert panel._command.getText() == "math.sqrt"
        panel._command.setText("'ğ' + math.sq + 1")
        caret = uno.createUnoStruct("com.sun.star.awt.Selection")
        caret.Min = caret.Max = len("'ğ' + math.sq")
        panel._command.setSelection(caret)
        panel._complete_command()
        assert panel._command.getText() == "'ğ' + math.sqrt + 1"
        handler = panel._listeners[3]
        handler.focusGained(None)
        handler.focusLost(None)

        sheet = document.getCurrentController().getActiveSheet()
        session = panel._session
        count_before = sheets.getCount()
        assert session.execute("created = create_sheet('Sonuçlar')") == ""
        assert sheets.getCount() == count_before + 1
        assert sheets.getByIndex(count_before).getName() == "Sonuçlar"
        assert document.getCurrentController().getActiveSheet().getName() == sheet.getName()
        assert session.execute("created['A1'] = 42") == ""
        assert sheets.getByName("Sonuçlar").getCellRangeByName("A1").getValue() == 42
        assert "Sonuçlar" in session.execute("sheet_names()")
        assert "zaten mevcut" in session.execute("create_sheet('Sonuçlar')")
        assert sheets.getCount() == count_before + 1
        assert "Sayfa adı" in session.execute("create_sheet('')")
        assert "create_sheet" in session.execute("%calc_yardim")
        assert session.execute("A1 = 5") == ""
        assert sheet.getCellRangeByName("A1").getValue() == 5
        assert session.execute("A1 += 2; B1 = A1 * 2") == ""
        assert sheet.getCellRangeByName("B1").getValue() == 14
        assert session.execute("C1 = '=1+2'") == ""
        assert sheet.getCellRangeByName("C1").getString() == "=1+2"
        assert sheet.getCellRangeByName("C1").getType() == uno.Enum(
            "com.sun.star.table.CellContentType", "TEXT"
        )
        assert session.execute("set_formula('C1', '=1+2')") == ""
        assert sheet.getCellRangeByName("C1").getValue() == 3
        assert session.execute("write_range('A2:B3', [[1, 'x'], [3, 4]])") == ""
        assert session.cells.read_range("A2:B3") == ((1.0, "x"), (3.0, 4.0))
        assert "ValueError" in session.execute("write_range('A2:B3', [[8, 9]])")
        assert session.cells.read_range("A2:B3") == ((1.0, "x"), (3.0, 4.0))
        assert "7.0" in session.execute("%time A1")
        assert session.execute("set_formula('D1', '=1/0')") == ""
        assert "formül hatası" in session.execute("read_range('A1:D1')")
        assert "formül hatası" in session.execute("D1")
        assert session.execute("D1 = 42; B1 = D1") == ""
        assert sheet.getCellRangeByName("B1").getValue() == 42
        assert session.execute("A1 = 9; B1 = sum(A1 for _ in range(2))") == ""
        assert sheet.getCellRangeByName("B1").getValue() == 18
        assert session.execute("B1 = sum(A1 for A1 in range(3)); A1 = 7") == ""
        assert sheet.getCellRangeByName("B1").getValue() == 3
        assert session.execute("B1 = sum(A1 for A1 in [A1])") == ""
        assert sheet.getCellRangeByName("B1").getValue() == 7
        assert session.execute("write_range('F1:G1', [['=1+2', 4]])") == ""
        assert sheet.getCellRangeByName("F1").getType() == uno.Enum(
            "com.sun.star.table.CellContentType", "TEXT"
        )
        assert session.execute("A4: int = 2") == ""
        assert "4" in session.execute("(B4 := 4)")
        assert sheet.getCellRangeByName("A4").getValue() == 2
        assert sheet.getCellRangeByName("B4").getValue() == 4
        assert "TypeError" in session.execute("A1 = object()")
        assert sheet.getCellRangeByName("A1").getValue() == 7
        assert session.execute("%time E1 = 31").find("Traceback") == -1
        assert sheet.getCellRangeByName("E1").getValue() == 31
        sheet.protect("test")
        try:
            output = session.execute("A1 = 99")
            assert "Exception" in output
            assert sheet.getCellRangeByName("A1").getValue() == 7
        finally:
            sheet.unprotect("test")
        sheets.insertNewByName("Second", sheets.getCount())
        second = sheets.getByName("Second")
        document.getCurrentController().setActiveSheet(second)
        assert session.execute("A1 = 123; write_range('B1:C1', [[4, 5]])") == ""
        assert second.getCellRangeByName("A1").getValue() == 123
        assert sheet.getCellRangeByName("A1").getValue() == 7
        document.getCurrentController().setActiveSheet(sheet)
        second.setName("Veri '25")
        assert "Veri '25" in session.execute("sheet_names()")
        assert session.execute("other = sheet(\"Veri '25\")") == ""
        assert session.execute("other['A1'] = 250") == ""
        assert second.getCellRangeByName("A1").getValue() == 250
        assert sheet.getCellRangeByName("A1").getValue() == 7
        assert session.execute("other.write_range('A2:B2', [[3, '=4']])") == ""
        assert session.execute("other.set_formula('B3', '=A2+2')") == ""
        assert "5.0" in session.execute("other['B3']")
        assert second.getCellRangeByName("B2").getType() == uno.Enum(
            "com.sun.star.table.CellContentType", "TEXT"
        )
        assert session.namespace["other"].read_range("A2:B2") == ((3.0, "=4"),)
        assert "Sayfa bulunamadı" in session.execute("sheet('Yok')")
        assert "Tek bir hücre" in session.execute("other['A1:B2']")
        assert second.getCellRangeByName("A1").getValue() == 250
        second.setName("Yeniden Adlandırıldı")
        assert "Sayfa bulunamadı" in session.execute("other['A1'] = 999")
        assert session.execute("other = sheet('Yeniden Adlandırıldı')") == ""
        assert session.execute("other['A1'] = 251") == ""
        assert second.getCellRangeByName("A1").getValue() == 251
        assert "Sayfa bulunamadı" in session.execute("sheet(\"Veri '25\")")
        second.protect("test")
        try:
            assert "Exception" in session.execute("other['A1'] = 999")
            assert second.getCellRangeByName("A1").getValue() == 251
        finally:
            second.unprotect("test")
        assert document.getCurrentController().getActiveSheet().getName() == sheet.getName()

        for extension, filter_name in (("ods", "calc8"), ("xlsx", "Calc MS Excel 2007 XML")):
            target = Path(directory) / ("history." + extension)
            option = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
            option.Name, option.Value = "FilterName", filter_name
            document.storeToURL(uno.systemPathToFileUrl(str(target)), (option,))
            reopened = desktop.loadComponentFromURL(
                uno.systemPathToFileUrl(str(target)), "_blank", 0, (hidden,)
            )
            try:
                assert WorkbookHistory(reopened).read() == [
                    "%calc_yardim", "print('history-test')", "=1+1"
                ]
                restored = reopened.getSheets().getByIndex(0)
                assert restored.getCellRangeByName("A1").getValue() == 7
                assert restored.getCellRangeByName("C1").getValue() == 3
                assert restored.getCellRangeByName("F1").getString() == "=1+2"
                assert reopened.getSheets().getByName(
                    "Sonuçlar"
                ).getCellRangeByName("A1").getValue() == 42
                assert reopened.getSheets().getByName(
                    "Yeniden Adlandırıldı"
                ).getCellRangeByName("A1").getValue() == 251
            finally:
                reopened.close(True)
        sheets.removeByName("Yeniden Adlandırıldı")
        assert "Sayfa bulunamadı" in session.execute("other['A1'] = 999")
        assert sheet.getCellRangeByName("A1").getValue() == 7
        sheets.insertNewByName("Yeniden Adlandırıldı", sheets.getCount())
        assert session.execute("other['A1'] = 99") == ""
        assert sheets.getByName("Yeniden Adlandırıldı").getCellRangeByName("A1").getValue() == 99
        other_document = desktop.loadComponentFromURL(
            "private:factory/scalc", "_blank", 0, (hidden,)
        )
        try:
            other_sheets = other_document.getSheets()
            other_sheets.insertNewByName("Yeniden Adlandırıldı", other_sheets.getCount())
            other_sheets.getByName("Yeniden Adlandırıldı").getCellRangeByName("A1").setValue(800)
            assert session.execute("sheet('Yeniden Adlandırıldı')['A1'] = 252") == ""
            assert sheets.getByName("Yeniden Adlandırıldı").getCellRangeByName("A1").getValue() == 252
            assert other_sheets.getByName("Yeniden Adlandırıldı").getCellRangeByName("A1").getValue() == 800
        finally:
            other_document.close(True)
        option = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        option.Name, option.Value = "ReadOnly", True
        readonly = desktop.loadComponentFromURL(
            uno.systemPathToFileUrl(str(Path(directory) / "history.ods")),
            "_blank", 0, (hidden, option),
        )
        try:
            from console_runtime import ConsoleSession
            readonly_session = ConsoleSession(
                sheet_provider=readonly.getCurrentController().getActiveSheet,
                document_provider=lambda: readonly,
            )
            readonly_output = readonly_session.execute("A1 = 99")
            assert "Exception" in readonly_output
            assert readonly.getCurrentController().getActiveSheet().getCellRangeByName("A1").getValue() == 7
            readonly_count = readonly.getSheets().getCount()
            assert "salt okunur" in readonly_session.execute("create_sheet('Yeni')")
            assert readonly.getSheets().getCount() == readonly_count
        finally:
            readonly.close(True)
        panel._global_history = GlobalHistory(Path(directory))
        panel._command.setText("history_test_value = 45")
        panel._run_command(None)
        assert panel._session.namespace["history_test_value"] == 45
        assert "Genel geçmişi kaydedilemedi" in panel._output.getText()
        panel._output.setPosSize(0, 0, 300, 100, 15)
        panel._command.setText("print('😀satir\\n' * 5000 + 'SON')")
        panel._run_command(None)
        end = len(panel._output.getText().encode("utf-16-le")) // 2
        assert end > 32767
        selection = panel._output.getSelection()
        assert (selection.Min, selection.Max) == (end, end)
        panel._show_message("Yeni mesaj")
        end = len(panel._output.getText().encode("utf-16-le")) // 2
        selection = panel._output.getSelection()
        assert (selection.Min, selection.Max) == (end, end)
        assert session.execute("from matplotlib.figure import Figure; fig = Figure()") == ""
        assert session.execute("ax = fig.subplots(); ax.plot([0, 1], [1, 2])")
        import matplotlib
        import matplotlib.pyplot as plt
        before_backend = matplotlib.get_backend()
        before_figures = plt.get_fignums()
        before_canvas = session.namespace["fig"].canvas
        plot_result = session.execute("show_plot(fig)")
        assert plot_result == "", plot_result
        assert matplotlib.get_backend() == before_backend
        assert plt.get_fignums() == before_figures
        assert session.namespace["fig"].canvas is before_canvas
        assert len(panel._plot_windows) == 1
        window = panel._plot_windows[0]
        assert window.image.getModel().Graphic is not None
        assert window.dialog.getModel().Sizeable
        assert session.execute("show_plot(fig)") == ""
        assert len(panel._plot_windows) == 2
        window.dialog.setPosSize(0, 0, 400, 300, 12)
        window.resize()
        assert window.image.getPosSize().Width == window.dialog.getPosSize().Width
        for plot_window in list(panel._plot_windows):
            plot_window.windowClosing(None)
        assert not panel._plot_windows
        assert "TypeError" in session.execute("show_plot(42)")
        active = document.getCurrentController().getActiveSheet()
        source = active.getCellRangeByName("A3")
        target = active.getCellRangeByName("D1")
        downstream = active.getCellRangeByName("Q1")
        source.setValue(9)
        assert "açık" in session.execute("live_cells(True)")
        assert session.execute("D1 = math.sqrt(A3)") == ""
        assert target.getValue() == 3
        assert session.execute("factor = 2") == ""
        assert session.execute("Q1 = sheet('Sonuçlar')['A1'] + D1 * factor") == ""
        assert downstream.getValue() == 48
        document.getCurrentController().setActiveSheet(sheets.getByName("Sonuçlar"))
        source.setValue(25)
        wait_value(target, 5)
        wait_value(downstream, 52)
        document.getCurrentController().setActiveSheet(active)
        assert session.execute("factor = 3") == ""
        other_source = sheets.getByName("Sonuçlar").getCellRangeByName("A1")
        other_source.setValue(50)
        wait_value(downstream, 65)
        active.getCellRangeByName("R1").setFormula("=A3*2")
        assert "formül içeren kaynak" in session.execute("S1 = R1 + 1")
        source.setValue(-1)
        deadline = time.monotonic() + 5
        while "eski değer korunuyor" not in panel._output.getText() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert "eski değer korunuyor" in panel._output.getText()
        assert target.getValue() == 5
        source.setValue(25)
        source.setFormula("=25")
        deadline = time.monotonic() + 5
        while "formül içeren kaynak" not in panel._output.getText() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert "formül içeren kaynak" in panel._output.getText()
        source.setValue(36)
        wait_value(target, 6)
        wait_value(downstream, 68)
        source.setValue(25)
        wait_value(target, 5)
        wait_value(downstream, 65)
        assert session.execute("write_range('A3:A3', [[64]])") == ""
        wait_value(target, 8)
        wait_value(downstream, 74)
        source.setValue(25)
        wait_value(target, 5)
        wait_value(downstream, 65)
        assert "sabit metin" in session.execute("T1 = sheet('Sonuçlar')[str('A1')]")
        assert "sheet('Sayfa')" in session.execute("T1 = created['A1']")
        assert "Döngüsel" in session.execute("D1 = Q1 + 1")
        assert target.getValue() == 5
        target.setValue(8)
        wait_value(downstream, 74)
        source.setValue(36)
        time.sleep(0.5)
        assert target.getValue() == 8
        assert "kapalı" in session.execute("live_cells(False)")
        other_source.setValue(60)
        time.sleep(0.5)
        assert downstream.getValue() == 74
        assert "açık" in session.execute("live_cells(True)")
        assert session.execute("D1 = math.sqrt(A3)") == ""
        assert session.execute("D1 = 7") == ""
        source.setValue(49)
        time.sleep(0.5)
        assert target.getValue() == 7
        panel._resize_listener.disposing(None)
        assert not session.live.enabled
        assert not session.live.listeners
        print("UNO integration OK: cell writes, ranges, formulas, read-only and history")
finally:
    document.close(True)
    desktop.terminate()
