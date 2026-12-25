import io
import os
import sys

import uno
import unohelper
from com.sun.star.awt import (
    XActionListener,
    XFocusListener,
    XKeyHandler,
    XKeyListener,
    XTopWindowListener,
    XWindowListener,
)
from com.sun.star.container import NoSuchElementException
from com.sun.star.lang import IllegalArgumentException
from com.sun.star.ui import XSidebarPanel, XToolPanel, XUIElement, XUIElementFactory
from com.sun.star.util import XModifyListener

extension_dir = os.path.dirname(__file__)
if extension_dir not in sys.path:
    sys.path.insert(0, extension_dir)
from console_runtime import ConsoleSession
from console_history import GlobalHistory, HistoryNavigator, WorkbookHistory


FACTORY_SERVICE = "org.yigithsyn.calc.ipythonconsole.SidebarFactory"
FACTORY_IMPLEMENTATION = "org.yigithsyn.calc.ipythonconsole.SidebarFactory"
RESOURCE_PREFIX = "private:resource/toolpanel/IPythonConsoleFactory/"
PANEL_RESOURCE = RESOURCE_PREFIX + "IPythonConsolePanel"
RETURN_KEY = uno.getConstantByName("com.sun.star.awt.Key.RETURN")
UP_KEY = uno.getConstantByName("com.sun.star.awt.Key.UP")
DOWN_KEY = uno.getConstantByName("com.sun.star.awt.Key.DOWN")
TAB_KEY = uno.getConstantByName("com.sun.star.awt.Key.TAB")


