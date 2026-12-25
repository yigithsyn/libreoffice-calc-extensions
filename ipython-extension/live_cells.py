import ast
import copy

from console_runtime import CellTransformer, SheetCells, cell_address


class Dependencies(ast.NodeVisitor):
    def __init__(self, sheet_name, namespace):
        self.sheet_name = sheet_name
        self.namespace = namespace
        self.cells = set()
        self.uses_sheet = False

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            address = cell_address(node.id)
            if address is not None:
                self.cells.add((self.sheet_name, address))

    def visit_Subscript(self, node):
        value = node.value
        if (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                and value.func.id == "sheet"):
            if (len(value.args) != 1 or value.keywords
                    or not isinstance(value.args[0], ast.Constant)
                    or not isinstance(value.args[0].value, str)
                    or not isinstance(node.slice, ast.Constant)
                    or not isinstance(node.slice.value, str)):
                raise ValueError("Canlı hesapta sayfa adı ve hücre adresi sabit metin olmalıdır.")
            address = cell_address(node.slice.value)
            if address is None:
                raise ValueError("Canlı hesapta tek bir geçerli hücre belirtin.")
            self.uses_sheet = True
            self.cells.add((value.args[0].value, address))
            return
        if (isinstance(value, ast.Name)
                and isinstance(self.namespace.get(value.id), SheetCells)):
            raise ValueError("Canlı hesapta sheet('Sayfa')['A1'] biçimini kullanın.")
        self.generic_visit(node)

    def visit_Call(self, node):
        if ((isinstance(node.func, ast.Name) and node.func.id == "read_range")
                or (isinstance(node.func, ast.Attribute)
                    and node.func.attr == "read_range")):
            raise ValueError("Canlı hesapta aralık okumaları desteklenmiyor.")
        self.generic_visit(node)

    def visit_Lambda(self, node):
        raise ValueError("Canlı hesapta lambda ve comprehension desteklenmiyor.")

    visit_ListComp = visit_Lambda
    visit_SetComp = visit_Lambda
    visit_DictComp = visit_Lambda
    visit_GeneratorExp = visit_Lambda


class LiveAssignmentTransformer(ast.NodeTransformer):
    def __init__(self, enabled):
        self.enabled = enabled

    def visit_Module(self, node):
        if not self.enabled():
            return node
        for index, statement in enumerate(node.body):
            if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                    and isinstance(statement.targets[0], ast.Name)):
                address = cell_address(statement.targets[0].id)
                if address is not None:
                    replacement = ast.Expr(value=ast.Call(
                        func=ast.Name(id="__calc_live_assign__", ctx=ast.Load()),
                        args=[ast.Constant(value=address),
                              ast.Constant(value=ast.unparse(statement.value))],
                        keywords=[],
                    ))
                    node.body[index] = ast.copy_location(replacement, statement)
        return node


