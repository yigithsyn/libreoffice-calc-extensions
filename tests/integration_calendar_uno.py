"""Run against LibreOffice with the calendar extension installed."""
import importlib.util
import os
from pathlib import Path
import time

import uno

root = Path(__file__).resolve().parents[1]
extension = root / "calendar-extension" / "calc_calendar.py"
spec = importlib.util.spec_from_file_location("calc_calendar", extension)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
context = resolver.resolve("uno:socket,host=127.0.0.1,port=24371;urp;StarOffice.ComponentContext")
desktop = context.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", context)
path = Path(os.environ["CALENDAR_TEST_FILE"]).resolve()
url = uno.systemPathToFileUrl(str(path))
doc = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
store = module.EventStore(doc)
sheet = store.sheet
sheet.getCellRangeByPosition(0, 1, 4, 1).setDataArray(
    (("Initial", "2026-12-21", "00:00", "01:00", ""),)
)
assert store.read()[0]["start"] == "00:00"
sheet.getCellByPosition(1, 1).setFormula("=DATE(2026;12;21)")
sheet.getCellByPosition(2, 1).setFormula("=TIME(9;30;0)")
sheet.getCellByPosition(3, 1).setFormula("=TIME(10;0;0)")
assert (store.read()[0]["date"], store.read()[0]["start"]) == ("2026-12-21", "09:30")
sheet.getCellByPosition(3, 1).setString("bad")
try:
    store.read()
except ValueError as exc:
    assert "satır 2" in str(exc)
else:
    raise AssertionError("Invalid manual time was accepted")
sheet.getCellRangeByPosition(0, 1, 4, 1).clearContents(1023)
module.CalendarWorkbook(doc, store).render_year(2026)
module.watch_events(context, doc, store)
module.watch_events(context, doc, store)
assert len(module.LISTENERS) == 1
doc.storeAsURL(url, ())
doc.close(True)
for _ in range(40):
    if not module.LISTENERS:
        break
    time.sleep(0.1)
assert not module.LISTENERS, "Listener was not released when the document closed"
doc = desktop.loadComponentFromURL(url, "_blank", 0, ())
try:
    sheet = doc.Sheets.getByName("Calendar Events")
    sheet.IsVisible = True
    doc.CurrentController.setActiveSheet(sheet)
    day = doc.Sheets.getByName("Aralık").getCellByPosition(0, 5)
    assert day.String == "21", repr(day.String)
    for column, value in enumerate(("Manual", "2026-12-21", "09:30", "10:00")):
        sheet.getCellByPosition(column, 1).setFormula(value)
    for _ in range(40):
        if "09:30 Manual" in day.String:
            break
        time.sleep(0.1)
    assert "09:30 Manual" in day.String, repr(day.String)
    assert doc.CurrentController.ActiveSheet.Name == "Calendar Events"
    sheet.getCellByPosition(0, 1).setString("Changed")
    assert "09:30 Changed" in day.String, repr(day.String)
    sheet.getCellByPosition(1, 1).setFormula("2026-12-22")
    assert "Changed" not in day.String, repr(day.String)
    next_day = doc.Sheets.getByName("Aralık").getCellByPosition(1, 5)
    assert "09:30 Changed" in next_day.String, repr(next_day.String)
    sheet.getCellByPosition(0, 1).setString("")
    assert "Changed" not in next_day.String, repr(next_day.String)
    sheet.getCellByPosition(0, 1).setString("Restored")
    assert "09:30 Restored" in next_day.String
    doc.store()
    doc.close(True)
    doc = desktop.loadComponentFromURL(url, "_blank", 0, ())
    sheet = doc.Sheets.getByName("Calendar Events")
    next_day = doc.Sheets.getByName("Aralık").getCellByPosition(1, 5)
    assert "09:30 Restored" in next_day.String
    sheet.getRows().removeByIndex(1, 1)
    assert "Restored" not in next_day.String
    print("Calendar UNO: automatic add, edit, move, reopen and delete passed.")
finally:
    doc.close(True)