class SidebarPanel(unohelper.Base, XUIElement, XToolPanel, XSidebarPanel):
    def __init__(self, context, frame, parent_window, resource_url):
        self._frame = frame
        self._resource_url = resource_url
        self._context = context
        self._parent_window = parent_window
        self._plot_windows = []
        self._session = ConsoleSession(
            sheet_provider=self._active_sheet, document_provider=self._document,
            plot_presenter=self._show_plot,
            cell_watcher=self._watch_cell, live_reporter=self._show_message,
        )
        self._global_history = GlobalHistory()
        self._history = HistoryNavigator()
        self._window, self._resize_listener = self._create_window(
            context, parent_window
        )

    @property
    def Frame(self):
        return self._frame

    @property
    def ResourceURL(self):
        return self._resource_url

    @property
    def Type(self):
        return 7

    @property
    def Window(self):
        return self._window

    def getRealInterface(self):
        return self

    def createAccessible(self, parent_accessible):
        return self._window

    def getHeightForWidth(self, width):
        size = uno.createUnoStruct("com.sun.star.ui.LayoutSize")
        size.Minimum = 150
        size.Preferred = 240
        size.Maximum = -1
        return size

    def getMinimalWidth(self):
        return 260

    def _create_window(self, context, parent_window):
        service_manager = context.ServiceManager
        container = service_manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControlContainer", context
        )
        container_model = service_manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControlContainerModel", context
        )
        container.setModel(container_model)
        container.createPeer(parent_window.getToolkit(), parent_window)

        header = self._create_control(
            context,
            container,
            "com.sun.star.awt.UnoControlFixedText",
            "com.sun.star.awt.UnoControlFixedTextModel",
            "kernel_info",
            {"Label": self._session.kernel_info},
        )
        startup_message = (
            "IPython konsolu (LibreOffice Python)\n"
            "Komutu Enter veya Çalıştır ile gönderin.\n"
            "Kısa yardım için %calc_yardim yazın.\n"
        )
        if self._session.startup_errors:
            startup_message += "\n".join(self._session.startup_errors) + "\n"
        output = self._create_control(
            context,
            container,
            "com.sun.star.awt.UnoControlEdit",
            "com.sun.star.awt.UnoControlEditModel",
            "output",
            {
                "Text": startup_message,
                "MultiLine": True,
                "ReadOnly": True,
                "VScroll": True,
                "HScroll": False,
                "HardLineBreaks": False,
                "FontName": "Liberation Mono",
                "Border": 1,
            },
        )
        command = self._create_control(
            context,
            container,
            "com.sun.star.awt.UnoControlEdit",
            "com.sun.star.awt.UnoControlEditModel",
            "command",
            {"MultiLine": False, "Border": 1, "Tabstop": True},
        )
        run_button = self._create_control(
            context,
            container,
            "com.sun.star.awt.UnoControlButton",
            "com.sun.star.awt.UnoControlButtonModel",
            "run",
            {"Label": "Çalıştır", "Tabstop": True},
        )
        clear_button = self._create_control(
            context,
            container,
            "com.sun.star.awt.UnoControlButton",
            "com.sun.star.awt.UnoControlButtonModel",
            "clear",
            {"Label": "Temizle", "Tabstop": True},
        )

        self._command = command
        self._output = output
        self._transcript = output.getText()
        self._listeners = [
            ConsoleActionListener(self._run_command),
            ConsoleActionListener(self._clear_output),
            ConsoleKeyListener(self._run_command),
            ConsoleInputHandler(
                parent_window.getToolkit(), self._previous_command,
                self._next_command, self._complete_command
            ),
        ]
        run_button.addActionListener(self._listeners[0])
        clear_button.addActionListener(self._listeners[1])
        command.addKeyListener(self._listeners[2])
        command.addFocusListener(self._listeners[3])

        resize_listener = PanelResizeListener(self, parent_window, container, header)
        parent_window.addWindowListener(resize_listener)
        resize_listener.resize()
        return container, resize_listener

    @staticmethod
    def _create_control(
        context, container, control_service, model_service, name, properties
    ):
        service_manager = context.ServiceManager
        control = service_manager.createInstanceWithContext(control_service, context)
        model = service_manager.createInstanceWithContext(model_service, context)
        for property_name, value in properties.items():
            setattr(model, property_name, value)
        control.setModel(model)
        control.createPeer(container.getPeer().getToolkit(), container.getPeer())
        container.addControl(name, control)
        return control

    def _run_command(self, _event):
        source = self._command.getText()
        if not source.strip():
            return

        self._transcript += ">>> {}\n".format(source)
        for label, write in (
            ("Genel", lambda: self._global_history.append(source)),
            ("Çalışma kitabı", lambda: self._workbook_history().append(source)),
        ):
            try:
                write()
            except Exception as error:
                self._transcript += "{} geçmişi kaydedilemedi: {}\n".format(label, error)
        self._transcript += self._session.execute(source)
        self._update_output()
        self._command.setText("")
        self._history.reset()

    def _workbook_history(self):
        return WorkbookHistory(self._document())

    def _document(self):
        return self._frame.getController().getModel()

    def _previous_command(self):
        try:
            value = self._history.previous(
                self._command.getText(), self._workbook_history().read
            )
        except Exception as error:
            self._show_message("Çalışma kitabı geçmişi okunamadı: {}".format(error))
            return
        self._set_command(value)

    def _next_command(self):
        self._set_command(self._history.next(self._command.getText()))

    def _set_command(self, text):
        self._command.setText(text)
        position = len(text.encode("utf-16-le")) // 2
        selection = uno.createUnoStruct("com.sun.star.awt.Selection")
        selection.Min = selection.Max = position
        self._command.setSelection(selection)

    def _complete_command(self):
        line = self._command.getText()
        selection = self._command.getSelection()
        if selection.Min != selection.Max:
            return
        encoded = line.encode("utf-16-le")
        try:
            cursor = len(encoded[:selection.Min * 2].decode("utf-16-le"))
            fragment, matches = self._session.complete(line, cursor)
        except Exception as error:
            self._show_message("Tamamlama yapılamadı: {}".format(error))
            return
        if not matches:
            return
        prefix = os.path.commonprefix(matches)
        if fragment and line[:cursor].endswith(fragment) and len(prefix) > len(fragment):
            completed = line[:cursor - len(fragment)] + prefix
            updated = completed + line[cursor:]
            self._command.setText(updated)
            position = len(completed.encode("utf-16-le")) // 2
            caret = uno.createUnoStruct("com.sun.star.awt.Selection")
            caret.Min = caret.Max = position
            self._command.setSelection(caret)
        if len(matches) > 1:
            self._show_message("Olası tamamlamalar: {}".format("  ".join(matches)))

    def _show_message(self, message):
        self._transcript += message + "\n"
        self._update_output()

    def _update_output(self):
        self._output.setText(self._transcript)
        position = len(self._output.getText().encode("utf-16-le")) // 2
        selection = uno.createUnoStruct("com.sun.star.awt.Selection")
        selection.Min = selection.Max = position
        self._output.setSelection(selection)

    def _active_sheet(self):
        return self._frame.getController().getActiveSheet()

    @staticmethod
    def _watch_cell(sheet, address, callback):
        cell = sheet.getCellRangeByName(address)
        listener = CellModifyListener(callback)
        cell.addModifyListener(listener)

        def unsubscribe():
            cell.removeModifyListener(listener)

        return unsubscribe

    def _show_plot(self, figure):
        try:
            from matplotlib.figure import Figure
        except ImportError as error:
            raise RuntimeError(
                "Matplotlib yüklenemedi; LibreOffice Python ortamına kurun."
            ) from error
        if not isinstance(figure, Figure):
            raise TypeError("show_plot bir Matplotlib Figure nesnesi bekler.")
        data = io.BytesIO()
        figure.savefig(data, format="png", backend="agg")
        window = PlotWindow(self._context, self._parent_window, data.getvalue(), self._plot_windows)
        self._plot_windows.append(window)
        try:
            window.show()
        except Exception:
            window.dialog.dispose()
            raise

    def _clear_output(self, _event):
        self._transcript = (
            "Çıktı temizlendi; Python değişkenleri oturum boyunca korunur.\n"
        )
        self._output.setText(self._transcript)


