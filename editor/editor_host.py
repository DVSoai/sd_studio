from threading import Thread
import sys
import json
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QWindow
from PySide6.QtWidgets import QApplication, QFrame, QScrollArea


def adjust_clip(e,clip,key,value):
    from copy import deepcopy
    from timeline_project import check_property,valid_color
    if e.project.find_track(clip.track).locked:raise ValueError("Lớp đang khóa.")
    e.select_clip(clip.id)
    if key=="speed":
        if clip.kind not in ("video","audio") or type(value) not in (int,float) or not .25<=value<=4:
            raise ValueError("Tốc độ cần trong khoảng 0,25–4.")
        e.set_clip_speed(value)
        if clip.speed!=value:raise ValueError("Clip không đủ khoảng trống hoặc có chuyển cảnh.")
        return
    trial=deepcopy(clip)
    if key.startswith("crop_") and clip.kind in ("video","image"):
        edges=list(trial.crop_edges)
        i=("left","right","top","bottom").index(key[5:])
        if type(value) not in (int,float) or not 0<=value<=.95 or value*100+edges[i^1]>=100:
            raise ValueError("Vùng cắt không hợp lệ.")
        trial.crop=""
        edges[i]=value*100
        trial.crop_edges=tuple(edges)
    elif key.startswith("chroma_") and clip.kind in ("video","image"):
        defaults=dict(color="#00ff00",threshold=.3,softness=.1)
        if key=="chroma_enabled" and type(value)==bool:
            trial.chroma=(trial.chroma or defaults) if value else None
        elif key=="chroma_color" and valid_color(value):
            trial.chroma=(trial.chroma or defaults)|dict(color=value)
        else:raise ValueError("Kiểm tra thông số tách nền.")
    elif key in ("fade_in","fade_out") and clip.has_audio:
        if type(value) not in (int,float) or not 0<=value<=30:raise ValueError("Thời gian mờ âm ngoài 0–30 giây.")
        trial.audio_tuning[key]=value
    elif key in ("text","font_family","color","text_alignment") and clip.kind=="text":
        if not isinstance(value,str) or not value.strip() or (key=="color" and not valid_color(value)) or (
                key=="text_alignment" and value not in ("left","right","center")) or (key=="font_family" and len(value)>100):
            raise ValueError("Giá trị chữ không hợp lệ.")
        setattr(trial,"text_align" if key=="text_alignment" else key,value)
    elif key=="line_spacing" and clip.kind=="text":
        if type(value) not in (float,int) or not .5<=value<=3:raise ValueError("Khoảng cách dòng ngoài 0,5–3.")
        trial.text_effects[key]=value
    else:
        check_property(trial,key,value)
        e.set_clip_property(trial,key,e.position-clip.start,value)
    from dataclasses import fields
    e.snapshot()
    for field in fields(clip):
        setattr(clip,field.name,getattr(trial,field.name))
    e.changed()


