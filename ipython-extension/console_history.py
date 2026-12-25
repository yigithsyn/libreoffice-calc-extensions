import json
import os
from datetime import datetime, timezone
from pathlib import Path


HISTORY_SHEET = "IPython_Gecmis"
HISTORY_MARKER = "Calc IPython command history v1"
MAX_ROW = 1048575


class GlobalHistory:
    def __init__(self, path=None):
        self.path = (
            Path(path) if path is not None
            else Path.home() / ".calc-ipython" / "history.jsonl"
        )

    def append(self, source):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        record = json.dumps(
            {"time": datetime.now(timezone.utc).isoformat(), "command": source},
            ensure_ascii=False,
        ) + "\n"
        descriptor = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8", newline="\n") as history:
            history.write(record)


class WorkbookHistory:
    def __init__(self, document):
        self.document = document

    def _find_sheet(self):
        sheets = self.document.getSheets()
        for name in sheets.getElementNames():
            if name == HISTORY_SHEET or (
                name.startswith(HISTORY_SHEET + "_")
                and name[len(HISTORY_SHEET) + 1:].isdigit()
            ):
                sheet = sheets.getByName(name)
                if sheet.getCellByPosition(0, 0).getString() == HISTORY_MARKER:
                    return sheet
        return None

    @staticmethod
    def _last_row(sheet):
        cursor = sheet.createCursor()
        cursor.gotoEndOfUsedArea(True)
        return cursor.getRangeAddress().EndRow

    def read(self):
        sheet = self._find_sheet()
        if sheet is None:
            return []
        last_row = self._last_row(sheet)
        if last_row == 0:
            return []
        rows = sheet.getCellRangeByPosition(0, 1, 0, last_row).getDataArray()
        return [row[0] for row in rows if isinstance(row[0], str) and row[0]]

    def append(self, source):
        if self.document.isReadonly():
            raise ValueError("Çalışma kitabı salt okunur.")
        url = self.document.getURL().lower().split("?", 1)[0]
        if url.endswith((".csv", ".txt", ".tsv", ".html", ".htm", ".dbf", ".dif", ".slk")):
            raise ValueError("Bu dosya biçimi geçmiş sayfasını koruyamaz; ODS olarak kaydedin.")

        sheet = self._find_sheet()
        if sheet is None:
            sheets = self.document.getSheets()
            name = HISTORY_SHEET
            suffix = 1
            while sheets.hasByName(name):
                name = "{}_{}".format(HISTORY_SHEET, suffix)
                suffix += 1
            sheets.insertNewByName(name, sheets.getCount())
            sheet = sheets.getByName(name)
            sheet.getCellByPosition(0, 0).setString(HISTORY_MARKER)

        row = self._last_row(sheet) + 1
        if row > MAX_ROW:
            raise ValueError("Geçmiş sayfasında boş satır kalmadı.")
        sheet.getCellByPosition(0, row).setString(source)


class HistoryNavigator:
    def __init__(self):
        self.reset()

    def reset(self):
        self.entries = None
        self.position = 0
        self.draft = ""

    def previous(self, current, load):
        if self.entries is None:
            self.entries = load()
            self.position = len(self.entries)
            self.draft = current
        if self.position:
            self.position -= 1
        return self.entries[self.position] if self.entries else current

    def next(self, current):
        if self.entries is None:
            return current
        if self.position < len(self.entries):
            self.position += 1
        if self.position == len(self.entries):
            return self.draft
        return self.entries[self.position]