class ConsoleActionListener(unohelper.Base, XActionListener):
    def __init__(self, callback):
        self._callback = callback

    def actionPerformed(self, event):
        self._callback(event)

    def disposing(self, event):
        pass


class CellModifyListener(unohelper.Base, XModifyListener):
    def __init__(self, callback):
        self._callback = callback

    def modified(self, event):
        self._callback()

    def disposing(self, event):
        pass


class PlotWindow(unohelper.Base, XWindowListener, XTopWindowListener):
    def __init__(self, context, parent, png, windows):
        self._windows = windows
        manager = context.ServiceManager
        stream = manager.createInstanceWithArgumentsAndContext(
            "com.sun.star.io.SequenceInputStream", (uno.ByteSequence(png),), context
        )
        prop = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        prop.Name, prop.Value = "InputStream", stream
        provider = manager.createInstanceWithContext(
            "com.sun.star.graphic.GraphicProvider", context
        )
        graphic = provider.queryGraphic((prop,))
        if graphic is None:
            raise RuntimeError("Grafik görüntüsü yüklenemedi.")
        model = manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControlDialogModel", context
        )
        model.Title = "Matplotlib"
        model.Sizeable = True
        model.Moveable = True
        model.Closeable = True
        self.dialog = manager.createInstanceWithContext(
            "com.sun.star.awt.UnoControlDialog", context
        )
        self.dialog.setModel(model)
        self.dialog.createPeer(parent.getToolkit(), parent)
        self.dialog.setPosSize(100, 100, 720, 540, 15)
        self.image = SidebarPanel._create_control(
            context, self.dialog, "com.sun.star.awt.UnoControlImageControl",
            "com.sun.star.awt.UnoControlImageControlModel", "plot",
            {"Graphic": graphic, "ScaleMode": 1, "Border": 0},
        )
        self.dialog.addWindowListener(self)
        self.dialog.addTopWindowListener(self)
        self.resize()

    def resize(self):
        size = self.dialog.getPosSize()
        self.image.setPosSize(0, 0, size.Width, size.Height, 15)

    def show(self):
        self.dialog.setVisible(True)

    def windowResized(self, event):
        self.resize()

    def windowClosing(self, event):
        self.dialog.dispose()

    def disposing(self, event):
        if self in self._windows:
            self._windows.remove(self)

    def windowMoved(self, event):
        pass

    def windowShown(self, event):
        pass

    def windowHidden(self, event):
        pass

    def windowOpened(self, event):
        pass

    def windowClosed(self, event):
        pass

    def windowMinimized(self, event):
        pass

    def windowNormalized(self, event):
        pass

    def windowActivated(self, event):
        pass

    def windowDeactivated(self, event):
        pass