class EditorHost(QObject):
    """Keep the Qt surface and its dialogs connected to the Qt workspace."""

    command = Signal(str)

    def __init__(self, editor, handle):
        super().__init__()
        self.editor = editor
        self.active = False
        self.opened_once = False
        self.parent_window = QWindow.fromWinId(handle)
        if self.parent_window is None:
            raise RuntimeError("Không thể kết nối Edit Video với cửa sổ chính.")
        self.surface = QScrollArea()
        self.editor.host = self
        self.editor.set_embedded_layout()
        self.surface.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.surface.setFrameShape(QFrame.Shape.NoFrame)
        self.surface.setWidgetResizable(True)
        self.surface.setWidget(editor)
        self.surface.winId()
        window = self.surface.windowHandle()
        window.setParent(self.parent_window)
        window.setPosition(0, 0)
        self.surface.resize(1, 1)
        self.command.connect(self.apply, Qt.ConnectionType.QueuedConnection)
        Thread(target=self.receive, daemon=True).start()
        self.notify("ready")

    @staticmethod
    def notify(message):
        print(message, flush=True)

    def receive(self):
        for line in sys.stdin:
            self.command.emit(line.strip())
        self.command.emit("shutdown")

    @Slot(str)
    def apply(self, line):
        words = line.split()
        if not words:
            return
        if words == ["review-settings-changed"]:
            from review_dialog import ReviewDialog
            for dialog in self.editor.findChildren(ReviewDialog):
                if dialog.isVisible() and not dialog.dubbing:
                    dialog.refresh_settings()
            return
        if words[0] == "view" and len(words) == 4:
            active = words[3] == "1"
            if not active:
                if self.active:
                    self.editor.pause()
                    self.editor.preview.close()
                    self.surface.hide()
                self.active = False
                return
            self.surface.resize(max(1, int(words[1])), max(1, int(words[2])))
            if not self.active:
                self.active = True
                self.surface.show()
                if not self.opened_once:
                    self.opened_once = True
                    if self.editor.project.clips:
                        QTimer.singleShot(0, self.editor.fit_embedded_workspace)
                self.editor.preview.render_at(self.editor.position, seek=True)
        elif words[0] == "mcp":
            try:
                seq, name, args = json.loads(line[4:])
            except (ValueError, TypeError):
                return
            try:
                result = self.tool(name, args)
            except (ValueError,IndexError) as exc:
                result = dict(error=str(exc)[:200] if isinstance(exc,ValueError) else "Chỉ số clip hoặc lớp không hợp lệ.")
            except Exception:
                result = dict(error="Không thực hiện được thao tác Edit Video.")
            self.notify("mcp "+json.dumps([seq,result],ensure_ascii=True))
        elif words[0] == "close":
            dialog = QApplication.activeModalWidget()
            if dialog is not None or not self.editor.close():
                self.notify("close-cancelled")
        elif words[0] == "shutdown":
            self.editor.preview.shutdown()
            QApplication.quit()

    def tool(self, name, args):
        e = self.editor
        if not self.active or QApplication.activeModalWidget() is not None:
            return dict(error="Cửa sổ Edit Video chưa sẵn sàng.")
        if name == "editor_seek":
            e.seek(args["position_ms"])
        elif name == "editor_select":
            index = args["index"]-1
            if not 0 <= index < len(e.project.clips):
                return dict(error="Không có clip này.")
            e.select_clip(e.project.clips[index].id)
        elif name == "editor_import":
            path=Path(args["path"]).resolve()
            e.register_media([path])
            if str(path) not in e.project.media and path.suffix.lower()!=".rnv":
                return dict(error="Không nhập được phương tiện.")
        elif name == "editor_place_media":
            media=list(e.project.media)
            index=args["index"]-1
            if not 0<=index<len(media):return dict(error="Không có phương tiện này.")
            count=len(e.project.clips)
            if "track" in args:
                layer=e.project.tracks[args["track"]-1]
                pos=args["start_ms"]
                length=list(e.project.media.values())[index][1]
                if layer.locked or not e.project.fits(layer.id,pos,length):return dict(error="Lớp khóa hoặc trùng clip.")
                e.add_media(Path(media[index]),layer,pos)
            else:e.add_media(Path(media[index]))
            if len(e.project.clips)==count:return dict(error="Không đặt được phương tiện.")
        elif name == "editor_cues":
            from timeline_project import MAX_TIME
            from auto_subtitles import format_subtitle_cues
            cues=format_subtitle_cues(args["cues"],args["columns"],e.project.width,max_lines=args["max_lines"])
            if not cues or max(row[1] for row in cues)>MAX_TIME:raise ValueError("Mốc ngoài thời gian cho phép.")
            e.add_subtitle_cues(cues,"Phụ đề dịch" if args["translated"] else "Phụ đề nhận dạng")
        elif name == "editor_style" and "property" in args:
            adjust_clip(e,e.project.clips[args["index"]-1],args["property"],args["value"])
        elif name == "editor_style":
            import re
            clip=e.project.clips[args["index"]-1]
            if clip.kind!="text" or e.project.find_track(clip.track).locked:return dict(error="Chọn lớp chữ chưa khóa.")
            if not re.fullmatch(r"#[0-9a-fA-F]{6}",args["color"]):return dict(error="Màu phải có dạng #RRGGBB.")
            e.snapshot()
            clip.color=args["color"]
            clip.base["font_size"]=args["size"]
            e.select_clip(clip.id)
            e.changed()
        elif name == "editor_add_text":
            before = len(e.project.clips)
            if "duration_ms" in args:
                from timeline_project import MAX_TIME
                if args["start_ms"]+args["duration_ms"]>MAX_TIME:raise ValueError("Mốc ngoài timeline.")
                e.snapshot()
                track=e.project.add_track()
                clip=e.project.add_text(args["text"],"Segoe UI","#ffffff",args["duration_ms"],track,args["start_ms"])
                e.select_clip(clip.id)
                e.changed()
            else:
                e.insert_text_clip(dict(text=args["text"],font_family="Segoe UI",color="#FFFFFF",
                                        font_size=33,y=.78,text_style=""),e.position,e.track())
            if len(e.project.clips) != before+1:
                return dict(error="Không thể thêm lớp chữ.")
        elif name in ("editor_move","editor_trim"):
            clip=e.project.clips[args["index"]-1]
            if e.project.find_track(clip.track).locked:return dict(error="Lớp đang khóa.")
            pos=args["position_ms"]
            e.select_clip(clip.id)
            if name=="editor_move":
                track=e.project.tracks[args["track"]-1]
                if track.locked:return dict(error="Lớp đích đang khóa.")
                e.move_clip(clip.id,track.id,pos)
                if (clip.track,clip.start)!=(track.id,pos):return dict(error="Không thể di chuyển clip.")
            else:
                if not clip.start<pos<clip.end:return dict(error="Điểm cắt ngoài clip.")
                e.trim_from_timeline(clip.id,args["edge"],pos)
                if clip in e.project.clips:return dict(error="Không cắt được clip.")
        elif name=="editor_track" and "action" in args:
            track=e.project.tracks[args["track"]-1]
            if track.locked:raise ValueError("Lớp đang khóa.")
            op=args["action"]
            value=args.get("value")
            if op=="remove":
                if len(e.project.tracks)<2 or any(c.track==track.id for c in e.project.clips):
                    raise ValueError("Chỉ gỡ lớp trống và phải giữ ít nhất một lớp.")
                e.track_action(track.id,"remove")
            else:
                if op=="rename":
                    if not isinstance(value,str) or not 1<=len(value.strip())<=80:raise ValueError("Tên lớp không hợp lệ.")
                    key,value="name",value.strip()
                else:
                    if type(value) not in (float,int) or not 0<=value<=10:raise ValueError("Âm lượng ngoài khoảng 0–10.")
                    key="gain"
                e.snapshot()
                setattr(track,key,value)
                e.changed()
        elif name == "editor_track":
            track=e.project.tracks[args["track"]-1]
            if track.locked and args["field"]!="locked":return dict(error="Lớp đang khóa.")
            if getattr(track,args["field"])!=(args["value"]=="on"):
                e.track_action(track.id,args["field"])
        elif name == "editor_action":
            if args["action"] in ("undo","redo") and not getattr(e,args["action"]+"_history"):
                return dict(error="Không có thao tác trong lịch sử.")
            action=args["action"]
            dialogs={"subtitles":"start_subtitles","voiceover":"voiceover","review":"review_movie",
                     "export":"export","watermark":"edit_watermark","subtitle_cover":"edit_subtitle_cover"}
            if action in dialogs:
                fn=getattr(e,dialogs[action])
                QTimer.singleShot(0,e,fn)
                return dict(status="waiting_for_input",dialog=action)
            if action in ("split","delete"):
                before=len(e.project.clips)
                (e.split_clip if action=="split" else e.remove_clip)()
                if len(e.project.clips)==before:raise ValueError("Kiểm tra clip đang chọn, vị trí và khóa lớp.")
            else:{"undo":e.undo,"redo":e.redo,"add_track":e.add_track}[action]()
        elif name == "project_save":
            if not e.save():return dict(error="Không lưu được dự án.")
        elif name != "editor_info":
            return dict(error="Lệnh không hỗ trợ.")
        offset=args.get("offset",0)
        limit=args.get("limit",60)
        return dict(selected=getattr(e,"selected",""),offset=offset,media=[Path(k).name for k in list(e.project.media)[:60]],position_ms=e.position,duration_ms=e.project.duration,tracks=len(e.project.tracks),
                    total=len(e.project.clips),dirty=e.dirty,
                    layers=[dict(index=i,id=t.id,name=t.name,gain=t.gain,visible=t.visible,locked=t.locked,muted=t.muted)
                            for i,t in enumerate(e.project.tracks[:60],1)],
                    clips=[dict(index=i,id=c.id,kind=c.kind,track=e.project.tracks.index(e.project.find_track(c.track))+1,start_ms=c.start,duration_ms=c.duration)
                           for i,c in enumerate(e.project.clips[offset:offset+limit],offset+1)])

    def finish(self):
        self.surface.hide()
        QApplication.quit()
