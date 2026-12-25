import ast
import contextlib
import importlib
import io
import math
import numbers
import re
import sys
import traceback
import types


CELL_REFERENCE = re.compile(r"([A-Za-z]{1,3})([1-9][0-9]*)\Z")
MAX_COLUMN = 16384
MAX_ROW = 1048576

CALC_HELP = """\
Calc IPython Konsolu - kısa yardım (%calc_yardim)
Komut: Enter veya Çalıştır | Geçmiş: yukarı/aşağı | Tamamlama: Tab
Aktif sayfa: A1, A1 = 5, read_range("A1:B2")
Yazma: write_range("A1:B2", [[1, 2], [3, 4]])
Formül: set_formula("C1", "=A1+B1")
Sayfalar: sheet_names(), sheet("Veriler")["A1"], create_sheet("Yeni")
Deneysel bağlı hesap: live_cells(True); kapatmak için live_cells(False).
Grafik: show_plot(fig); kaydetme: fig.savefig("grafik.png", backend="agg")
Başlangıç modülleri: math, numpy, scipy (kuruluysa).
Geçmiş hem yerel dosyada hem çalışma kitabında düz metin olarak tutulur;
kitap geçmişi için kitabı kaydedin. Gizli bilgileri komutlara yazmayın.
IPython magic komutlarını listelemek için %lsmagic kullanın.
"""


def register_calc_help(shell):
    name = "calc_yardim"
    if any(name in magics for magics in shell.magics_manager.magics.values()):
        raise RuntimeError("%calc_yardim mevcut bir IPython magic komutuyla çakışıyor.")

    def calc_help(line):
        if line.strip():
            raise ValueError("Kullanım: %calc_yardim")
        print(CALC_HELP, end="")

    shell.register_magic_function(calc_help, "line", name)


def cell_address(name):
    match = CELL_REFERENCE.fullmatch(name)
    if match is None:
        return None
    column_name, row_text = match.groups()
    column = 0
    for character in column_name.upper():
        column = column * 26 + ord(character) - ord("A") + 1
    row = int(row_text)
    if column <= MAX_COLUMN and row <= MAX_ROW:
        return "{}{}".format(column_name.upper(), row)
    return None


def range_bounds(address):
    if not isinstance(address, str):
        raise ValueError("Aralık adresi metin olmalıdır.")
    parts = address.split(":")
    if len(parts) not in (1, 2):
        raise ValueError("Geçersiz hücre aralığı: {}".format(address))
    parsed = []
    for part in parts:
        normalized = cell_address(part)
        if normalized is None:
            raise ValueError("Geçersiz hücre adresi: {}".format(part))
        match = CELL_REFERENCE.fullmatch(normalized)
        column = 0
        for character in match.group(1):
            column = column * 26 + ord(character) - ord("A") + 1
        parsed.append((column - 1, int(match.group(2)) - 1))
    start = parsed[0]
    end = parsed[-1]
    if end[0] < start[0] or end[1] < start[1]:
        raise ValueError("Aralığın sonu başlangıcından önce olamaz.")
    return start[0], start[1], end[0], end[1]


def cell_value(value):
    if isinstance(value, str):
        return value
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError("Hücre değeri metin veya gerçek sayı olmalıdır.")
    if isinstance(value, numbers.Integral) and abs(value) > 2**53:
        raise ValueError("Tamsayı Calc hücresinde kesin olarak gösterilemiyor.")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Hücre değeri sonlu bir sayı olmalıdır.")
    return result