class ConsoleKeyListener(unohelper.Base, XKeyListener):
    def __init__(self, callback):
        self._callback = callback

    def keyPressed(self, event):
        if event.KeyCode == RETURN_KEY and event.Modifiers == 0:
            self._callback(event)

    def keyReleased(self, event):
        pass

    def disposing(self, event):
        pass


class ConsoleInputHandler(unohelper.Base, XFocusListener, XKeyHandler):
    def __init__(self, toolkit, previous, next_command, complete):
        self._toolkit = toolkit
        self._callbacks = {UP_KEY: previous, DOWN_KEY: next_command, TAB_KEY: complete}
        self._active = False

    def focusGained(self, event):
        if not self._active:
            self._toolkit.addKeyHandler(self)
            self._active = True

    def focusLost(self, event):
        self._remove_handler()

    def _remove_handler(self):
        if self._active:
            self._toolkit.removeKeyHandler(self)
            self._active = False

    def keyPressed(self, event):
        callback = self._callbacks.get(event.KeyCode) if event.Modifiers == 0 else None
        if callback is None:
            return False
        callback()
        return True

    def keyReleased(self, event):
        return False

    def disposing(self, event):
        self._remove_handler()


class PanelResizeListener(unohelper.Base, XWindowListener):
    def __init__(self, panel, parent_window, container, header):
        self._panel = panel
        self._parent_window = parent_window
        self._container = container
        self._header = header

    def resize(self):
        bounds = self._parent_window.getPosSize()
        width = bounds.Width
        height = bounds.Height
        self._container.setPosSize(0, 0, width, height, 15)

        output = self._panel._output
        command = self._panel._command
        run_button = self._container.getControl("run")
        clear_button = self._container.getControl("clear")
        run_x = max(8, width - 108)
        clear_x = max(run_x + 52, width - 56)
        input_y = max(8, height - 42)

        self._header.setPosSize(8, 8, max(40, width - 16), 20, 15)
        output.setPosSize(8, 30, max(40, width - 16), max(40, input_y - 38), 15)
        command.setPosSize(8, input_y, max(32, run_x - 16), 30, 15)
        run_button.setPosSize(run_x, input_y, 48, 30, 15)
        clear_button.setPosSize(clear_x, input_y, 48, 30, 15)

    def windowResized(self, event):
        self.resize()

    def windowMoved(self, event):
        pass

    def windowShown(self, event):
        self.resize()

    def windowHidden(self, event):
        pass

    def disposing(self, event):
        if self._panel._session.live is not None:
            self._panel._session.live.close()


class SidebarFactory(unohelper.Base, XUIElementFactory):
    def __init__(self, context):
        self._context = context

    def createUIElement(self, resource_url, arguments):
        if resource_url != PANEL_RESOURCE:
            raise NoSuchElementException(resource_url, self)

        properties = {argument.Name: argument.Value for argument in arguments}
        parent_window = properties.get("ParentWindow")
        if parent_window is None:
            raise IllegalArgumentException("ParentWindow is required.", self, 1)

        return SidebarPanel(
            self._context,
            properties.get("Frame"),
            parent_window,
            resource_url,
        )


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    SidebarFactory, FACTORY_IMPLEMENTATION, (FACTORY_SERVICE,)
)