class LiveCells:
    def __init__(self, document_provider, active_sheet, namespace, watch, report):
        self.document_provider = document_provider
        self.active_sheet = active_sheet
        self.namespace = namespace
        self.sheet_function = namespace["sheet"]
        self.watch = watch
        self.report = report
        self.enabled = False
        self.bindings = {}
        self.listeners = {}
        self.snapshots = {}
        self.busy = False

    def set_enabled(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("Kullanım: live_cells(True) veya live_cells(False)")
        if not enabled:
            self.close()
        self.enabled = enabled
        print("Canlı hücre hesapları {}.".format("açık" if enabled else "kapalı"))

    def close(self):
        self.enabled = False
        errors = []
        for key, unsubscribe in list(self.listeners.items()):
            try:
                unsubscribe()
            except Exception as error:
                errors.append("{}!{}: {}".format(*key, error))
        self.listeners.clear()
        self.snapshots.clear()
        self.bindings.clear()
        if errors:
            raise RuntimeError("Canlı hücre dinleyicileri kaldırılamadı: " + "; ".join(errors))

    def _sheet(self, name):
        sheets = self.document_provider().getSheets()
        if not sheets.hasByName(name):
            raise ValueError("Sayfa bulunamadı: {}".format(name))
        return sheets.getByName(name)

    def _cells(self, name):
        return SheetCells(lambda: self._sheet(name))

    def _snapshot(self, key):
        cell = self._sheet(key[0]).getCellRangeByName(key[1])
        return (cell.getType().value, cell.getError(),
                cell.getDataArray()[0][0], cell.getFormula())

    def _check_sources(self, dependencies):
        for key in dependencies:
            if self._snapshot(key)[0] == "FORMULA":
                raise ValueError(
                    "Canlı hesapta formül içeren kaynak hücre desteklenmiyor: {}!{}".format(*key)
                )

    def _evaluate(self, target, code):
        local = {"__calc_cells__": self._cells(target[0]),
                 "sheet": self.sheet_function}
        return eval(code, self.namespace, local)

    def _cycle(self, target, dependencies):
        pending = list(dependencies)
        seen = set()
        while pending:
            key = pending.pop()
            if key == target:
                return True
            if key not in seen:
                seen.add(key)
                if key in self.bindings:
                    pending.extend(self.bindings[key][1])
        return False

    def _sync_listeners(self):
        wanted = set(self.bindings)
        for _, dependencies in self.bindings.values():
            wanted.update(dependencies)
        for key in wanted - self.listeners.keys():
            value = self._snapshot(key)
            unsubscribe = self.watch(self._sheet(key[0]), key[1],
                                     lambda key=key: self.changed(key))
            self.listeners[key] = unsubscribe
            self.snapshots[key] = value
        for key in self.listeners.keys() - wanted:
            self.listeners.pop(key)()
            self.snapshots.pop(key, None)

    def assign(self, address, source):
        target = (self.active_sheet().getName(), address)
        tree = ast.parse(source, mode="eval")
        visitor = Dependencies(target[0], self.namespace)
        visitor.visit(tree)
        if visitor.uses_sheet and self.namespace.get("sheet") is not self.sheet_function:
            raise ValueError("Canlı hesap için yerleşik sheet fonksiyonu gereklidir.")
        dependencies = {
            (self._sheet(name).getName(), cell) for name, cell in visitor.cells
        }
        if self._cycle(target, dependencies):
            raise ValueError("Döngüsel canlı hücre bağımlılığı: {}".format(address))
        self._check_sources(dependencies)
        transformed = CellTransformer().visit(copy.deepcopy(tree))
        ast.fix_missing_locations(transformed)
        code = compile(transformed, "<canlı hücre>", "eval")
        result = self._evaluate(target, code)
        previous = self.bindings.get(target)
        if dependencies:
            self.bindings[target] = (code, dependencies)
        else:
            self.bindings.pop(target, None)
        try:
            self._sync_listeners()
            self.busy = True
            self._cells(target[0])[target[1]] = result
            if target in self.snapshots:
                self.snapshots[target] = self._snapshot(target)
        except Exception:
            if previous is None:
                self.bindings.pop(target, None)
            else:
                self.bindings[target] = previous
            self._sync_listeners()
            raise
        finally:
            self.busy = False
        self._recalculate({target})

    def changed(self, key):
        if self.busy or key not in self.snapshots:
            return
        try:
            current = self._snapshot(key)
            if current == self.snapshots[key]:
                return
            self.snapshots[key] = current
            if key in self.bindings:
                del self.bindings[key]
                self._sync_listeners()
            self._recalculate({key})
        except Exception as error:
            self.report("Canlı hücre güncellenemedi ({}!{}): {}".format(*key, error))

    def _recalculate(self, changed):
        affected = set()
        while True:
            added = {
                target for target, (_, deps) in self.bindings.items()
                if target not in affected and deps.intersection(changed | affected)
            }
            if not added:
                break
            affected.update(added)
        pending = set(affected)
        failed = set()
        self.busy = True
        try:
            while pending:
                ready = [key for key in pending
                         if not self.bindings[key][1].intersection(pending)]
                if not ready:
                    raise RuntimeError("Döngüsel canlı hücre bağımlılığı algılandı.")
                for target in ready:
                    code, dependencies = self.bindings[target]
                    pending.remove(target)
                    if dependencies.intersection(failed):
                        failed.add(target)
                        continue
                    try:
                        self._check_sources(dependencies)
                        result = self._evaluate(target, code)
                        self._cells(target[0])[target[1]] = result
                        self.snapshots[target] = self._snapshot(target)
                    except Exception as error:
                        failed.add(target)
                        self.report(
                            "Canlı hücre güncellenemedi ({}!{}); eski değer korunuyor: {}".format(
                                *target, error
                            )
                        )
        finally:
            self.busy = False
