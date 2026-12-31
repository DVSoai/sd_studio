"""Windows sidebar counters. Track interface identity across sleep and reconnects."""
import ctypes as c
import sys
import time

U32, U64 = c.c_uint32, c.c_uint64


class Memory(c.Structure):
    _fields_ = [("size", U32), ("load", U32), ("values", U64 * 7)]


class Row(c.Structure):
    # MIB_IF_ROW2 has an 8-byte aligned tail of 20 link statistics.
    _fields_ = [
        ("luid", U64), ("index", U32), ("guid", c.c_byte*16),
        ("alias", c.c_wchar*257), ("description", c.c_wchar*257),
        ("length", U32), ("addresses", c.c_byte*64),
        ("mtu", U32), ("type", U32), ("media", U32*5), ("flags", c.c_ubyte),
        ("status", U32), ("admin", U32), ("state", U32),
        ("network", c.c_byte*16), ("connection", U32), ("stats", U64*20),
    ]


class Table(c.Structure):
    _fields_ = [("count", U32), ("rows", Row*1)]


def counters():
    api = c.windll.iphlpapi
    ptr = c.POINTER(Table)()
    if api.GetIfTable2(c.byref(ptr)) or not ptr:
        raise OSError("GetIfTable2")
    physical, active = {}, {}
    try:
        table = ptr.contents
        if table.count > 65536:
            raise OSError("Invalid network table")
        rows = c.cast(table.rows, c.POINTER(Row))
        for i in range(table.count):
            row = rows[i]
            if row.status != 1 or row.type == 24 or row.flags & 2:
                continue
            key = (row.index, row.luid)
            active[key] = row.stats[2], row.stats[11]
            if row.flags & 1:
                physical[key] = active[key]
        return physical or active
    finally:
        api.FreeMibTable(ptr)


def network_text(down, up):
    scale, unit = 1024, "KB/s"
    for name in ("MB/s", "GB/s"):
        if max(down, up) < scale * 1024:
            break
        scale, unit = scale * 1024, name

    def fmt(value):
        return f"{value/scale:.1f}" if value < scale*10 else f"{value/scale:.0f}"
    return f"↓{fmt(down)} ↑{fmt(up)} {unit}"


class Metrics:
    def __init__(self):
        self.times = self.network = None

    def rate(self, current, now):
        previous, self.network = self.network, (current, now)
        if not previous or now <= previous[1]:
            return "—"
        old, stamp = previous
        rates = [sum(max(0, current[k][i]-old[k][i]) for k in old.keys() & current.keys())
                 / (now-stamp) for i in range(2)]
        return network_text(*rates)

    def sample(self):
        if sys.platform != "win32":
            return {}
        kernel = c.windll.kernel32
        data = {}
        mem = Memory(c.sizeof(Memory))
        if kernel.GlobalMemoryStatusEx(c.byref(mem)):
            data["ram"] = mem.load
        idle, system, user = U64(), U64(), U64()
        if kernel.GetSystemTimes(c.byref(idle), c.byref(system), c.byref(user)):
            total = system.value + user.value
            if self.times and total > self.times[0]:
                busy = 1 - (idle.value-self.times[1])/(total-self.times[0])
                data["cpu"] = max(0, min(100, round(busy*100)))
            self.times = total, idle.value
        try:
            data["net"] = self.rate(counters(), time.monotonic())
        except (OSError, AttributeError):
            self.network = None
            data["net"] = "—"
        return data