class SheetCells:
    def __init__(self, sheet_provider):
        self.sheet_provider = sheet_provider

    def __getitem__(self, address):
        bounds = range_bounds(address)
        if bounds[:2] != bounds[2:]:
            raise ValueError("Tek bir hücre belirtin.")
        sheet = self.sheet_provider()
        cell = sheet.getCellByPosition(*bounds[:2])
        error = cell.getError()
        if error:
            raise ValueError("Calc hücresi {} formül hatası içeriyor ({}).".format(
                address, error
            ))
        return cell.getDataArray()[0][0]

    def __setitem__(self, address, value):
        bounds = range_bounds(address)
        if bounds[:2] != bounds[2:]:
            raise ValueError("Tek bir hücre belirtin.")
        normalized = cell_value(value)
        self.sheet_provider().getCellByPosition(*bounds[:2]).setDataArray(
            ((normalized,),)
        )

    def assign(self, address, value):
        self[address] = value
        return value

    def read_range(self, address):
        x1, y1, x2, y2 = range_bounds(address)
        sheet = self.sheet_provider()
        for row in range(y1, y2 + 1):
            for col in range(x1, x2 + 1):
                cell = sheet.getCellByPosition(col, row)
                error = cell.getError()
                if error:
                    raise ValueError(
                        "Calc aralığı {} formül hatası içeriyor ({}).".format(
                            address, error
                        )
                    )
        return sheet.getCellRangeByPosition(x1, y1, x2, y2).getDataArray()

    def write_range(self, address, values):
        x1, y1, x2, y2 = range_bounds(address)
        if isinstance(values, (str, bytes)):
            raise TypeError("Aralık verisi iki boyutlu olmalıdır.")
        rows = list(values)
        if len(rows) != y2 - y1 + 1:
            raise ValueError("Satır sayısı aralıkla eşleşmiyor.")
        normalized = []
        for row in rows:
            if isinstance(row, (str, bytes)):
                raise TypeError("Aralık verisi iki boyutlu olmalıdır.")
            row_values = list(row)
            if len(row_values) != x2 - x1 + 1:
                raise ValueError("Sütun sayısı aralıkla eşleşmiyor.")
            normalized.append(tuple(cell_value(value) for value in row_values))
        self.sheet_provider().getCellRangeByPosition(x1, y1, x2, y2).setDataArray(
            tuple(normalized)
        )

    def set_formula(self, address, formula):
        bounds = range_bounds(address)
        if bounds[:2] != bounds[2:]:
            raise ValueError("Formül için tek bir hücre belirtin.")
        if not isinstance(formula, str) or not formula.startswith("="):
            raise ValueError("Formül '=' ile başlayan bir metin olmalıdır.")
        self.sheet_provider().getCellByPosition(*bounds[:2]).setFormula(formula)


class WorkbookSheets:
    def __init__(self, document_provider):
        self.document_provider = document_provider

    def names(self):
        return tuple(self.document_provider().getSheets().getElementNames())

    def create_sheet(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError("Sayfa adı boş olmayan bir metin olmalıdır.")
        document = self.document_provider()
        if document.isReadonly():
            raise ValueError("Çalışma kitabı salt okunur.")
        sheets = document.getSheets()
        if sheets.hasByName(name):
            raise ValueError("Sayfa zaten mevcut: {}".format(name))
        sheets.insertNewByName(name, sheets.getCount())
        return self.sheet(name)

    def sheet(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError("Sayfa adı boş olmayan bir metin olmalıdır.")

        def find_sheet():
            sheets = self.document_provider().getSheets()
            if not sheets.hasByName(name):
                raise ValueError("Sayfa bulunamadı: {}".format(name))
            return sheets.getByName(name)

        find_sheet()
        return SheetCells(find_sheet)


class CellTransformer(ast.NodeTransformer):
    def __init__(self):
        self._comprehension_locals = []

    def visit_Name(self, node):
        address = cell_address(node.id)
        if (address is None or isinstance(node.ctx, ast.Del)
                or any(node.id in names for names in self._comprehension_locals)):
            return node
        return ast.copy_location(
            ast.Subscript(
                value=ast.Name(id="__calc_cells__", ctx=ast.Load()),
                slice=ast.Constant(value=address),
                ctx=node.ctx,
            ),
            node,
        )

    def visit_AnnAssign(self, node):
        node = self.generic_visit(node)
        if isinstance(node.target, ast.Subscript):
            node.simple = 0
        return node

    def visit_NamedExpr(self, node):
        address = cell_address(node.target.id)
        if address is None or any(
            node.target.id in names for names in self._comprehension_locals
        ):
            return self.generic_visit(node)
        return ast.copy_location(
            ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id="__calc_cells__", ctx=ast.Load()),
                    attr="assign", ctx=ast.Load(),
                ),
                args=[ast.Constant(value=address), self.visit(node.value)],
                keywords=[],
            ),
            node,
        )

    def visit_FunctionDef(self, node):
        return node

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def visit_ListComp(self, node):
        # The first iterable is evaluated outside the comprehension scope.
        node.generators[0].iter = self.visit(node.generators[0].iter)
        names = {
            item.id
            for generator in node.generators
            for item in ast.walk(generator.target)
            if isinstance(item, ast.Name)
        }
        self._comprehension_locals.append(names)
        try:
            for index, generator in enumerate(node.generators):
                generator.target = self.visit(generator.target)
                if index:
                    generator.iter = self.visit(generator.iter)
                generator.ifs = [self.visit(condition) for condition in generator.ifs]
            if isinstance(node, ast.DictComp):
                node.key = self.visit(node.key)
                node.value = self.visit(node.value)
            else:
                node.elt = self.visit(node.elt)
            return node
        finally:
            self._comprehension_locals.pop()

    visit_SetComp = visit_ListComp
    visit_DictComp = visit_ListComp
    visit_GeneratorExp = visit_ListComp


