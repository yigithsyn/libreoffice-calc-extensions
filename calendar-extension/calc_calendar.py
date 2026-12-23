import os
import sys
from datetime import date, timedelta

import uno
import unohelper
from com.sun.star.task import XJob, XJobExecutor
from com.sun.star.util import XModifyListener

extension_dir = os.path.dirname(__file__)
if extension_dir not in sys.path:
    sys.path.insert(0, extension_dir)
import calendar_core


SERVICE = "org.yigithsyn.calc.calendar.Calendar"
EVENTS_SHEET = "Calendar Events"
SHEET_MARKER = "org.yigithsyn.calc.calendar.month"
HEADERS = ("Title", "Date", "Start", "End", "Description")
LISTENERS = []


def create_control(model, name, kind, x, y, width, height, **properties):
    control = model.createInstance("com.sun.star.awt.UnoControl{}Model".format(kind))
    control.PositionX, control.PositionY = x, y
    control.Width, control.Height = width, height
    for key, value in properties.items():
        setattr(control, key, value)
    model.insertByName(name, control)
    return control


class EventStore:
    def __init__(self, document):
        self.document = document
        sheets = document.getSheets()
        if sheets.hasByName(EVENTS_SHEET):
            self.sheet = sheets.getByName(EVENTS_SHEET)
            self._validate_header()
        else:
            sheets.insertNewByName(EVENTS_SHEET, sheets.getCount())
            self.sheet = sheets.getByName(EVENTS_SHEET)
            self.sheet.getCellRangeByPosition(0, 0, len(HEADERS) - 1, 0).setDataArray((HEADERS,))
            self.sheet.IsVisible = False

    def _validate_header(self):
        actual = tuple(
            self.sheet.getCellByPosition(index, 0).String
            for index in range(len(HEADERS))
        )
        if actual != HEADERS:
            raise RuntimeError(
                "'{}' sayfasının başlıkları beklenen biçimde değil.".format(EVENTS_SHEET)
            )

    def _value(self, cell, column):
        if column not in (1, 2, 3):
            return cell.String
        if cell.getError():
            raise ValueError("Tarih veya saat hücresindeki formül hatalı.")
        if cell.getPropertyValue("FormulaResultType") != uno.Enum(
            "com.sun.star.table.CellContentType", "VALUE"
        ):
            return cell.String
        value = cell.Value
        if column == 1:
            if not value.is_integer():
                raise ValueError("Tarih hücresi saat içermemelidir.")
            null_date = self.document.getPropertyValue("NullDate")
            try:
                return (date(null_date.Year, null_date.Month, null_date.Day)
                        + timedelta(days=int(value))).isoformat()
            except (OverflowError, ValueError) as exc:
                raise ValueError("Tarih geçerli aralığın dışında.") from exc
        minutes = round(value * 1440)
        if not 0 <= value < 1 or abs(value * 1440 - minutes) > 1e-6 or minutes >= 1440:
            raise ValueError("Saatler HH:MM biçiminde olmalıdır.")
        return "{:02d}:{:02d}".format(*divmod(minutes, 60))

    def read(self, allow_incomplete=False):
        self._validate_header()
        cursor = self.sheet.createCursor()
        cursor.gotoEndOfUsedArea(True)
        last_row = cursor.getRangeAddress().EndRow
        events = []
        for row in range(1, last_row + 1):
            cells = tuple(self.sheet.getCellByPosition(column, row) for column in range(len(HEADERS)))
            if all(cell.getType() == uno.Enum("com.sun.star.table.CellContentType", "EMPTY")
                   for cell in cells):
                continue
            if allow_incomplete and any(not cell.String.strip() for cell in cells[:4]):
                continue
            try:
                values = [self._value(cell, column) for column, cell in enumerate(cells)]
                event = calendar_core.validate_event(*values)
            except ValueError as exc:
                raise ValueError(
                    "{} sayfası, satır {}: {}".format(EVENTS_SHEET, row + 1, exc)
                ) from exc
            event["row"] = row
            events.append(event)
        return events

    def add(self, event):
        cursor = self.sheet.createCursor()
        cursor.gotoEndOfUsedArea(True)
        row = max(1, cursor.getRangeAddress().EndRow + 1)
        self._write(row, event)

    def update(self, row, event):
        if row < 1:
            raise ValueError("Etkinlik satırı geçersiz.")
        self._write(row, event)

    def delete(self, row):
        if row < 1:
            raise ValueError("Etkinlik satırı geçersiz.")
        self.sheet.getRows().removeByIndex(row, 1)

    def _write(self, row, event):
        values = tuple(event[key] for key in ("title", "date", "start", "end", "description"))
        self.sheet.getCellRangeByPosition(0, row, len(HEADERS) - 1, row).setDataArray((values,))


