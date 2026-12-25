import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace


path = Path(__file__).resolve().parents[1] / "ipython-extension" / "console_history.py"
spec = importlib.util.spec_from_file_location("console_history", path)
if spec is None or spec.loader is None:
    raise RuntimeError("Unable to load console_history.py for tests.")
history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(history)


class HistoryTests(unittest.TestCase):
    def test_global_history_appends_exact_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.jsonl"
            store = history.GlobalHistory(path)
            store.append("=1 + 1")
            store.append("print('ğ')\nprint('x')")
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(
                [record["command"] for record in records],
                ["=1 + 1", "print('ğ')\nprint('x')"],
            )

    def test_navigation_restores_draft_and_boundaries(self):
        navigator = history.HistoryNavigator()
        load = lambda: ["first", "second"]
        self.assertEqual(navigator.previous("draft", load), "second")
        self.assertEqual(navigator.previous("second", load), "first")
        self.assertEqual(navigator.previous("first", load), "first")
        self.assertEqual(navigator.next("first"), "second")
        self.assertEqual(navigator.next("second"), "draft")
        self.assertEqual(navigator.next("draft"), "draft")
        navigator.reset()
        self.assertEqual(navigator.previous("new draft", lambda: []), "new draft")

    def test_readonly_and_single_sheet_files_report_failure(self):
        readonly = SimpleNamespace(isReadonly=lambda: True)
        with self.assertRaisesRegex(ValueError, "salt okunur"):
            history.WorkbookHistory(readonly).append("1 + 1")
        csv = SimpleNamespace(isReadonly=lambda: False, getURL=lambda: "file:///test.csv")
        with self.assertRaisesRegex(ValueError, "biçimi"):
            history.WorkbookHistory(csv).append("1 + 1")


if __name__ == "__main__":
    unittest.main()
