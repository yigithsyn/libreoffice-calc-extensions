import importlib.util
from datetime import date
from pathlib import Path
import unittest


CORE_PATH = Path(__file__).resolve().parents[1] / "calendar-extension" / "calendar_core.py"
spec = importlib.util.spec_from_file_location("calendar_core", CORE_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError("Unable to load calendar_core.py for tests.")
calendar_core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calendar_core)


class CalendarCoreTests(unittest.TestCase):
    def test_month_dates_are_monday_first_and_pad_other_months(self):
        weeks = calendar_core.month_dates(2024, 2)
        self.assertEqual(len(weeks), 5)
        self.assertEqual(weeks[0], [None, None, None, date(2024, 2, 1),
                                    date(2024, 2, 2), date(2024, 2, 3), date(2024, 2, 4)])
        self.assertEqual(weeks[-1][-1], None)
        days = [day for week in weeks for day in week if day is not None]
        self.assertEqual(len(days), 29)
        self.assertEqual(days[0], date(2024, 2, 1))
        self.assertEqual(days[-1], date(2024, 2, 29))

    def test_month_sheet_names_use_turkish_month_names(self):
        self.assertEqual(calendar_core.month_sheet_name(1), "Ocak")
        self.assertEqual(calendar_core.month_sheet_name(2), "Şubat")

    def test_day_cell_includes_sorted_events(self):
        events = [
            {"title": "Design", "start": "13:00"},
            {"title": "Planning", "start": "09:00"},
        ]
        self.assertEqual(
            calendar_core.format_day_cell(date(2026, 12, 21), events),
            "21\n09:00 Planning\n13:00 Design",
        )

    def test_event_validation_checks_required_fields_and_times(self):
        event = calendar_core.validate_event(
            "  Design review ", "2026-12-21", "09:30", "10:00", "  Agenda  "
        )
        self.assertEqual(event["title"], "Design review")
        self.assertEqual(event["description"], "Agenda")
        for values in (
            (" ", "2026-12-21", "09:30", "10:00", ""),
            ("Review", "not-a-date", "09:30", "10:00", ""),
            ("Review", "2026-12-21", "10:00", "09:30", ""),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                calendar_core.validate_event(*values)


if __name__ == "__main__":
    unittest.main()