class CellReferenceVisitor(ast.NodeVisitor):
    def __init__(self):
        self.references = {}

    def visit_Call(self, node):
        self.generic_visit(node)
        function = node.func
        if not isinstance(function, ast.Attribute):
            return

        source_index = {
            "run_line_magic": 1,
            "run_cell_magic": 2,
        }.get(function.attr)
        if source_index is None or len(node.args) <= source_index:
            return

        source = node.args[source_index]
        if isinstance(source, ast.Constant) and isinstance(source.value, str):
            try:
                self.visit(ast.parse(source.value, mode="exec"))
            except SyntaxError:
                pass

    def visit_Name(self, node):
        if not isinstance(node.ctx, ast.Load):
            return

        address = cell_address(node.id)
        if address is not None:
            self.references[node.id] = address


class DeferredCellReferenceVisitor(CellReferenceVisitor):
    def visit_Name(self, node):
        pass

    def _visit_deferred(self, node):
        visitor = CellReferenceVisitor()
        visitor.visit(node)
        self.references.update(visitor.references)

    def visit_FunctionDef(self, node):
        self._visit_deferred(node)

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def visit_Call(self, node):
        self.generic_visit(node)
        function = node.func
        if not isinstance(function, ast.Attribute):
            return
        index = {"run_line_magic": 1, "run_cell_magic": 2}.get(function.attr)
        if index is None or len(node.args) <= index:
            return
        source = node.args[index]
        if isinstance(source, ast.Constant) and isinstance(source.value, str):
            try:
                self._visit_deferred(ast.parse(source.value, mode="exec"))
            except SyntaxError:
                pass