class EventSheetListener(unohelper.Base, XModifyListener):
    def __init__(self, context, document, store):
        self.context, self.document, self.store = context, document, store
        self.refreshing = False
        self.last_error = None

    def modified(self, event):
        if self.refreshing:
            return
        self.refreshing = True
        try:
            sheets = self.document.getSheets()
            months = []
            for month in range(1, 13):
                name = calendar_core.month_sheet_name(month)
                if sheets.hasByName(name):
                    marker = sheets.getByName(name).getCellByPosition(8, 0).String.split("|")
                    if len(marker) == 3 and marker[0] == SHEET_MARKER and marker[2] == str(month):
                        months.append((int(marker[1]), month))
            if months:
                events = self.store.read(allow_incomplete=True)
                workbook = CalendarWorkbook(self.document, self.store)
                for year, month in months:
                    workbook._render_month(year, month, events)
            self.last_error = None
        except (ValueError, RuntimeError) as exc:
            message = str(exc)
            if message != self.last_error:
                self.last_error = message
                show_message(self.context, "Takvim Hatası", message, error=True)
        finally:
            self.refreshing = False

    def disposing(self, event):
        if self in LISTENERS:
            LISTENERS.remove(self)


def watch_events(context, document, store):
    for listener in LISTENERS:
        if listener.document == document and listener.store.sheet == store.sheet:
            return
    listener = EventSheetListener(context, document, store)
    store.sheet.addModifyListener(listener)
    LISTENERS.append(listener)


class CalendarDocumentJob(unohelper.Base, XJob):
    def __init__(self, context):
        self.context = context

    def execute(self, args):
        environment = next((arg.Value for arg in args if arg.Name == "Environment"), ())
        document = next((arg.Value for arg in environment if arg.Name == "Model"), None)
        if (document is not None
                and document.supportsService("com.sun.star.sheet.SpreadsheetDocument")
                and document.getSheets().hasByName(EVENTS_SHEET)):
            try:
                store = EventStore(document)
                watch_events(self.context, document, store)
            except (ValueError, RuntimeError) as exc:
                show_message(self.context, "Takvim Hatası", str(exc), error=True)
        return None


