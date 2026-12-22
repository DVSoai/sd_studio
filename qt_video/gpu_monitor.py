"""Windows GPU utilization for the Qt sidebar."""
import ctypes as c
import re
from threading import Event
from PySide6.QtCore import QThread, Signal


class CounterValue(c.Structure):
    _fields_ = [('status', c.c_uint32), ('percent', c.c_double)]


class CounterItem(c.Structure):
    _fields_ = [('name', c.c_wchar_p), ('value', CounterValue)]


def busiest_engine(samples):
    # Windows reports a separate contribution for each process on an engine.
    # Include adapter LUID in the key so integrated/discrete GPUs stay separate.
    engines = {}
    for name, percent in samples:
        key = re.sub(r'^pid_\d+_', '', name)
        engines[key] = engines.get(key, 0.0) + percent
    return min(100, max(0, round(max(engines.values())))) if engines else None


class GpuMonitor(QThread):
    usage = Signal(object)
    def __init__(self, parent=None):
        super().__init__(parent)
        self.done = Event()

    def run(self):
        try:
            pdh = c.WinDLL("pdh")
        except OSError:
            return
        query = c.c_void_p()
        counter = c.c_void_p()
        if pdh.PdhOpenQueryW(None, 0, c.byref(query)):
            return
        try:
            if pdh.PdhAddEnglishCounterW(query, r"\GPU Engine(*)\Utilization Percentage",
                                         0, c.byref(counter)):
                return
            pdh.PdhCollectQueryData(query)
            while not self.done.wait(1):
                self.usage.emit(None if pdh.PdhCollectQueryData(query)
                                else self.read(pdh, counter))
        finally:
            pdh.PdhCloseQuery(query)

    @staticmethod
    def read(pdh, counter):
        size, count = c.c_uint32(), c.c_uint32()
        buffer = None
        for _ in range(3):
            result = pdh.PdhGetFormattedCounterArrayW(counter, 0x200, c.byref(size),
                                                       c.byref(count), buffer)
            if not result and buffer is not None:
                items = c.cast(buffer, c.POINTER(CounterItem))
                return busiest_engine((items[i].name, items[i].value.percent)
                                      for i in range(count.value)
                                      if items[i].value.status in (0, 1) and items[i].name)
            if result & 0xffffffff != 0x800007d2 or not size.value:  # PDH_MORE_DATA
                return None
            buffer = c.create_string_buffer(size.value)
        return None

    def stop(self):
        self.done.set()
        self.wait()
