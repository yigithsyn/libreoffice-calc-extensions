import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch


RUNTIME_PATH = (
    Path(__file__).resolve().parents[1]
    / "ipython-extension"
    / "console_runtime.py"
)
spec = importlib.util.spec_from_file_location("console_runtime", RUNTIME_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError("Unable to load console_runtime.py for tests.")
console_runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(console_runtime)


try:
    import IPython
except ImportError:
    IPython = None


@unittest.skipIf(IPython is None, "IPython is not installed in this test Python.")
class ConsoleSessionTests(unittest.TestCase):
    def test_expression_output_and_namespace_persist_between_commands(self):
        session = console_runtime.ConsoleSession()
        self.assertEqual(session.execute("x = 40"), "")
        self.assertTrue(session.execute("x + 2").endswith("42\n"))

    def test_captures_print_and_expression_output(self):
        session = console_runtime.ConsoleSession()
        output = session.execute("print('hello')\n3 * 7")
        self.assertIn("hello\n", output)
        self.assertTrue(output.endswith("21\n"))

    def test_reports_syntax_and_runtime_errors_without_ending_session(self):
        session = console_runtime.ConsoleSession()
        syntax_error = session.execute("if:")
        runtime_error = session.execute("1 / 0")

        self.assertIn("SyntaxError", syntax_error)
        self.assertIn("ZeroDivisionError", runtime_error)
        self.assertTrue(session.execute("6 * 7").endswith("42\n"))

    def test_system_exit_is_displayed_without_ending_session(self):
        session = console_runtime.ConsoleSession()
        output = session.execute("raise SystemExit('stop')")

        self.assertIn("SystemExit: stop", output)
        self.assertTrue(session.execute("6 * 7").endswith("42\n"))

    def test_ignores_empty_commands(self):
        session = console_runtime.ConsoleSession()
        self.assertEqual(session.execute("  \n"), "")

    def test_reads_only_loaded_cell_names_and_refreshes_them_each_command(self):
        values = {"A3": 25, "B5": 4}
        reads = []

        def read_cell(address):
            reads.append(address)
            return values[address]

        session = console_runtime.ConsoleSession(read_cell)
        self.assertEqual(session.execute("import math"), "")
        self.assertTrue(session.execute("math.sqrt(A3) + B5").endswith("9.0\n"))
        values["A3"] = 64
        self.assertTrue(session.execute("math.sqrt(A3)").endswith("8.0\n"))

        self.assertEqual(reads, ["A3", "B5", "A3"])

    def test_cell_references_inside_ipython_magic_are_read(self):
        reads = []
        session = console_runtime.ConsoleSession(
            lambda address: reads.append(address) or 25
        )
        session.execute("import math")

        output = session.execute("%time math.sqrt(A3)")

        self.assertIn("5.0", output)
        self.assertEqual(reads, ["A3"])

    def test_cell_address_must_be_within_calc_limits(self):
        reads = []
        session = console_runtime.ConsoleSession(
            lambda address: reads.append(address) or 10
        )

        output = session.execute("XFD1048576 + XFE1")

        self.assertEqual(reads, ["XFD1048576"])
        self.assertEqual(session.namespace["XFD1048576"], 10)
        self.assertIn("NameError", output)

    def test_cell_reference_assignment_is_not_read_as_a_cell(self):
        reads = []
        session = console_runtime.ConsoleSession(
            lambda address: reads.append(address) or 10
        )

        session.execute("A1 = 7")

        self.assertEqual(reads, [])
        self.assertEqual(session.namespace["A1"], 7)

    def test_ipython_magics_and_history_are_available(self):
        session = console_runtime.ConsoleSession()
        output = session.execute("%pwd")

        self.assertIn(repr(str(Path.cwd())), output)
        self.assertIn("InteractiveShell", session.execute("get_ipython()"))

    def test_calc_help_magic_and_builtin_magics_work_in_each_session(self):
        first = console_runtime.ConsoleSession()
        second = console_runtime.ConsoleSession()
        for session in (first, second):
            output = session.execute("%calc_yardim")
            for expected in ("read_range", "write_range", "sheet_names", "create_sheet", "show_plot",
                             "fig.savefig", "gizli", "%lsmagic"):
                self.assertIn(expected.lower(), output.lower())
            self.assertIn(repr(str(Path.cwd())), session.execute("%pwd"))
            self.assertIn("calc_yardim", session.execute("%lsmagic"))
            self.assertIn("Kullanım: %calc_yardim", session.execute("%calc_yardim extra"))

    def test_calc_help_does_not_replace_an_existing_magic(self):
        shell = MagicMock()
        existing = object()
        shell.magics_manager.magics = {"line": {"calc_yardim": existing}, "cell": {}}
        with self.assertRaisesRegex(RuntimeError, "çakışıyor"):
            console_runtime.register_calc_help(shell)
        shell.register_magic_function.assert_not_called()
        self.assertIs(shell.magics_manager.magics["line"]["calc_yardim"], existing)

    def test_completion_and_ipython_history_remain_in_memory(self):
        session = console_runtime.ConsoleSession()
        fragment, matches = session.complete("math.sq", 7)
        self.assertIn("sqrt", matches[0])
        self.assertTrue("math.sq".endswith(fragment))
        self.assertEqual(session.shell.history_manager.hist_file, ":memory:")

    def test_interactive_shell_preserves_the_main_module(self):
        main_module = sys.modules["__main__"]

        console_runtime.ConsoleSession()

        self.assertIs(sys.modules["__main__"], main_module)

    def test_function_and_comprehension_use_session_namespace(self):
        session = console_runtime.ConsoleSession()
        session.execute("x = 40")
        session.execute("def f(): return x + 2")
        self.assertTrue(session.execute("f()").endswith("42\n"))
        self.assertTrue(session.execute("sum(x for _ in range(2))").endswith("80\n"))

    def test_interactive_sessions_have_separate_namespaces(self):
        first = console_runtime.ConsoleSession()
        second = console_runtime.ConsoleSession()
        first.execute("x = 10")
        second.execute("x = 20")
        self.assertTrue(first.execute("sum(x for _ in range(2))").endswith("20\n"))
        self.assertTrue(second.execute("sum(x for _ in range(2))").endswith("40\n"))

    def test_scientific_modules_are_available_in_a_new_session(self):
        session = console_runtime.ConsoleSession()
        self.assertTrue(session.execute("math.sqrt(25)").endswith("5.0\n"))
        self.assertTrue(session.execute("int(numpy.sum([1, 2]))").endswith("3\n"))
        self.assertIn("'scipy'", session.execute("scipy.__name__"))
        self.assertIn("IPython {}".format(IPython.__version__), session.kernel_info)
        self.assertIn("Python {}".format(".".join(map(str, sys.version_info[:3]))),
                      session.kernel_info)

    def test_missing_scientific_module_is_reported_at_startup(self):
        real_import = console_runtime.importlib.import_module

        def import_module(name):
            if name == "scipy":
                raise ImportError("scipy unavailable")
            return real_import(name)

        with patch.object(console_runtime.importlib, "import_module", side_effect=import_module):
            session = console_runtime.ConsoleSession()

        self.assertNotIn("scipy", session.namespace)
        self.assertIn("scipy yüklenemedi: scipy unavailable", session.startup_errors)
        self.assertIn("numpy", session.namespace)


class MissingIPythonTests(unittest.TestCase):
    def test_reports_missing_ipython_dependency_explicitly(self):
        session = console_runtime.ConsoleSession()
        session.shell = None
        session._ipython_error = ImportError("No module named IPython")

        output = session.execute("1 + 1")

        self.assertIn("IPython is not available", output)
        self.assertIn("No module named IPython", output)


class SheetCellsTests(unittest.TestCase):
    def test_create_sheet_rejects_invalid_duplicate_and_readonly(self):
        document = MagicMock()
        document.isReadonly.return_value = False
        sheets = document.getSheets.return_value
        sheets.hasByName.return_value = True
        workbook = console_runtime.WorkbookSheets(lambda: document)
        for name in ("", None, 42):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Sayfa adı"):
                workbook.create_sheet(name)
        with self.assertRaisesRegex(ValueError, "zaten mevcut"):
            workbook.create_sheet("Existing")
        document.isReadonly.return_value = True
        with self.assertRaisesRegex(ValueError, "salt okunur"):
            workbook.create_sheet("New")
        sheets.insertNewByName.assert_not_called()

    def test_address_validation(self):
        bounds = console_runtime.range_bounds
        self.assertEqual(bounds("a1:XFD1048576"), (0, 0, 16383, 1048575))
        for invalid in ("A0", "XFE1", "A1048577", "B2:A1", "Sheet1.A1", "A1:B2:C3"):
            with self.subTest(address=invalid), self.assertRaises(ValueError):
                bounds(invalid)

    def test_range_data_validated_before_writing(self):
        sheet = MagicMock()
        cells = console_runtime.SheetCells(lambda: sheet)
        for values in ([[1, 2]], [[1, 2], [3]], [[1, 2], [3, object()]],
                       [[1, 2], [3, float("nan")]], [[1, 2], [3, 2**53 + 1]]):
            with self.subTest(values=values), self.assertRaises((ValueError, TypeError)):
                cells.write_range("A1:B2", values)
        sheet.getCellRangeByPosition.assert_not_called()
        cells.write_range("A1:B2", [[1, "=1+2"], [3, 4]])
        sheet.getCellRangeByPosition.return_value.setDataArray.assert_called_once_with(
            ((1.0, "=1+2"), (3.0, 4.0))
        )

    def test_formula_requires_one_cell_and_equals_prefix(self):
        sheet = MagicMock()
        cells = console_runtime.SheetCells(lambda: sheet)
        for address, formula in (("A1:B2", "=1"), ("A1", "1"), ("A1", 1)):
            with self.subTest(address=address, formula=formula), self.assertRaises(ValueError):
                cells.set_formula(address, formula)
        sheet.getCellByPosition.assert_not_called()

    def test_explicit_cells_reject_ranges_and_qualified_addresses(self):
        sheet = MagicMock()
        cells = console_runtime.SheetCells(lambda: sheet)
        for address in ("A1:B2", "Other.A1", "A0"):
            with self.subTest(address=address), self.assertRaises(ValueError):
                cells[address] = 4
            with self.assertRaises(ValueError):
                cells[address]
        sheet.getCellByPosition.assert_not_called()

    def test_workbook_lookup_resolves_sheet_name_each_time(self):
        document = MagicMock()
        sheets = document.getSheets.return_value
        sheets.getElementNames.return_value = ("First", "Other")
        sheets.hasByName.side_effect = lambda name: name == "Other"
        workbook = console_runtime.WorkbookSheets(lambda: document)
        self.assertEqual(workbook.names(), ("First", "Other"))
        with self.assertRaisesRegex(ValueError, "Sayfa bulunamadı"):
            workbook.sheet("Missing")
        for name in ("", None):
            with self.assertRaises(ValueError):
                workbook.sheet(name)
        cells = workbook.sheet("Other")
        cells["A1"] = 3
        sheets.getByName.return_value.getCellByPosition.return_value.setDataArray.assert_called_once_with(((3.0,),))
        sheets.hasByName.return_value = False
        sheets.hasByName.side_effect = None
        with self.assertRaisesRegex(ValueError, "Sayfa bulunamadı"):
            cells["A1"] = 5


if __name__ == "__main__":
    unittest.main()
