"""Clip-local keyframe lanes sharing the editor inspector and undo history."""
from copy import deepcopy
from pathlib import Path
import json

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPainter, QColor, QPolygon
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                              QInputDialog, QMenu, QScrollArea, QFileDialog)
from timeline_project import PROPERTIES, check_property, property_value
from animation_curves import points_for, EASINGS, controls, reverse as reverse_curves


def scaled_keys(clip, keys, duration, repeats=1, reverse=False):
    if type(duration) is not int or duration <= 0 or not isinstance(keys, dict):
        raise ValueError("Mẫu hoạt hóa không hợp lệ.")
    if reverse:
        keys = reverse_curves(keys, duration/1000)
    result = {}
    for key, points in keys.items():
        if key not in clip.properties:
            continue
        if not isinstance(points, list) or len(points)*repeats > 10000:
            raise ValueError("Quá nhiều keyframe.")
        mapped = {}
        for i in range(repeats):
            for point in points_for(points):
                check_property(clip, key, point["value"])
                pos = point["time"]*1000/duration
                if not 0 <= pos <= 1:
                    raise ValueError("Keyframe nằm ngoài clip.")
                ms = round((i + pos)*clip.duration/repeats)
                mapped[ms] = dict(point, time=ms/1000)
        if mapped:
            result[key] = points_for(list(mapped.values()))
    return result


class KeyframePanel(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.title = QLabel()
        bar.addWidget(self.title, 1)
        self.auto = QPushButton("Tự ghi")
        self.auto.setCheckable(True)
        self.auto.setChecked(True)
        bar.addWidget(self.auto)
        editor.button(bar, "Vừa clip", self.fit)
        editor.button(bar, "+ Thuộc tính", self.add_property)
        self.graph = QPushButton("Đường cong")
        self.graph.setCheckable(True)
        bar.addWidget(self.graph)
        self.more = editor.button(bar, "…", self.menu)
        editor.button(bar, "Đóng keyframe", editor.open_keyframes)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.lanes = Lanes(editor, self.graph)
        self.graph.toggled.connect(self.lanes.update)
        self.scroll.setWidget(self.lanes)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        editor.scroll.horizontalScrollBar().valueChanged.connect(self.scroll.horizontalScrollBar().setValue)
        self.scroll.horizontalScrollBar().rangeChanged.connect(
            lambda *_: self.scroll.horizontalScrollBar().setValue(editor.scroll.horizontalScrollBar().value()))
        layout.addWidget(self.scroll)

    def refresh(self):
        c = self.editor.clip()
        if not c:
            self.editor.open_keyframes()
            return
        self.title.setText("KEYFRAME   ·   " + (Path(c.path).name if c.path else c.kind))
        self.lanes.refresh(c)

    def fit(self):
        c = self.editor.clip()
        self.editor.zoom.setValue(max(1, int((self.scroll.viewport().width()-210)*1000/c.duration)))
        self.editor.scroll.horizontalScrollBar().setValue(round(self.editor.timeline.x_at(c.start))-180)

    def add_property(self):
        c = self.editor.editable_clip()
        if not c:
            return
        labels = {PROPERTIES[k][0]: k for k in c.properties}
        label, ok = QInputDialog.getItem(self, "Thêm thuộc tính", "Tìm thuộc tính…", list(labels), 0, True)
        if ok and label in labels:
            self.lanes.insert(labels[label], max(0, min(self.editor.position-c.start, c.duration)))

    def menu(self):
        e = self.editor
        c = e.editable_clip()
        if not c:
            return
        menu = QMenu(self)
        names = ["Lưu mẫu hoạt hóa…", "Mở mẫu hoạt hóa…", "Đảo chiều toàn bộ", "Lặp trong clip…",
                 "Áp dụng cho các đối tượng đã chọn", "Áp dụng cho tất cả đối tượng trong layer"]
        actions = [menu.addAction(n) for n in names]
        choice = menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))
        if not choice:
            return
        index = actions.index(choice)
        keys, duration, repeats = c.keys, c.duration, 1
        try:
            if index == 0:
                path, _ = QFileDialog.getSaveFileName(self, names[index], "", "Mẫu hoạt hóa (*.json)")
                if path:
                    Path(path).write_text(json.dumps(dict(keys=keys, duration=duration)), "utf8")
                return
            if index == 1:
                path, _ = QFileDialog.getOpenFileName(self, names[index], "", "Mẫu hoạt hóa (*.json)")
                if not path:
                    return
                if Path(path).stat().st_size > 2**20:
                    raise ValueError("Mẫu hoạt hóa quá lớn.")
                data = json.loads(Path(path).read_text("utf8"))
                keys, duration = data["keys"], data["duration"]
            if index == 3:
                repeats, ok = QInputDialog.getInt(self, names[index], "Số lần", 2, 2, 100)
                if not ok:
                    return
            targets = [c] if index < 4 else [t for t in e.project.clips if t != c and
                       (t.id in e.selected_ids if index == 4 else t.track == c.track)
                       and not e.project.find_track(t.track).locked]
            updates = [(t, scaled_keys(t, keys, duration, repeats, index == 2)) for t in targets]
            if any(values for t, values in updates):
                e.snapshot()
                for t, values in updates:
                    t.keys.update(values)
                self.lanes.selected.clear()
                e.changed()
        except (ValueError, TypeError, OSError, KeyError, OverflowError, RecursionError) as err:
            e.status.setText(str(err))


