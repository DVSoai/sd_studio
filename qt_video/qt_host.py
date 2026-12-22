"""Embed the video page in SD Studio's main workspace."""
from threading import Thread
import sys

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QWindow
from PySide6.QtWidgets import QApplication


class QtVideoHost(QObject):
    command = Signal(str)

    def __init__(self, page, handle):
        super().__init__()
        self.page = page
        self.parent_window = QWindow.fromWinId(handle)
        if self.parent_window is None:
            raise RuntimeError("Không thể gắn Tải video Qt vào cửa sổ SD Studio.")
        if sys.platform == "win32":
            from ctypes import windll, c_void_p, c_uint
            ancestor = windll.user32.GetAncestor
            ancestor.argtypes = [c_void_p, c_uint]
            ancestor.restype = c_void_p
            root = ancestor(handle, 2)  # GA_ROOT, the desktop workspace
            if root:
                self.page.host_window = QWindow.fromWinId(root)
        self.page.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.page.winId()
        self.page.windowHandle().setParent(self.parent_window)
        self.page.windowHandle().setPosition(0, 0)
        self.page.resize(1, 1)
        self.command.connect(self.apply, Qt.ConnectionType.QueuedConnection)
        Thread(target=self.receive, daemon=True).start()
        print("ready", flush=True)

    def receive(self):
        for line in sys.stdin:
            self.command.emit(line.strip())
        self.command.emit("shutdown")

    @Slot(str)
    def apply(self, command):
        words = command.split()
        if len(words) == 4 and words[0] == "view":
            self.page.resize(max(1, int(words[1])), max(1, int(words[2])))
            if words[3] == "1":
                self.page.show()
            else:
                self.page.hide()
        elif command.startswith("state ") and hasattr(self.page, "receive_state"):
            import json, base64
            self.page.receive_state(json.loads(base64.b64decode(command[6:])))
        elif command == "shutdown":
            self.page.close()
            QApplication.quit()