class CalendarWorkbook:
    def __init__(self, document, store):
        self.document = document
        self.store = store

    def render_year(self, year):
        sheets = self.document.getSheets()
        self._migrate_legacy_sheets()
        for month in range(1, 13):
            name = calendar_core.month_sheet_name(month)
            if sheets.hasByName(name):
                sheet = sheets.getByName(name)
                marker = sheet.getCellByPosition(8, 0).String
                if not marker.startswith(SHEET_MARKER + "|"):
                    raise RuntimeError(
                        "'{}' adlı sayfa takvim sayfası değil; üzerine yazılmadı.".format(name)
                    )
        events = self.store.read()
        for month in range(1, 13):
            self._render_month(year, month, events)
        month = date.today().month if year == date.today().year else 1
        self.document.getCurrentController().setActiveSheet(
            self.document.getSheets().getByName(calendar_core.month_sheet_name(month))
        )

    def _migrate_legacy_sheets(self):
        sheets = self.document.getSheets()
        migrations = []
        for index in range(sheets.getCount()):
            sheet = sheets.getByIndex(index)
            if sheet.getCellByPosition(8, 0).String != SHEET_MARKER:
                continue
            identity = self._legacy_identity(sheet.Name)
            if identity is not None:
                year, month = identity
                migrations.append((sheet, year, month))

        for sheet, year, month in migrations:
            target = calendar_core.month_sheet_name(month)
            if sheets.hasByName(target) and sheets.getByName(target).Name != sheet.Name:
                raise RuntimeError(
                    "'{}' adlı sayfa zaten var; eski takvim sekmesi taşınamadı.".format(target)
                )
            sheet.Name = target
            sheet.getCellByPosition(8, 0).String = self._month_marker(year, month)

    @staticmethod
    def _legacy_identity(name):
        try:
            if name.startswith("Takvim "):
                month_name, year_text = name[len("Takvim "):].rsplit(" ", 1)
                month = calendar_core.MONTH_NAMES.index(month_name) + 1
                return int(year_text), month
            if name.startswith("Takvim-"):
                year_text, month_text = name[len("Takvim-"):].split("-")
                return int(year_text), int(month_text)
        except (ValueError, IndexError):
            return None
        return None

    @staticmethod
    def _month_marker(year, month):
        return "{}|{}|{}".format(SHEET_MARKER, year, month)

    def _render_month(self, year, month, events):
        sheets = self.document.getSheets()
        name = calendar_core.month_sheet_name(month)
        if sheets.hasByName(name):
            sheet = sheets.getByName(name)
            if not sheet.getCellByPosition(8, 0).String.startswith(SHEET_MARKER + "|"):
                raise RuntimeError(
                    "'{}' adlı sayfa takvim sayfası değil; üzerine yazılmadı.".format(name)
                )
        else:
            sheets.insertNewByName(name, sheets.getCount())
            sheet = sheets.getByName(name)
            sheet.getColumns().getByIndex(8).IsVisible = False

        sheet.getCellByPosition(8, 0).String = self._month_marker(year, month)
        event_map = {}
        for event in events:
            event_map.setdefault(event["date"], []).append(event)
        weeks = calendar_core.month_dates(year, month)
        rows = [["" for _ in range(7)] for _ in range(8)]
        for week_index, week in enumerate(weeks):
            for weekday, day in enumerate(week):
                if day is not None:
                    rows[week_index + 2][weekday] = calendar_core.format_day_cell(
                        day, event_map.get(day.isoformat(), ())
                    )
        sheet.getCellRangeByPosition(0, 0, 6, 7).setDataArray(
            tuple(tuple(row) for row in rows)
        )
        sheet.getCellRangeByPosition(0, 0, 6, 0).getCellByPosition(0, 0).Formula = (
            '=TEXT(DATE({};{};1);"MMMM")'.format(year, month)
        )
        for weekday in range(7):
            sheet.getCellByPosition(weekday, 1).Formula = (
                '=TEXT(DATE(2024;1;1)+{};"DDD")'.format(weekday)
            )

        title = sheet.getCellRangeByPosition(0, 0, 6, 0)
        title.HoriJustify = uno.Enum("com.sun.star.table.CellHoriJustify", "CENTER")
        title.CharWeight = 150.0
        title.CharHeight = 18.0
        for column in range(7):
            column_cells = sheet.getCellRangeByPosition(column, 1, column, 1)
            column_cells.HoriJustify = uno.Enum("com.sun.star.table.CellHoriJustify", "CENTER")
            column_cells.CharWeight = 150.0
            column_cells.CellBackColor = 0xDCE6F1
            sheet.getColumns().getByIndex(column).Width = 2800

        for row in range(2, 8):
            sheet.getRows().getByIndex(row).Height = 2500
            for column in range(7):
                cell = sheet.getCellByPosition(column, row)
                cell.IsTextWrapped = True
                cell.VertJustify = uno.Enum("com.sun.star.table.CellVertJustify", "TOP")
                cell.CharHeight = 10.0
                cell.CellBackColor = 0xF2F2F2 if column >= 5 else 0xFFFFFF
                if cell.String and "\n" in cell.String:
                    cell.CellBackColor = 0xEAF2F8
        sheet.getRows().getByIndex(0).Height = 900
        sheet.getRows().getByIndex(1).Height = 650