class Lanes(QWidget):
    left, top, row = 180, 26, 28

    def __init__(self, editor, graph):
        super().__init__()
        self.editor, self.graph = editor, graph
        self.selected = set()
        self.clip_id = self.drag = None
        self.rows = []
        self.copied = []
        self.curve_drag = None
        self.active = "scale"
        self.handles = []
        self.setFocusPolicy(Qt.StrongFocus)

    def refresh(self, clip):
        if clip.id != self.clip_id:
            self.curve_drag = self.drag = None
            self.selected.clear()
            self.clip_id = clip.id
        self.rows = list(clip.properties)
        self.setMinimumWidth(self.editor.timeline.minimumWidth())
        self.selected.intersection_update((k, round(p["time"]*1000)) for k in self.rows for p in clip.keys.get(k, []))
        self.setMinimumHeight(self.top+self.row*len(self.rows))
        self.update()

    def x(self, ms):
        return round(self.editor.timeline.x_at(self.editor.clip().start + ms))

    def ms(self, x):
        c = self.editor.clip()
        return max(0, min(c.duration, round(self.editor.timeline.time_at(x)-c.start)))

    def bounds(self, c, key):
        if self.curve_drag:
            return self.curve_drag[3]
        pts = c.keys.get(key, [])
        values = [c.base_value(key), *(p["value"] for p in pts)]
        for a,b in zip(pts,pts[1:]):
            if a.get("easing")=="bezier" and (key,round(a["time"]*1000)) in self.selected:
                values.extend(a["value"]+(b["value"]-a["value"])*y for y in controls(a)[1::2])
        lo,hi = min(values),max(values)
        pad = max(.05,(hi-lo)*.18)
        return lo-pad,hi+pad

    def graph_height(self):
        return max(32,min(self.height(), self.parentWidget().height())-self.top-24)

    def graph_y(self, v, bounds):
        lo,hi = bounds
        return self.visibleRegion().boundingRect().top()+self.top+12+round((hi-v)*self.graph_height()/(hi-lo))

    def graph_value(self, y, bounds):
        lo,hi = bounds
        return lo+(self.graph_y(lo,bounds)-y)*(hi-lo)/self.graph_height()

    def draw_curve(self,p,c):
        key = self.active if self.active in self.rows else self.rows[0]
        self.active = key
        bounds = self.bounds(c,key)
        self.handles.clear()
        p.save()
        p.setClipRect(self.left,self.top,self.width()-self.left,self.height()-self.top)
        def xy(t,v):
            return QPoint(self.x(t),self.graph_y(v,bounds))
        points = c.keys.get(key,[])
        left,right = self.visibleRegion().boundingRect().left(), self.visibleRegion().boundingRect().right()
        times = {self.ms(x) for x in range(left,right+4,3)}
        times.update(round(pt["time"]*1000) for pt in points)
        p.setPen(QColor("#beaffe"))
        p.drawPolyline(QPolygon([xy(t,c.value(key,t)) for t in sorted(times)]))
        for i,pt in enumerate(points):
            t,v = round(pt["time"]*1000),pt["value"]
            pos = xy(t,v)
            selected = (key,t) in self.selected
            if selected and i+1<len(points) and pt.get("easing")=="bezier" and not pt.get("range"):
                other = points[i+1]
                end = round(other["time"]*1000)
                ctrl = controls(pt)
                for j in (0,2):
                    target = xy(t+ctrl[j]*(end-t),v+ctrl[j+1]*(other["value"]-v))
                    p.setPen(QColor("#61cdea"))
                    p.drawLine(pos if not j else xy(end,other["value"]),target)
                    p.setBrush(QColor("#61cdea"))
                    p.drawEllipse(target,4,4)
                    self.handles.append((target,i,j))
            p.setPen(QColor("#ebe5ff"))
            p.setBrush(QColor("#ffcc6e" if selected else "#8873f1"))
            p.drawPolygon(QPolygon([pos+QPoint(x,y) for x,y in ((-6,0),(0,-6),(6,0),(0,6))]))
        p.restore()

    def paintEvent(self, event):
        c = self.editor.clip()
        if not c:
            return
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#192330"))
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.x(0), 0, self.x(c.duration)-self.x(0), self.height(), QColor("#202c3c"))
        p.setPen(QColor("#a5bed9"))
        p.drawText(6, 17, "THUỘC TÍNH")
        step = next((v for v in (100,200,500,1000,2000,5000,10000,30000,60000,120000,300000)
                     if v*self.editor.timeline.zoom>=120000), 600000)
        for ms in range(0, c.duration+1, max(step,1000)):
            x = self.x(ms)
            p.setPen(QColor("#314259"))
            p.drawLine(x, 22, x, self.height())
            p.setPen(QColor("#a5bed9"))
            p.drawText(min(x+4,self.width()-55), 16, f"{ms//60000:02}:{ms//1000%60:02}.{ms%1000//100}")
        for n, key in enumerate(self.rows):
            y = self.top+n*self.row+14
            p.setPen(QColor("#33435b"))
            p.drawLine(0, y+13, self.width(), y+13)
            p.setPen(QColor("#d0dbed"))
            name = {"x":"Vị trí X","y":"Vị trí Y","scale":"Tỷ lệ"}.get(key, PROPERTIES[key][0])
            local = min(c.duration,max(0,self.editor.position-c.start))
            p.setPen(QColor("#8fa5c1"))
            p.drawEllipse(QPoint(11,y),5,5)
            p.drawLine(11,y,11,y-3)
            p.drawLine(11,y,14,y+1)
            p.setPen(QColor("#d0dbed"))
            p.drawText(22, y+4, p.fontMetrics().elidedText(name, Qt.ElideRight, 80))
            p.drawText(105, y+4, f"{c.value(key, local):.2f}")
            p.drawText(140, y+4, "‹  ◆  ›")
            points = c.keys.get(key, [])
            if self.graph.isChecked():
                continue
            for a in points:
                ms = round(a["time"]*1000)
                x, h = self.x(ms), y
                p.setBrush(QColor("#ffcb67" if (key,ms) in self.selected else "#917df7"))
                p.drawPolygon(QPolygon([QPoint(x-6,h),QPoint(x,h-6),QPoint(x+6,h),QPoint(x,h+6)]))
        if self.graph.isChecked() and self.rows:
            self.draw_curve(p,c)
        p.setPen(QColor("#ff93ab"))
        x = self.x(self.editor.position-c.start)
        p.drawLine(x, 20, x, self.height())
        p.end()

    def insert(self, key, ms):
        c = self.editor.editable_clip()
        if c:
            self.active = key
            self.editor.snapshot()
            c.set_key(key, ms, property_value(c,key,ms), "linear")
            self.selected = {(key,ms)}
            self.editor.changed()
            self.editor.property.setCurrentIndex(self.editor.property.findData(key))
            self.editor.seek(c.start+ms)

    def mouseDoubleClickEvent(self, ev):
        i = (ev.pos().y()-self.top)//self.row
        if self.graph.isChecked() and ev.pos().x()>=self.left and self.active in self.rows:
            self.insert(self.active,self.ms(ev.pos().x()))
        elif 0 <= i < len(self.rows):
            self.insert(self.rows[i], self.ms(ev.pos().x()))

    def mousePressEvent(self, ev):
        c = self.editor.clip()
        x = ev.pos().x()
        i = (ev.pos().y()-self.top)//self.row
        self.drag = None
        ms = self.ms(x)
        if self.graph.isChecked() and x>=self.left and self.active in self.rows:
            key = self.active
            bounds = self.bounds(c,key)
            def begin(index,handle):
                if self.editor.editable_clip() and ev.button()==Qt.LeftButton:
                    self.curve_drag = (key,index,handle,bounds,deepcopy(c.keys[key]))
            for pos,index,j in self.handles:
                if (pos-ev.pos()).manhattanLength()<=8:
                    begin(index,j)
                    return
            for index,point in enumerate(c.keys.get(key,[])):
                t = round(point["time"]*1000)
                if abs(self.x(t)-x)<=8 and abs(self.graph_y(point["value"],bounds)-ev.pos().y())<=8:
                    self.selected = {(key,t)}
                    self.editor.seek(c.start+t)
                    begin(index,None)
                    self.update()
                    return
            self.editor.seek(c.start+ms)
            return
        if 0 <= i < len(self.rows):
            key = self.active = self.rows[i]
            self.update()
            self.editor.property.setCurrentIndex(self.editor.property.findData(key))
            if 136 <= x < self.left:
                local = max(0,min(c.duration,self.editor.position-c.start))
                times = [round(p["time"]*1000) for p in c.keys.get(key, [])]
                if x < 150:
                    self.editor.seek(c.start+max((t for t in times if t<local), default=0))
                elif x >= 165:
                    self.editor.seek(c.start+min((t for t in times if t>local), default=c.duration))
                elif local in times:
                    self.selected = {(key,local)}
                    self.modify(None)
                else:
                    self.insert(key,local)
                return
            if 100 <= x < 136 and ev.button() == Qt.LeftButton:
                local = max(0,min(c.duration,self.editor.position-c.start))
                label, low, high, _ = PROPERTIES[key]
                v, accepted = QInputDialog.getDouble(self,label,"Giá trị",property_value(c,key,local),low,high,3)
                if accepted:
                    self.editor.commit_inspector(key, v)
                return
            hit = min((round(p["time"]*1000) for p in c.keys.get(key,[])), key=lambda t:abs(self.x(t)-x), default=None)
            if hit is not None and abs(self.x(hit)-x)<=8:
                ms = hit
                if ev.modifiers() & (Qt.ControlModifier|Qt.ShiftModifier):
                    self.selected.symmetric_difference_update({(key,ms)})
                elif (key,ms) not in self.selected:
                    self.selected = {(key,ms)}
                self.drag = (x,ms)
            elif x < self.left:
                return
            else:
                self.selected.clear()
        self.editor.seek(c.start+ms)

    def mouseMoveEvent(self, ev):
        if self.curve_drag:
            c = self.editor.clip()
            k,i,j,bounds,initial = self.curve_drag
            t,v = self.ms(ev.pos().x()), self.graph_value(ev.pos().y(),bounds)
            pt = c.keys[k][i]
            if j is None:
                low = round(initial[i-1]["time"]*1000)+1 if i else 0
                high = round(initial[i+1]["time"]*1000)-1 if i+1<len(initial) else c.duration
                t = max(low,min(high,t))
                pt.update(time=t/1000,value=max(PROPERTIES[k][1],min(PROPERTIES[k][2],v)))
                self.selected = {(k,t)}
            else:
                right = initial[i+1]
                params = list(controls(pt))
                params[j] = min(1,max(0,(t/1000-pt["time"])/(right["time"]-pt["time"])))
                if right["value"]!=pt["value"]:
                    params[j+1] = min(3,max(-2,(v-pt["value"])/(right["value"]-pt["value"])))
                pt["bezier"] = params
            self.update()
            return
        if ev.buttons() & Qt.LeftButton:
            self.editor.seek(self.editor.clip().start+self.ms(ev.pos().x()))

    def mouseReleaseEvent(self, ev):
        if self.curve_drag:
            k,i,j,bounds,initial = self.curve_drag
            self.curve_drag = None
            c = self.editor.clip()
            if c and c.keys[k]!=initial:
                changed,c.keys[k] = c.keys[k],initial
                self.editor.snapshot()
                c.keys[k] = changed
                self.editor.changed()
            return
        drag, self.drag = self.drag, None
        if drag and abs(ev.pos().x()-drag[0])>=3:
            self.modify(self.ms(ev.pos().x())-drag[1])

    def copy_points(self):
        c = self.editor.clip()
        if c and self.selected:
            first = min(t for _,t in self.selected)
            self.copied = [(k, round(p["time"]*1000)-first, deepcopy(p))
                           for k,points in c.keys.items() for p in points
                           if (k,round(p["time"]*1000)) in self.selected]

    def paste_points(self):
        c = self.editor.editable_clip()
        if not c:
            return
        local = min(c.duration,max(0,self.editor.position-c.start))
        updates = [(k,min(c.duration,local+t),p) for k,t,p in self.copied if k in c.properties]
        if not updates:
            return
        self.editor.snapshot()
        self.selected.clear()
        for k,t,p in updates:
            points = [a for a in c.keys.get(k,[]) if round(a["time"]*1000)!=t]
            c.keys[k] = points_for([*points,dict(p,time=t/1000)])
            self.selected.add((k,t))
        self.editor.changed()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        copy = menu.addAction("Sao chép keyframe")
        copy.setEnabled(bool(self.selected))
        paste = menu.addAction("Dán tại đầu phát")
        paste.setEnabled(bool(self.copied))
        remove = menu.addAction("Xóa keyframe")
        remove.setEnabled(bool(self.selected))
        ease = menu.addMenu("Nội suy")
        ease.setEnabled(bool(self.selected))
        options = {ease.addAction(label): name for name,label in EASINGS.items()}
        action = menu.exec(event.globalPos())
        if action == copy:
            self.copy_points()
        elif action == paste:
            self.paste_points()
        elif action == remove:
            self.modify(None)
        elif action in options:
            c = self.editor.editable_clip()
            if c:
                self.editor.snapshot()
                for k,points in c.keys.items():
                    for p in points:
                        if (k,round(p["time"]*1000)) in self.selected:
                            p["easing"] = options[action]
                            p.pop("range",None)
                self.editor.changed()

    def keyPressEvent(self, ev):
        if ev.modifiers() & Qt.ControlModifier and ev.key()==Qt.Key_C:
            self.copy_points()
        elif ev.modifiers() & Qt.ControlModifier and ev.key()==Qt.Key_V:
            self.paste_points()
        elif ev.modifiers() & Qt.ControlModifier and ev.key()==Qt.Key_A:
            self.selected = {(k,round(p["time"]*1000)) for k,points in self.editor.clip().keys.items() for p in points}
            self.update()
        elif ev.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.modify(None)
        else:
            super().keyPressEvent(ev)

    def modify(self, delta):
        c = self.editor.editable_clip()
        if not c or not self.selected:
            return
        if delta is not None:
            times = [t for _,t in self.selected]
            delta = max(-min(times), min(c.duration-max(times), delta))
            if not delta:
                return
        updated = deepcopy(c.keys)
        for key in {k for k,_ in self.selected}:
            mapped = {}
            for point in updated[key]:
                t = round(point["time"]*1000)
                if (key,t) in self.selected:
                    if delta is None:
                        continue
                    t += delta
                if t in mapped:
                    self.editor.status.setText("Đã có keyframe tại vị trí này.")
                    return
                mapped[t] = dict(point,time=t/1000)
            if mapped:
                updated[key] = points_for(list(mapped.values()))
            else:
                del updated[key]
        self.editor.snapshot()
        c.keys = updated
        self.selected = {(k,t+delta) for k,t in self.selected} if delta is not None else set()
        self.editor.changed()
