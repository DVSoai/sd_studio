"""Measurements used by the transfer window and each series in the shared queue."""
import math
import re
import time


def positive(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n > 0 else 0.0
    except (TypeError, ValueError, OverflowError):
        return 0.0


class TransferSpeeds:
    def __init__(self):
        self.samples = {}
        self.points = {}
        self.started = {}
        self.recent = (0., 0.)

    def clear(self):
        self.samples.clear()
        self.points.clear()
        self.started.clear()
        self.recent = (0., 0.)

    def update(self, key, status, changes):
        now = time.monotonic()
        if status != "downloading":
            for records in (self.samples, self.points, self.started):
                records.pop(key,None)
            return
        start = self.started.setdefault(key, now)
        rate = positive(changes.get("speed"))
        if changes.get("downloaded_bytes") is not None:
            count = positive(changes["downloaded_bytes"])
            prior = self.points.get(key)
            if not count:
                self.started[key] = now
                if not rate:
                    self.samples.pop(key,None)
            elif not rate:
                size, t = prior or (0., start)
                if now-t >= .05 and count > size:
                    rate = (count-size)/(now-t)
            if not count or not prior or count != prior[0] or now-prior[1] >= .25:
                self.points[key] = (count,now)
        if rate:
            self.samples[key] = (rate, now)
            self.recent = (sum(r for r,t in self.samples.values() if now-t < 6), now)

    def rate(self,key):
        rate, stamp = self.samples.get(key,(0.,0.))
        return rate if time.monotonic()-stamp < 6 else 0.

    def recent_rate(self, max_age=8.):
        rate, stamp = self.recent
        return rate if time.monotonic()-stamp < max_age else 0.


DRAMA_PROGRESS = ("download:SD_PROGRESS drama %(progress.downloaded_bytes)s %(progress.total_bytes)s "
                  "%(progress.total_bytes_estimate)s %(progress.speed)s %(progress.eta)s")


def progress_event(url, text):
    event = dict(url=url,progress=text)
    parts = text.split()
    if len(parts)==6 and parts[0]=="drama":
        received, total, estimate, speed, eta = map(positive,parts[1:])
        total = total or estimate
        percent = min(98,100*received/total) if total else 0
        event.update(progress=f"{percent:.2f}%", downloaded_bytes=int(received),
                     total_bytes=int(total), speed=speed, eta=int(eta) if parts[-1].isdigit() else None)
    return event


def measure(event, tracker):
    value, key = event["progress"],event["url"]
    fields = value.split()
    terminal = value in ("Hoàn tất","Lỗi","Đã dừng")
    pct = 100 if value=="Hoàn tất" else min(99,int(positive(fields[0].rstrip("%")))) if fields else 0
    changes = dict(event)
    if len(fields)==3 and fields[1].isdigit() and fields[2].isdigit():
        changes.update(downloaded_bytes=int(fields[1]),speed=int(fields[2]))
    elif "speed" not in changes:
        speed = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([KMGT]?)i?B/s"," ".join(fields[1:]),re.I)
        if speed:
            changes["speed"] = positive(speed[1])*1024**" KMGT".index(speed[2].upper() or " ")
    status = value if terminal else "Đang hoàn tất" if pct==99 else "Đang tải"
    tracker.update(key,"downloading" if status=="Đang tải" else "inactive",changes)
    return status,pct,tracker.rate(key),changes.get("downloaded_bytes")