def selected_calendar_date(document, required):
    controller = document.getCurrentController()
    sheet = controller.getActiveSheet()
    try:
        month = calendar_core.MONTH_NAMES.index(sheet.Name) + 1
    except ValueError:
        if required:
            raise ValueError("Önce takvim sayfasında bir gün hücresi seçin.")
        return None
    try:
        marker = sheet.getCellByPosition(8, 0).String.split("|")
        if len(marker) != 3 or marker[0] != SHEET_MARKER or int(marker[2]) != month:
            raise ValueError
        year = int(marker[1])
    except (ValueError, IndexError) as exc:
        raise RuntimeError("Seçilen ay sayfası takvim yılı bilgisi içermiyor.") from exc

    selection = controller.getSelection()
    try:
        address = selection.getCellAddress()
        row, column = address.Row, address.Column
    except AttributeError:
        address = selection.getRangeAddress()
        row, column = address.StartRow, address.StartColumn
    weeks = calendar_core.month_dates(year, month)
    week_index = row - 2
    if column < 0 or column > 6 or week_index < 0 or week_index >= len(weeks):
        raise ValueError("Önce takvimdeki bir gün hücresini seçin.")
    selected = weeks[week_index][column]
    if selected is None:
        raise ValueError("Seçilen hücre bu aya ait bir gün değil.")
    return selected


def show_message(context, title, message, error=False):
    manager = context.ServiceManager
    toolkit = manager.createInstanceWithContext("com.sun.star.awt.Toolkit", context)
    kind = "ERRORBOX" if error else "INFOBOX"
    box = toolkit.createMessageBox(
        None, uno.Enum("com.sun.star.awt.MessageBoxType", kind), 1, title, message
    )
    box.execute()


def ask_year(context):
    manager = context.ServiceManager
    model = manager.createInstanceWithContext("com.sun.star.awt.UnoControlDialogModel", context)
    model.PositionX, model.PositionY = 120, 100
    model.Width, model.Height, model.Title = 220, 95, "Takvim Oluştur"
    create_control(
        model, "label", "FixedText", 8, 8, 190, 16,
        Label="Takvim yılı:",
    )
    create_control(
        model, "year", "Edit", 8, 27, 90, 20,
        Text=str(date.today().year),
    )
    create_control(
        model, "ok", "Button", 82, 60, 58, 22,
        Label="Tamam", PushButtonType=1,
    )
    create_control(
        model, "cancel", "Button", 148, 60, 58, 22,
        Label="İptal", PushButtonType=2,
    )
    dialog = manager.createInstanceWithContext("com.sun.star.awt.UnoControlDialog", context)
    dialog.setModel(model)
    dialog.createPeer(
        manager.createInstanceWithContext("com.sun.star.awt.Toolkit", context), None
    )
    try:
        if dialog.execute() != 1:
            return None
        try:
            year = int(dialog.getControl("year").getText())
        except ValueError as exc:
            raise ValueError("Yıl dört basamaklı bir sayı olmalıdır.") from exc
        if year < 1900 or year > 9998:
            raise ValueError("Yıl 1900 ile 9998 arasında olmalıdır.")
        return year
    finally:
        dialog.dispose()


def event_form(context, event_date, event=None, title="Etkinlik Ekle"):
    manager = context.ServiceManager
    model = manager.createInstanceWithContext("com.sun.star.awt.UnoControlDialogModel", context)
    model.PositionX, model.PositionY = 120, 100
    model.Width, model.Height, model.Title = 300, 228, title
    fields = (
        ("Başlık", "title", 8, 8, 270, 20),
        ("Tarih (YYYY-MM-DD)", "date", 8, 43, 270, 20),
        ("Başlangıç (HH:MM)", "start", 8, 78, 128, 20),
        ("Bitiş (HH:MM)", "end", 150, 78, 128, 20),
        ("Açıklama", "description", 8, 113, 270, 20),
    )
    defaults = event or {
        "title": "", "date": event_date.isoformat(),
        "start": "09:00", "end": "10:00", "description": "",
    }
    for label, name, x, y, width, height in fields:
        create_control(
            model, name + "_label", "FixedText", x, y, width, 14, Label=label
        )
        create_control(
            model, name, "Edit", x, y + 15, width, height, Text=defaults[name]
        )
    create_control(
        model, "ok", "Button", 154, 184, 58, 22,
        Label="Tamam", PushButtonType=1,
    )
    create_control(
        model, "cancel", "Button", 220, 184, 58, 22,
        Label="İptal", PushButtonType=2,
    )
    dialog = manager.createInstanceWithContext("com.sun.star.awt.UnoControlDialog", context)
    dialog.setModel(model)
    dialog.createPeer(
        manager.createInstanceWithContext("com.sun.star.awt.Toolkit", context), None
    )
    try:
        if dialog.execute() != 1:
            return None
        values = {
            name: dialog.getControl(name).getText()
            for _, name, _, _, _, _ in fields
        }
        return calendar_core.validate_event(
            values["title"], values["date"], values["start"],
            values["end"], values["description"],
        )
    finally:
        dialog.dispose()