class ConsoleSession:
    def __init__(
        self, cell_value_reader=None, sheet_provider=None, document_provider=None,
        plot_presenter=None, cell_watcher=None, live_reporter=None,
    ):
        self.namespace = {"__name__": "__main__"}
        self.cell_value_reader = cell_value_reader
        if plot_presenter is not None:
            self.namespace["show_plot"] = plot_presenter
        self.cells = SheetCells(sheet_provider) if sheet_provider is not None else None
        if self.cells is not None:
            self.namespace.update({
                "__calc_cells__": self.cells,
                "read_range": self.cells.read_range,
                "write_range": self.cells.write_range,
                "set_formula": self.cells.set_formula,
            })
        if document_provider is not None:
            workbook = WorkbookSheets(document_provider)
            self.namespace.update({
                "sheet": workbook.sheet,
                "sheet_names": workbook.names,
                "create_sheet": workbook.create_sheet,
            })
        self.shell = None
        self.live = None
        if (document_provider is not None and sheet_provider is not None
                and cell_watcher is not None and live_reporter is not None):
            from live_cells import LiveCells
            self.live = LiveCells(
                document_provider, sheet_provider, self.namespace,
                cell_watcher, live_reporter,
            )
            self.namespace["live_cells"] = self.live.set_enabled
            self.namespace["__calc_live_assign__"] = self.live.assign
        self._capture_output = None
        self._ipython_error = None
        self.startup_errors = []
        python_version = ".".join(str(part) for part in sys.version_info[:3])
        self.kernel_info = "IPython kullanılamıyor | Python {}".format(python_version)
        try:
            ipython = importlib.import_module("IPython")
            shell_module = importlib.import_module(
                "IPython.core.interactiveshell"
            )
            capture_module = importlib.import_module("IPython.utils.capture")
            config_module = importlib.import_module("traitlets.config")
        except ImportError as error:
            self._ipython_error = error
            self.startup_errors.append("IPython yüklenemedi: {}".format(error))
        else:
            config = config_module.Config()
            config.HistoryManager.hist_file = ":memory:"

            class EmbeddedInteractiveShell(shell_module.InteractiveShell):
                def init_sys_modules(self):
                    # Preserve LibreOffice's __main__ module and its PyUNO bridge.
                    pass

            user_module = types.ModuleType("__main__")
            user_module.__dict__.update(self.namespace)
            self.namespace = user_module.__dict__
            if self.live is not None:
                self.live.namespace = self.namespace
            self.shell = EmbeddedInteractiveShell(
                config=config,
                user_module=user_module,
                user_ns=self.namespace,
            )
            self.shell.colors = "nocolor"
            self.shell.Completer.use_jedi = False
            try:
                register_calc_help(self.shell)
            except RuntimeError as error:
                self.startup_errors.append(str(error))
            if self.cells is not None:
                if self.live is not None:
                    from live_cells import LiveAssignmentTransformer
                    self.shell.ast_transformers.append(
                        LiveAssignmentTransformer(lambda: self.live.enabled)
                    )
                self.shell.ast_transformers.append(CellTransformer())
            self._capture_output = capture_module.capture_output
            self.kernel_info = "IPython {} | Python {}".format(
                ipython.__version__, python_version
            )

        for module_name in ("math", "numpy", "scipy"):
            try:
                self.namespace[module_name] = importlib.import_module(module_name)
            except ImportError as error:
                self.startup_errors.append(
                    "{} yüklenemedi: {}".format(module_name, error)
                )

    def execute(self, source):
        if not source.strip():
            return ""

        if self.shell is None:
            return (
                "IPython is not available in LibreOffice's Python environment. "
                "Install IPython for that interpreter and restart LibreOffice.\n"
                "Import error: {}\n".format(self._ipython_error)
            )

        output = io.StringIO()
        try:
            reader = self.cell_value_reader
            if self.cells is not None:
                reader = self.cells.__getitem__
            if reader is not None:
                try:
                    transformed = self.shell.input_transformer_manager.transform_cell(
                        source
                    )
                    tree = ast.parse(transformed, mode="exec")
                except SyntaxError:
                    tree = None
                if tree is not None:
                    references = (
                        DeferredCellReferenceVisitor() if self.cells is not None
                        else CellReferenceVisitor()
                    )
                    references.visit(tree)
                    for name, address in references.references.items():
                        self.namespace[name] = reader(address)

            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                with self._capture_output() as captured:
                    self.shell.run_cell(source, store_history=True)
                output.write(captured.stdout)
                output.write(captured.stderr)
                for display in captured.outputs:
                    text = display.data.get("text/plain")
                    if text:
                        output.write("{}\n".format(text))
        except (Exception, SystemExit, KeyboardInterrupt):
            traceback.print_exc(file=output)
        return output.getvalue()

    def complete(self, line, cursor):
        if self.shell is None:
            raise RuntimeError("IPython kullanılamadığı için tamamlama yapılamıyor.")
        return self.shell.complete("", line, cursor)
