from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from editor_catalog import EFFECT_GROUPS, LINKED_TRANSITIONS
from editor_icons import editor_icon

TEXT_PRESET_MIME = "application/x-rinachi-text-preset"
WAVEFORM_PRESET_MIME = "application/x-rinachi-audio-visualizer"
TRANSITION_MIME = "application/x-rinachi-transition"
EDGE_MOTION_MIME = "application/x-rinachi-edge-motion"
CLIP_EFFECT_MIME = "application/x-rinachi-effect"
MEDIA_MIME = "application/x-rinachi-media"

HEADER = 180
RULER = 30
LANE = 48


def clock(milliseconds):
    minutes, seconds = divmod(int(milliseconds) // 1000, 60)
    return f"{minutes:02}:{seconds:02}.{int(milliseconds) % 1000:03}"


class Timeline(QWidget):
    seek = Signal(int)
    track_chosen = Signal(str)
    clip_chosen = Signal(str)
    clip_pressed = Signal(str, bool)
    moved = Signal(str, str, int)
    trimmed = Signal(str, str, int)
    track_action = Signal(str, str)
    add_track = Signal()
    text_preset_dropped = Signal(str, str, int)
    waveform_preset_dropped = Signal(str)
    transition_dropped = Signal(str, str)
    transition_chosen = Signal(str)
    transition_removed = Signal(str)
    edge_motion_dropped = Signal(str, str, str)
    visual_effect_dropped = Signal(str, str)
    audio_effect_dropped = Signal(str, str)
    clip_context_requested = Signal(str, QPoint)
    layer_context_requested = Signal(str, QPoint)
    layer_rename_requested = Signal(str)
    media_dropped = Signal(str, str, int)

    def __init__(self, project):
        super().__init__()
        self.project = project
        self.position = 0
        self.zoom = 100
        self.selected = ""
        self.selected_ids = set()
        self.track = ""
        self.drag = None
        self.destination = None
        self.trim_drag = None
        self.trim_position = None
        self.scrubbing = False
        self.transition_target = None
        self.effect_target = None
        self.snap = False
        self.thumbnails = {}
        self.track_buttons = {}
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)
        self.add_button = self.tool("plus", "Thêm layer", self.add_track.emit)
        self.add_button.move(HEADER - 31, 3)
        self.setAccessibleName("Timeline nhiều lớp")
        self.resize_canvas()

    def dragEnterEvent(self, event):
        if any(event.mimeData().hasFormat(kind) for kind in
               (TEXT_PRESET_MIME, WAVEFORM_PRESET_MIME, TRANSITION_MIME, EDGE_MOTION_MIME, CLIP_EFFECT_MIME, MEDIA_MIME)):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(MEDIA_MIME):
            if self.media_destination(event.position()):
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if event.mimeData().hasFormat(CLIP_EFFECT_MIME):
            self.effect_target = self.visual_effect_target(event.position(), event.mimeData())
            self.update()
            if self.effect_target is not None:
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if event.mimeData().hasFormat(TRANSITION_MIME):
            self.transition_target = self.cut_target(event.position())
            self.update()
            if self.transition_target is not None:
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if event.mimeData().hasFormat(EDGE_MOTION_MIME):
            if self.motion_target(event.position()):
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if (event.position().x() >= HEADER
                and any(event.mimeData().hasFormat(kind) for kind in (TEXT_PRESET_MIME, WAVEFORM_PRESET_MIME))):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        point = event.position()
        mime = event.mimeData()
        self.transition_target = None
        self.effect_target = None
        self.update()
        if point.x() < HEADER:
            event.ignore()
            return
        if mime.hasFormat(MEDIA_MIME):
            track = self.media_destination(point)
            if track:
                path = bytes(mime.data(MEDIA_MIME)).decode("utf-8", errors="replace")
                self.media_dropped.emit(path, track, self.time_at(point.x()))
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if mime.hasFormat(CLIP_EFFECT_MIME):
            target = self.visual_effect_target(point, mime)
            if target is not None:
                category, _, effect = bytes(mime.data(CLIP_EFFECT_MIME)).decode("ascii", errors="ignore").partition(":")
                signal = self.audio_effect_dropped if category == "audio" else self.visual_effect_dropped
                signal.emit(effect, target.id)
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if mime.hasFormat(TRANSITION_MIME):
            incoming = self.cut_target(point)
            if incoming is not None:
                self.transition_dropped.emit(bytes(mime.data(TRANSITION_MIME)).decode("ascii", errors="ignore"), incoming.id)
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if mime.hasFormat(EDGE_MOTION_MIME):
            target = self.motion_target(point)
            if target:
                self.edge_motion_dropped.emit(bytes(mime.data(EDGE_MOTION_MIME)).decode("ascii", errors="ignore"), *target)
                event.acceptProposedAction()
            else:
                event.ignore()
            return
        if mime.hasFormat(WAVEFORM_PRESET_MIME):
            track_id = self.lane_at(point.y())
            if not track_id or self.project.find_track(track_id).locked:
                event.ignore()
                return
            self.waveform_preset_dropped.emit(bytes(mime.data(WAVEFORM_PRESET_MIME)).decode("ascii", errors="ignore"))
            event.acceptProposedAction()
            return
        if not mime.hasFormat(TEXT_PRESET_MIME):
            event.ignore()
            return
        try:
            preset = bytes(mime.data(TEXT_PRESET_MIME)).decode("ascii")
        except UnicodeDecodeError:
            return
        self.text_preset_dropped.emit(preset, self.lane_at(point.y()) or "", self.time_at(point.x()))
        event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.transition_target = None
        self.effect_target = None
        self.update()
        super().dragLeaveEvent(event)

    def media_destination(self, point):
        track_id = self.lane_at(point.y())
        if track_id and point.x() >= HEADER and not self.project.find_track(track_id).locked:
            return track_id
        return ""

    def visual_effect_target(self, point, mime):
        track_id = self.lane_at(point.y())
        if not track_id or point.x() < HEADER or self.project.find_track(track_id).locked:
            return None
        prefix, _, key = bytes(mime.data(CLIP_EFFECT_MIME)).decode("ascii", errors="ignore").partition(":")
        if prefix not in ("video", "audio") or key not in EFFECT_GROUPS[prefix]:
            return None
        position = self.time_at(point.x())
        return max((clip for clip in self.project.clips if clip.track == track_id
                    and (clip.has_audio if prefix == "audio" else clip.kind in ("video", "image"))
                    and clip.start <= position < clip.end),
                   key=lambda clip: clip.start, default=None)

    def cut_target(self, point):
        track_id = self.lane_at(point.y())
        if not track_id or point.x() < HEADER or self.project.find_track(track_id).locked:
            return None
        clips = sorted((clip for clip in self.project.clips if clip.track == track_id), key=lambda clip: clip.start)
        candidates = []
        for outgoing, incoming in zip(clips, clips[1:]):
            if any(clip.kind == "audio" for clip in (outgoing, incoming)):
                continue
            edge = self.project.transition_into(incoming)
            if edge is None and not 0 <= incoming.start - outgoing.end <= 1000:
                continue
            x0, x1 = sorted((self.x_at(incoming.start), self.x_at(outgoing.end)))
            if edge:
                x0, x1 = (self.x_at(time) for time in edge.bounds(incoming))
            if x0 - 15 <= point.x() <= x1 + 15:
                candidates.append((abs(point.x() - (x0 + x1) / 2), incoming))
        return min(candidates, key=lambda item: item[0])[1] if candidates else None

    def motion_target(self, point):
        track_id = self.lane_at(point.y())
        if not track_id or point.x() < HEADER or self.project.find_track(track_id).locked:
            return None
        position = self.time_at(point.x())
        for clip in self.project.clips:
            if clip.track == track_id and clip.kind != "audio" and clip.start <= position < clip.end:
                return clip.id, "in" if position - clip.start <= clip.duration / 2 else "out"
        return None

    def resize_canvas(self):
        self.setMinimumSize(max(500, round(self.x_at(max(1000, self.project.duration))) + 22),
                            max(70, RULER + LANE * len(self.project.tracks)))
        self.update_track_buttons()
        self.update()

    def tool(self, icon, label, callback):
        button = QToolButton(self)
        button.setObjectName("laneTool")
        button.setIcon(editor_icon(icon))
        button.setIconSize(QSize(16, 16))
        button.setFixedSize(26, 23)
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.clicked.connect(callback)
        button.show()
        return button

    def update_track_buttons(self):
        active = {track.id for track in self.project.tracks}
        for obsolete in self.track_buttons.keys() - active:
            for button in self.track_buttons.pop(obsolete):
                button.hide()
                button.deleteLater()
        for row, track in enumerate(reversed(self.project.tracks)):
            specs = (
                ("locked", "lock" if track.locked else "unlock", "Mở khóa" if track.locked else "Khóa"),
                ("visible", "eye" if track.visible else "hidden", "Ẩn hình" if track.visible else "Hiện hình"),
                ("muted", "mute" if track.muted else "volume", "Bật tiếng" if track.muted else "Tắt tiếng"),
                ("remove", "trash", "Xóa lớp"),
            )
            if track.id not in self.track_buttons:
                self.track_buttons[track.id] = [
                    self.tool(icon, label, lambda checked=False, key=track.id, kind=field:
                              self.track_action.emit(key, kind)) for field, icon, label in specs]
            for col, (button, (field, icon, label)) in enumerate(zip(self.track_buttons[track.id], specs)):
                name = f"{label} · {track.name}"
                button.setToolTip(name)
                button.setAccessibleName(name)
                color = "#e7adb8" if field == "remove" else "#a6dddd" if field in ("visible", "muted") else "#c1c3f2"
                button.setIcon(editor_icon(icon, color))
                border = {"locked": "#8473ae", "visible": "#579f9e", "muted": "#648fae", "remove": "#a6626c"}[field]
                button.setStyleSheet(f"QToolButton:enabled {{ border:1px solid {border}; border-radius:6px; }}")
                if field == "remove":
                    button.setEnabled(not track.locked)
                button.move(7 + col * 34, RULER + row * LANE + 23)

    def add_thumbnail(self, clip, frame):
        key = clip.id if clip.waveform else clip.path
        if key and key not in self.thumbnails and frame is not None and not frame.isNull():
            thumb = frame.scaled(100, 54, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                 Qt.TransformationMode.SmoothTransformation)
            if len(self.thumbnails) >= 512:
                self.thumbnails.pop(next(iter(self.thumbnails)))
            self.thumbnails[key] = QPixmap.fromImage(thumb)
            self.update()

    def x_at(self, position):
        span = max(10_000, self.project.duration)
        pixels_per_second = min(self.zoom, 200_000_000 / span)
        return HEADER + position / 1000 * pixels_per_second

    def time_at(self, x):
        return max(0, round((x - HEADER) * 1000 / (self.x_at(1000) - HEADER)))

    def clip_box(self, clip, track_ids):
        row = track_ids.index(clip.track)
        return QRectF(self.x_at(clip.start), RULER + row * LANE + 8,
                      max(3, self.x_at(clip.end) - self.x_at(clip.start)), LANE - 16)

    def joined_groups(self):
        groups = {}
        for clip in self.project.clips:
            if clip.link_group:
                groups.setdefault(clip.link_group, []).append(clip)
        return [sorted(clips, key=lambda clip: clip.start) for clips in groups.values() if len(clips) >= 2]

    def group_box(self, clips, ids):
        return self.clip_box(clips[0], ids).united(self.clip_box(clips[-1], ids))

    def paint_voice(self,painter,rect,clip,selected,track):
        from math import sin
        painter.save()
        painter.setClipRect(rect,Qt.IntersectClip)
        gradient = QLinearGradient(rect.topLeft(),rect.bottomLeft())
        gradient.setColorAt(0,QColor("#155359"))
        gradient.setColorAt(1,QColor("#0B2E33"))
        painter.setBrush(gradient)
        painter.setPen(QPen(QColor("#5EEAD4" if selected else "#34D399"),1.5))
        painter.drawRoundedRect(rect,7,7)
        y = rect.center().y()
        x = rect.left()
        painter.setPen(QColor("#CCFBF1"))
        editor_icon("mic").paint(painter,QRectF(x+8,y-9,18,18).toRect())
        if rect.width()>70:
            label = "Review phim" if track.name.casefold().startswith("review phim") else "Âm lồng"
            painter.drawText(QRectF(x+31,y-12,100,24),Qt.AlignVCenter,label)
        if rect.width()>185:
            right = rect.right()-70
            badge = QRectF(right,y-10,60,20)
            painter.setPen(QColor("#2A7B7E"))
            painter.drawRoundedRect(badge,5,5)
            painter.setPen(QColor("#99F6E4"))
            painter.drawText(badge,Qt.AlignCenter,clock(clip.duration).split(".")[0])
            painter.setPen(QPen(QColor("#5EEAD4"),1.6))
            for pos in range(max(int(x+124),0),min(int(right-8),self.width()),3):
                height = 2+abs(sin(pos*.027)+sin(pos*.23))*4
                painter.drawLine(QPointF(pos,y-height),QPointF(pos,y+height))
        painter.restore()

    def paintEvent(self, event):
        from redub_session import is_caption,is_voice
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor("#181e28"))
        tracks = list(reversed(self.project.tracks))
        ids = [track.id for track in tracks]
        painter.fillRect(0, 0, self.width(), RULER, QColor("#222a36"))
        painter.setPen(QColor("#aab8cd"))
        painter.drawText(7, 19, "LAYERS / TIME")
        for row, track in enumerate(tracks):
            top = RULER + LANE * row
            painter.fillRect(0, top, self.width(), LANE - 1, QColor("#252d3b" if row % 2 else "#202734"))
            painter.fillRect(0, top, HEADER - 1, LANE - 1,
                             QColor("#313a4b" if track.id == self.track else "#242d3a"))
            if track.id == self.track:
                painter.fillRect(0, top + 3, 2, LANE - 6, QColor("#9bafd9"))
            painter.setPen(QColor("#f0f3fa"))
            label = painter.fontMetrics().elidedText(track.name, Qt.TextElideMode.ElideRight, HEADER - 14)
            painter.drawText(7, top + 17, label)
        tick = next(step for step in (1000, 2000, 5000, 10000, 30000, 60000, 300000, 600000)
                    if self.x_at(step) - HEADER >= 80)
        first = self.time_at(event.rect().left()) // tick * tick
        for ms in range(first, self.time_at(event.rect().right()) + tick, tick):
            x = round(self.x_at(ms))
            painter.setPen(QColor("#333d4c"))
            painter.drawLine(x, RULER, x, self.height())
            painter.setPen(QColor("#8393ac"))
            painter.drawLine(x, RULER - 6, x, RULER)
            painter.drawText(x + 4, 19, clock(ms).removesuffix(".000"))
        groups = self.joined_groups()
        for members in groups:
            painter.setBrush(QColor("#544577"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(self.group_box(members, ids), 6, 6)
        from effects_engine import FRAME_MOVEMENT_TRANSITIONS
        edge_ticks = {}
        for edge in self.project.transitions:
            if not edge.paired:
                continue
            count = edge.sample_count()
            ticks = [n * (edge.duration // 2) / count for n in range(1, count + 1)]
            edge_ticks.setdefault(edge.incoming, []).extend(ticks)
            if edge.effect in FRAME_MOVEMENT_TRANSITIONS:
                edge_ticks.setdefault(edge.outgoing, []).extend(-t for t in ticks)
        for clip in sorted(self.project.clips, key=lambda item: item.start):
            rect = self.clip_box(clip, ids)
            if not event.rect().intersects(rect.toAlignedRect()):
                continue
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            tint = QColor({"video": "#29455d", "audio": "#248378", "image": "#54669b", "text": "#9654b0"}[clip.kind])
            track = self.project.find_track(clip.track)
            shape = QPainterPath()
            shape.addRoundedRect(rect, 6, 6)
            painter.save()
            if not track.visible or not self.project.show_clip(clip):
                painter.setOpacity(.48)
            if is_voice(clip,track):
                self.paint_voice(painter,rect,clip,clip.id in self.selected_ids,track)
                painter.restore()
                continue
            painter.fillPath(shape, tint)
            thumbnail = self.thumbnails.get(clip.id if clip.waveform else clip.path)
            if thumbnail is not None and not (clip.kind == "image" and clip.id in edge_ticks):
                painter.save()
                painter.setClipPath(shape)
                painter.setOpacity(.32 if track.visible else .18)
                width = min(rect.width(), rect.height() * 1.95)
                visible = event.rect().intersected(rect.toAlignedRect())
                i = max(0, int((visible.left() - rect.left()) / width))
                while rect.left() + i * width < visible.right():
                    box = QRectF(rect.left() + i * width, rect.top(), width, rect.height())
                    painter.drawPixmap(box, thumbnail, QRectF(thumbnail.rect()))
                    i += 1
                painter.restore()
            selected = clip.id in self.selected_ids
            painter.setPen(QPen(QColor("#edf4fd") if selected and not clip.link_group else tint.lighter(128),
                                1.6 if selected and not clip.link_group else 1))
            painter.drawPath(shape)
            if self.has_trim_handles(clip, rect):
                painter.fillRect(QRectF(rect.left() + 2, rect.top() + 4, 3, rect.height() - 8), QColor("#edf4fd"))
                painter.fillRect(QRectF(rect.right() - 5, rect.top() + 4, 3, rect.height() - 8), QColor("#edf4fd"))
            painter.setPen(QColor("#e8f0fb"))
            if rect.width() > 24:
                kind = {"video": "VIDEO", "audio": "ÂM THANH", "image": "ẢNH", "text": "VĂN BẢN"}[clip.kind]
                if clip.waveform:
                    kind = "SÓNG NHẠC"
                badge = bool(clip.filters) and rect.width() > 76
                reserve = 33 if badge else 12
                label = painter.fontMetrics().elidedText(f"{kind} · {clip.label}", Qt.TextElideMode.ElideRight,
                                                        int(rect.width()) - reserve)
                painter.drawText(rect.adjusted(9, 0, -3, 0), Qt.AlignmentFlag.AlignVCenter, label)
                if badge:
                    badge_box = QRectF(rect.right() - 27, rect.top() + 5, 22, 14)
                    painter.fillRect(badge_box, QColor("#4d3867"))
                    painter.drawText(badge_box, Qt.AlignmentFlag.AlignCenter, "FX")
            painter.restore()
            points = {point["time"] * 1000 for values in clip.keys.values() for point in values}
            # Show generated samples without baking the motion into editable keys twice.
            points.update(clip.duration + t if t < 0 else t for t in edge_ticks.get(clip.id, ()))
            for tick_time in points:
                x = self.x_at(clip.start + tick_time)
                y = rect.top() + 9 if clip.id in edge_ticks else rect.bottom() - 6
                diamond = QPolygonF([QPointF(x - 4, y), QPointF(x, y - 4),
                                     QPointF(x + 4, y), QPointF(x, y + 4)])
                painter.setBrush(QColor("#f5cb75"))
                painter.drawPolygon(diamond)
        for members in groups:
            selected = any(clip.id in self.selected_ids for clip in members)
            if len({c.track for c in members})==1 and all(is_caption(c,self.project.find_track(c.track)) for c in members):
                rect = self.group_box(members,ids)
                hidden = not self.project.subtitles_visible or not self.project.find_track(members[0].track).visible
                gradient = QLinearGradient(rect.topLeft(),rect.bottomLeft())
                gradient.setColorAt(0,QColor("#23293A" if hidden else "#4A347A"))
                gradient.setColorAt(1,QColor("#181D2B" if hidden else "#2B1F4D"))
                painter.setBrush(gradient)
                painter.setPen(QPen(QColor("#475569" if hidden else "#C4B5FD" if selected else "#7C5CC4"),1.5))
                painter.drawRoundedRect(rect,6,6)
                painter.setPen(QColor("#94A3B8" if hidden else "#F3E8FF"))
                painter.drawText(rect.adjusted(10,0,-6,0),Qt.AlignVCenter,
                                 f"CC    Phụ đề  ·  {len(members)} câu"+("  ·  Đang ẩn" if hidden else ""))
                continue
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#edf4fd" if selected else "#ad9bda"), 1.6))
            painter.drawRoundedRect(self.group_box(members, ids), 6, 6)
        clips = {clip.id: clip for clip in self.project.clips}
        painter.save()
        painter.setClipRect(QRectF(HEADER, RULER, max(0, self.width()-HEADER), self.height()-RULER))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = painter.font()
        font.setPointSize(8)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        badges = []
        for edge in self.project.transitions:
            incoming = clips[edge.incoming]
            span, area = self.transition_rects(edge, incoming, ids)
            if not (event.rect().intersects(span.toAlignedRect()) or event.rect().intersects(area.toAlignedRect())):
                continue
            painter.setPen(QPen(QColor(169, 223, 255, 160), 1, Qt.PenStyle.DashLine))
            painter.setBrush(QColor(116, 105, 210, 75))
            painter.drawRoundedRect(span, 6, 6)
            badges.append((edge, area))
        for edge, area in badges:
            painter.setBrush(QColor(29, 43, 67, 245))
            painter.setPen(QPen(QColor("#a9dfff"), 1.5))
            painter.drawRoundedRect(area, 8, 8)
            painter.setPen(QColor("#e9f8ff"))
            label = painter.fontMetrics().elidedText(LINKED_TRANSITIONS[edge.effect].name, Qt.TextElideMode.ElideRight,
                                                     max(0, int(area.width()) - 20))
            painter.drawText(area.adjusted(6, 0, -6, 0), Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()
        if self.transition_target:
            inside = self.clip_box(self.transition_target, ids)
            painter.setPen(QPen(QColor("#acf5ef"), 2))
            painter.drawLine(inside.topLeft(), inside.bottomLeft())
        if self.effect_target is not None:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#acf5ef"), 2))
            painter.drawRoundedRect(self.clip_box(self.effect_target, ids), 6, 6)
        if self.destination:
            track, start, _ = self.destination
            anchor = self.drag[0]
            members = [clip for clip in self.project.clips if clip.id in self.selected_ids]
            single_lane = all(clip.track == anchor.track for clip in members)
            for clip in members:
                lane = track if single_lane or clip == anchor or (anchor.link_group and clip.link_group == anchor.link_group) else clip.track
                at = clip.start + start - anchor.start
                painter.fillRect(QRectF(self.x_at(at), RULER + ids.index(lane) * LANE + 4,
                                        self.x_at(clip.duration) - HEADER, LANE - 8), QColor(160, 226, 209, 110))
        if self.trim_drag and self.trim_position is not None:
            clip, edge = self.trim_drag
            source = self.clip_box(clip, ids)
            x = self.x_at(self.trim_position)
            removed = QRectF(source.left() if edge == "before" else x, source.top(),
                             x - source.left() if edge == "before" else source.right() - x, source.height())
            painter.fillRect(removed.normalized(), QColor(17, 22, 33, 175) if removed.width() >= 0 else QColor(56, 162, 171, 110))
            painter.setPen(QPen(QColor("#edf4fd"), 2))
            painter.drawLine(QPointF(x, source.top()), QPointF(x, source.bottom()))
        marker = round(self.x_at(self.position))
        tip = QColor("#d4a3b9")
        painter.setPen(tip)
        painter.drawLine(marker, 15, marker, self.height())
        painter.setBrush(tip)
        painter.drawPolygon(QPolygonF([QPointF(marker - 5, 15), QPointF(marker + 5, 15), QPointF(marker, 21)]))

    def lane_at(self, y):
        row = int(y - RULER) // LANE
        return self.project.tracks[-1 - row].id if 0 <= row < len(self.project.tracks) else ""

    def has_trim_handles(self, clip, rect):
        return (clip.id == self.selected and not clip.link_group and len(self.selected_ids) == 1
                and rect.width() >= 26 and not self.project.find_track(clip.track).locked)

    def transition_rects(self, edge, incoming, ids):
        inside = self.clip_box(incoming, ids)
        start, end = edge.bounds(incoming)
        # A paired effect renders on the overlap but its badge marks the cut.
        center = self.x_at(end if edge.paired else (start + end) / 2)
        span = max(4., self.x_at(edge.duration) - self.x_at(0))
        width = max(110., min(180., span))
        return (QRectF(center - span / 2, inside.y() + 3, span, LANE - 23),
                QRectF(center - width / 2, inside.y() + 5, width, 27))

    def transition_at(self, point):
        if point.x() < HEADER or point.y() < RULER:
            return None
        ids = [track.id for track in reversed(self.project.tracks)]
        clips = {clip.id: clip for clip in self.project.clips}
        hits = []
        for edge in self.project.transitions:
            span, badge = self.transition_rects(edge, clips[edge.incoming], ids)
            if badge.contains(point) or span.contains(point):
                hits.append((not badge.contains(point), abs(point.x()-badge.center().x()), edge))
        return min(hits, key=lambda hit: hit[:2])[2] if hits else None

    def contextMenuEvent(self, event):
        point = QPointF(event.pos())
        edge = self.transition_at(point)
        if edge is not None:
            menu = QMenu(self)
            menu.addAction("Tinh chỉnh chuyển cảnh", lambda: self.transition_chosen.emit(edge.incoming))
            menu.addAction("Gỡ chuyển cảnh", lambda: self.transition_removed.emit(edge.incoming))
            menu.exec(event.globalPos())
        elif point.x() < HEADER and self.lane_at(point.y()):
            self.layer_context_requested.emit(self.lane_at(point.y()), event.globalPos())
        else:
            clip = self.clip_at(point)
            if clip:
                self.clip_context_requested.emit(clip.id, event.globalPos())

    def clip_at(self, point):
        if point.x() < HEADER:
            return None
        track = self.lane_at(point.y())
        position = self.time_at(point.x())
        clip = max((clip for clip in self.project.clips if clip.track == track and clip.start <= position < clip.end),
                   key=lambda item: item.start, default=None)
        if clip is not None:
            return clip
        return next((members[0] for members in self.joined_groups()
                     if members[0].track == track and members[0].start <= position < members[-1].end), None)

    def mouseDoubleClickEvent(self, event):
        point = event.position()
        if event.button() == Qt.MouseButton.LeftButton and point.x() < HEADER:
            track_id = self.lane_at(point.y())
            if track_id:
                self.layer_rename_requested.emit(track_id)
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.setFocus()
        point = event.position()
        transition = self.transition_at(point)
        if transition is not None:
            self.transition_chosen.emit(transition.incoming)
            return
        track = self.lane_at(point.y())
        position = self.time_at(point.x())
        clip = self.clip_at(point)
        if clip:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.clip_pressed.emit(clip.id, True)
                return
            ids = [track.id for track in reversed(self.project.tracks)]
            box = self.clip_box(clip, ids)
            if self.has_trim_handles(clip, box) and box.contains(point):
                if point.x() - box.left() <= 7:
                    self.trim_drag = (clip, "before")
                    return
                if box.right() - point.x() <= 7:
                    self.trim_drag = (clip, "after")
                    return
            self.clip_pressed.emit(clip.id, False)
            if not self.project.find_track(clip.track).locked:
                self.drag = (clip, position - clip.start, point.x(), point.y())
            else:
                self.seek.emit(position)
        elif point.x() >= HEADER:
            self.scrubbing = True
            self.seek.emit(position)
        elif track:
            self.track_chosen.emit(track)

    def mouseMoveEvent(self, event):
        point = event.position()
        if self.trim_drag:
            clip, edge = self.trim_drag
            position = self.time_at(point.x())
            self.trim_position = self.project.trim_boundary(clip, edge, position)
            self.update()
        elif self.drag:
            clip, offset, x, y = self.drag
            if abs(point.x() - x) + abs(point.y() - y) > 5:
                track = self.lane_at(point.y()) or clip.track
                start = max(0, self.time_at(point.x()) - offset)
                if self.snap:
                    start = self.snap_start(clip, start)
                earliest = min((item.start for item in self.project.clips if item.id in self.selected_ids), default=clip.start)
                start = max(clip.start - earliest, start)
                self.destination = track, start, clip.duration
                self.update()
        elif self.scrubbing and event.buttons() & Qt.MouseButton.LeftButton:
            self.seek.emit(self.time_at(point.x()))

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        trimming, position = self.trim_drag, self.trim_position
        self.trim_drag = self.trim_position = None
        self.scrubbing = False
        if trimming and position is not None:
            clip, edge = trimming
            if position != (clip.start if edge == "before" else clip.end):
                self.trimmed.emit(clip.id, edge, position)
        elif self.drag:
            clip, offset, _, _ = self.drag
            if self.destination:
                track, start, _ = self.destination
                self.moved.emit(clip.id, track, start)
            else:
                self.clip_chosen.emit(clip.id)
                self.seek.emit(clip.start + offset)
        self.drag = self.destination = None
        self.update()

    def snap_start(self, clip, start):
        points = {0, self.position}
        for candidate in self.project.clips:
            if candidate.id != clip.id and candidate.id not in self.selected_ids:
                points.update((candidate.start, candidate.end))
        positions = {point for point in points} | {point - clip.duration for point in points if point >= clip.duration}
        nearest = min(positions, key=lambda value: (abs(value - start), value))
        return nearest if abs(self.x_at(nearest) - self.x_at(start)) <= 9 else start