def choose_event(context, events):
    if not events:
        raise ValueError("Seçilen gün için etkinlik bulunamadı.")
    manager = context.ServiceManager
    model = manager.createInstanceWithContext("com.sun.star.awt.UnoControlDialogModel", context)
    model.PositionX, model.PositionY = 120, 100
    model.Width, model.Height, model.Title = 320, 190, "Etkinlik Seç"
    create_control(
        model, "events", "ListBox", 8, 8, 304, 125,
        StringItemList=tuple(
            "{}–{}  {}".format(item["start"], item["end"], item["title"])
            for item in events
        ),
        SelectedItems=(0,),
    )
    create_control(
        model, "ok", "Button", 180, 148, 58, 22,
        Label="Tamam", PushButtonType=1,
    )
    create_control(
        model, "cancel", "Button", 246, 148, 58, 22,
        Label="İptal", PushButtonType=2,
    )
    dialog = manager.createInstanceWithContext("com.sun.star.awt.UnoControlDialog", context)
    dialog.setModel(model)
    dialog.createPeer(
        manager.createInstanceWithContext("com.sun.star.awt.Toolkit", context), None
    )
    try:
        if dialog.execute() != 1:
            return None
        index = dialog.getControl("events").getSelectedItemPos()
        return events[index] if 0 <= index < len(events) else None
    finally:
        dialog.dispose()


def confirm_delete(context):
    manager = context.ServiceManager
    toolkit = manager.createInstanceWithContext("com.sun.star.awt.Toolkit", context)
    box = toolkit.createMessageBox(
        None,
        uno.Enum("com.sun.star.awt.MessageBoxType", "QUERYBOX"),
        uno.getConstantByName("com.sun.star.awt.MessageBoxButtons.BUTTONS_YES_NO"),
        "Etkinliği Sil",
        "Seçili etkinlik silinsin mi?",
    )
    return box.execute() == uno.getConstantByName("com.sun.star.awt.MessageBoxResults.YES")


class Calendar(unohelper.Base, XJobExecutor):
    def __init__(self, context):
        self.context = context

    def trigger(self, args):
        manager = self.context.ServiceManager
        desktop = manager.createInstanceWithContext("com.sun.star.frame.Desktop", self.context)
        document = desktop.getCurrentComponent()
        if document is None or not document.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
            return
        try:
            store = EventStore(document)
            watch_events(self.context, document, store)
            workbook = CalendarWorkbook(document, store)
            if args == "open":
                year = ask_year(self.context)
                if year is not None:
                    workbook.render_year(year)
            elif args == "add":
                selected = selected_calendar_date(document, required=False) or date.today()
                event = event_form(self.context, selected)
                if event:
                    store.add(event)
                    workbook.render_year(calendar_core.parse_date(event["date"]).year)
            elif args in ("edit", "delete"):
                selected_date = selected_calendar_date(document, required=True)
                events = [
                    item for item in store.read()
                    if item["date"] == selected_date.isoformat()
                ]
                selected = choose_event(self.context, events)
                if selected is None:
                    return
                if args == "edit":
                    event = event_form(
                        self.context, selected_date, selected, "Etkinliği Düzenle"
                    )
                    if event:
                        store.update(selected["row"], event)
                        workbook.render_year(calendar_core.parse_date(event["date"]).year)
                elif confirm_delete(self.context):
                    store.delete(selected["row"])
                    workbook.render_year(selected_date.year)
        except Exception as exc:
            show_message(self.context, "Takvim Hatası", str(exc), error=True)


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Calendar, SERVICE, (SERVICE,))
g_ImplementationHelper.addImplementation(
    CalendarDocumentJob, "org.yigithsyn.calc.calendar.DocumentJob",
    ("org.yigithsyn.calc.calendar.DocumentJob",),
)
