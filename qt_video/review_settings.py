"""Review narration preferences, independent from dubbing."""
import sys,json
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QComboBox,QLineEdit,QPlainTextEdit,
    QMessageBox,QSpinBox,QGridLayout)
from general_settings import button,label,row
from dubbing_settings import Dubbing,ENGINES,ONLINE,decode

def profile_id(value):
    return {"visual_video_review":"visual_scenes"}.get(value,value)


class Review(Dubbing):
    prefix="review-"
    page_index=3
    review=True

    def __init__(self,d):
        self.d=d
        d.page=3
        self.groups=[]
        self.primary=[]
        self.secondary=[]
        self.data={}
        self.pickers={}
        self.current=1
        self.sub=0
        self.ready=False
        self.worker=self.previous=None
        self.pending_tags=[]
        d.review_nav.setContentsMargins(0,5,0,0)
        for tabs,widths,buttons in [
            (["Cục bộ","Trực tuyến","Nhịp review","Thể loại ngữ cảnh"],[77,96,106,142],self.primary),
            (["Viết lời dẫn","Giọng đọc"],[101,94],self.secondary)]:
            for i,(name,width) in enumerate(zip(tabs,widths)):
                b=button(name,lambda j=i,sub=buttons is self.secondary:self.select(j,sub))
                b.setCheckable(True)
                b.setStyleSheet("min-height:36px;padding:0 6px")
                b.setFixedSize(width,38)
                buttons.append(b)
            bar=row(*buttons,None)
            bar.layout().setSpacing(6)
            bar.setFixedHeight(38)
            d.review_nav.addWidget(bar)
        self.subbar=bar
        f=self.group((1,0),"AI VIẾT LỜI DẪN")
        self.mode=d.field("review-ai-mode","Chế độ viết lời dẫn","online",dict(online="Trực tuyến",local="Cục bộ"))
        names={"shared-ai":"Theo thứ tự nguồn của Cấu hình AI"}
        names.update({k:v for k,v in (d.online|d.local).items() if k not in ("google","m2m100")})
        names["extract"]="Trích xuất"
        self.writer=d.field("review-ai-source","Nguồn AI ưu tiên","shared-ai",names)
        f.addRow(label("Kết nối các nguồn đang mở trong Cấu hình AI. Khi nguồn ưu tiên lỗi, SD Studio thử các nguồn dự phòng đã bật.","hint"))
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.rhythm()
        self.context()
        engine=d.values.get("review-voice-engine") or "capcut-direct"
        if engine in ("capcut-web","capcut-direct","capcut"):
            if engine=="capcut" and d.values.get("review-capcut-url"):d.values["review-capcut-private"]=d.values.get("review-capcut-private") or "1"
            engine="capcut"
        if engine not in ENGINES and engine not in ONLINE:engine="capcut"
        self.data["engine"]=engine
        if engine in ONLINE:
            d.values["review-online-engine"]=engine
            saved=d.values.get("review-voice-id","").split("\t")[0]
            if saved and not d.values.get("review-online-voice-"+engine):d.values["review-online-voice-"+engine]=saved
        else:d.values["review-local-engine"]=engine
        for k in ("online-records-edge","online-records-capcut","capcut-catalog-url"):self.value(k,"")
        self.voice_panel(False)
        self.voice_panel(True)
        d.bind("review-voice-engine","capcut-direct",self.current_engine,self.set_engine)
        self.ready=True
        self.select(1)
        d.finished.connect(self.cancel_load)

    def value(self,key,default):
        self.d.bind(self.prefix+key,default,lambda:self.data[key],lambda v:self.data.update({key:v}))

    def current_engine(self):
        e=self.data["engine"]
        return "capcut-direct" if e=="capcut" and not self.private.isChecked() else e

    def set_engine(self,e):
        self.data["engine"]="capcut" if e in ("capcut-web","capcut-direct") else e

    def activate(self,local,engine=None):
        if not local and self.clone.isChecked():
            self.previous=None
            self.clone.setChecked(False)
        super().activate(local,engine)

    def change_mode(self):
        if not self.ready:return
        self.refresh()
        if not self.writer.model().item(self.writer.currentIndex()).isEnabled():self.writer.setCurrentIndex(0)

    def refresh(self,*args):
        if not self.ready:return
        local=self.mode.currentData()=="local"
        for i in range(1,self.writer.count()):
            k=self.writer.itemData(i)
            ok=local if k=="extract" else k in self.d.orders[local][0]
            self.writer.model().item(i).setEnabled(ok)
            self.writer.view().setRowHidden(i,not ok)
        self.refresh_voices()

    def rhythm(self):
        f=self.group(2,"NHỊP LỜI DẪN REVIEW")
        grid=QGridLayout()
        grid.setHorizontalSpacing(16)
        f.addRow(grid)
        self.timing=[]
        for i,(key,title,lo,hi,step,suffix,default) in enumerate([
            ("rate","Tốc độ đọc",50,150,1,"%",100),("gap-ms","Dùng khoảng trống",0,1000,1," ms",0),
            ("pause-ms","Nhịp nghỉ giữa các đoạn",0,3000,50," ms",0),("density","Mật độ lời dẫn",25,100,5,"%",100)]):
            if i<2:
                spin=QSpinBox()
                spin.setRange(lo,hi)
                spin.setSuffix(suffix)
                spin.setAccessibleName(title)
                self.number(key,spin,default)
                spin.valueChanged.connect(self.d.changed)
                grid.addWidget(label(title),0,i)
                grid.addWidget(spin,1,i)
                if i==1:f.addRow(label("0 ms giữ nguyên khung của từng đoạn. Khi có khoảng trống trước đoạn kế tiếp, SD Studio có thể dùng thêm thời gian để giọng ít phải tăng tốc.","hint"))
            else:spin=self.d.field("review-"+key,title,default,(lo,hi,step,suffix))
            spin.setFixedHeight(38)
            if i==2:spin.setSpecialValueText("0 ms · Liền mạch")
            self.timing.append(spin)
        f.addRow(label("Ở mức 70%, khoảng 30% mỗi đoạn dành cho hình ảnh và tiếng gốc. Giảm để nói ít hơn. Mức 100% ưu tiên lời kể liền mạch. Mặc định không chèn nghỉ giữa các phần, giọng vẫn ngắt theo dấu câu. Mật độ không đổi tốc độ giọng hoặc thời lượng video.","hint"))
        info=label("","hint")
        def update():
            a,b,c,h=[s.value() for s in self.timing]
            info.setText(("Nhịp tự nhiên" if (a,b,c,h)==(100,0,0,100) else "Tùy chỉnh")+f" · {a}% · {b} ms · nghỉ {c} ms")
        def reset():
            for s,v in zip(self.timing,(100,0,0,100)):s.setValue(v)
        for s in self.timing:s.valueChanged.connect(update)
        update()
        reset_btn=button("Về nhịp tự nhiên",reset)
        reset_btn.setIcon(self.d.shell.icon("refresh"))
        f.addRow(row(info,None,reset_btn))

    def context(self):
        f=self.group(3,"THỂ LOẠI, PHONG CÁCH VÀ NGỮ CẢNH")
        root=Path(__file__).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"editor"
        path=root/"review_context_catalog.json"
        if not path.is_file():path=Path(__file__).resolve().parents[3]/"editor/review_context_catalog.json"
        catalog=json.loads(path.read_text("utf-8"))
        self.templates={v["id"]:v for v in sorted(catalog,key=lambda v:v["id"]!="chinese_movie_story")}
        # Normalize only the dialog's view. Opening settings must not rewrite
        # saved profiles or append obsolete choices to the generic combo box.
        style=profile_id(self.d.values.get("review-style"))
        self.d.values={**self.d.values,"review-tone":"",
                       "review-style":style if style in self.templates else "chinese_movie_story"}
        self.value("context-profiles","")
        create=button("Tạo hồ sơ…",lambda:self.profiles(True))
        create.setIcon(self.d.shell.icon("add"))
        manage=button("Hồ sơ ngữ cảnh…",lambda:self.profiles(False))
        manage.setIcon(self.d.shell.icon("transcript"))
        sample=button("Dùng ngữ cảnh mẫu",self.sample)
        for b,width in zip((create,manage,sample),(117,152,147)):
            b.setStyleSheet("min-height:22px;padding:6px 9px")
            b.setFixedSize(width,36)
        actions=row(create,manage,sample,None)
        actions.layout().setSpacing(11)
        f.addRow(actions)
        self.style=self.d.field("review-style","Thể loại","chinese_movie_story",{v["id"]:v["name"] for v in self.templates.values()})
        self.tone=self.d.field("review-tone","Phong cách","",{"":"Theo hồ sơ ngữ cảnh"})
        self.tone.setAccessibleName("Phong cách viết review")
        self.tone.setToolTip("Dùng văn phong của hồ sơ đang chọn, giữ nhịp đọc gọn, đều và tự nhiên.")
        details=label("","hint")
        details.setWordWrap(True)
        def describe():
            item=self.templates.get(self.style.currentData(),{})
            details.setText(item.get("description","")+" Follow the selected review_context; no additional tone override.")
        self.style.currentIndexChanged.connect(describe)
        self.tone.currentIndexChanged.connect(describe)
        describe()
        f.addRow(details)
        self.notes=QPlainTextEdit()
        self.notes.setAccessibleName("Ngữ cảnh viết review")
        self.d.bind("review-context",self.templates[self.style.currentData()]["notes"],self.notes.toPlainText,self.notes.setPlainText)
        self.notes.textChanged.connect(self.d.changed)
        self.notes.setMinimumHeight(165)
        self.notes.setMaximumHeight(313)
        f.addRow(self.notes)
        f.parentWidget().setMinimumHeight(505)
        self.notes.setPlaceholderText("Nhập ngữ cảnh review hoặc chọn hồ sơ phim Trung Quốc, ẩm thực đường phố…")
        self.selected_profile=label("","hint")
        f.insertRow(1,self.selected_profile)
        self.notes.textChanged.connect(self.show_profile)
        self.style.currentIndexChanged.connect(self.show_profile)
        self.tone.currentIndexChanged.connect(self.show_profile)
        self.style.activated.connect(self.sample)
        self.show_profile()
        if self.d.values.get("review-style") and not self.d.values.get("review-context"):
            self.sample()
            self.d.fields["review-context"]=(*self.d.fields["review-context"][:4],self.notes.toPlainText())

    def sample(self):
        data=self.templates.get(self.style.currentData())
        if data:self.notes.setPlainText(data["notes"])


    def show_profile(self,*_):
        saved=decode(self.data["context-profiles"],{})
        name=next((k for k,v in saved.items() if isinstance(v,dict)
                   and profile_id(v.get("id"))==self.style.currentData()
                   and v.get("notes")==self.notes.toPlainText().strip()),"") if isinstance(saved,dict) else ""
        self.selected_profile.setText("Hồ sơ đã chọn · "+name)
        self.selected_profile.setVisible(bool(name))

    def profiles(self,new):
        dlg=ReviewProfiles(self,new)
        if dlg.exec():
            self.data["context-profiles"]=dlg.serialized()
            self.style.setCurrentIndex(self.style.findData(dlg.genre.currentData()))
            self.tone.setCurrentIndex(self.tone.findData(dlg.tone.currentData()))
            self.notes.setPlainText(dlg.body())
            self.show_profile()
            self.d.changed()
        dlg.deleteLater()


class ReviewProfiles(QDialog):
    def __init__(self,r,new):
        from PySide6.QtWidgets import QListWidget,QHBoxLayout
        from PySide6.QtCore import Qt
        super().__init__(r.d)
        self.setObjectName("prefs")
        self.setWindowTitle("Hồ sơ ngữ cảnh review")
        self.resize(780,505)
        self.original=r.data["context-profiles"]
        data=decode(self.original,{})
        self.saved={k:v for k,v in data.items() if isinstance(v,dict)} if isinstance(data,dict) else {}
        self.templates=list(r.templates.values())
        self.modified=False
        layout=QVBoxLayout(self)
        layout.setContentsMargins(11,10,11,11)
        layout.setSpacing(6)
        layout.addWidget(label(self.windowTitle(),"title"))
        columns=QHBoxLayout()
        columns.setSpacing(6)
        left,right=QVBoxLayout(),QVBoxLayout()
        left.setSpacing(6)
        right.setSpacing(6)
        columns.addLayout(left)
        columns.addLayout(right,1)
        layout.addLayout(columns,1)
        def action(title,fn,icon=""):
            b=button(title,fn,title=="Lưu và dùng")
            b.setFixedHeight(36)
            if icon:b.setIcon(r.d.shell.icon(icon))
            return b
        left.addWidget(action("Tạo hồ sơ",self.create,"add"))
        self.choices=QListWidget()
        self.choices.setFixedWidth(301)
        self.choices.setHorizontalScrollMode(QListWidget.ScrollPerPixel)
        self.choices.setTextElideMode(Qt.ElideNone)
        self.choices.setStyleSheet("""QDialog#prefs QListWidget{background:#0e131c;border:1px solid #263147}
            QDialog#prefs QListWidget::item{padding:0 8px;margin:0;height:33px;border:0;border-bottom:1px solid #232c3c;border-radius:0}
            QDialog#prefs QListWidget::item:selected{background:#222e49}
            QScrollBar:horizontal{height:5px}""")
        left.addWidget(self.choices)
        self.name=QLineEdit()
        self.name.setMaxLength(64)
        self.name.setPlaceholderText("Nhập tên để lưu hồ sơ riêng")
        self.genre,self.tone=QComboBox(),QComboBox()
        for target,source in ((self.genre,r.style),(self.tone,r.tone)):
            for i in range(source.count()):target.addItem(source.itemText(i),source.itemData(i))
            target.setCurrentIndex(source.currentIndex())
        for title,w in (("Tên hồ sơ",self.name),("Thể loại",self.genre),("Phong cách",self.tone)):
            w.setAccessibleName(title)
            w.setFixedHeight(34)
            line=row(label(title),w)
            line.layout().setStretch(1,1)
            right.addWidget(line)
        self.notes=QPlainTextEdit()
        self.notes.setPlaceholderText("Mô tả chủ đề, văn phong, cấu trúc lời đọc và chi tiết nguồn cần tập trung…")
        self.notes.setPlainText(r.notes.toPlainText())
        right.addWidget(self.notes,1)
        layout.addWidget(label("Bấm Lưu cài đặt trong Thiết lập chung để giữ hồ sơ cho lần sau.","hint"))
        self.delete=action("Xóa hồ sơ",self.remove,"delete")
        self.save=action("Lưu và dùng",self.store,"save")
        self.save.setStyleSheet("QPushButton#primary:disabled{background:#1b2435;color:#8190a8;border-color:#283348}")
        self.use=action("Dùng ngữ cảnh này",self.accept)
        layout.addWidget(row(self.delete,None,action("Hủy",self.reject),self.use,self.save))
        self.name.textChanged.connect(self.buttons)
        self.notes.textChanged.connect(self.buttons)
        self.choices.currentRowChanged.connect(self.load)
        self.populate()
        if new:self.create()
        else:
            for i,v in enumerate(self.entries):
                if v.get("notes")==self.body() and profile_id(v.get("id"))==self.genre.currentData():
                    self.choices.setCurrentRow(i)
                    break
        self.buttons()

    def serialized(self):
        return json.dumps(self.saved,ensure_ascii=False) if self.modified else self.original

    def body(self):
        return self.notes.toPlainText().strip()[:4000]

    def populate(self):
        self.choices.clear()
        self.entries=list(self.saved.values())+self.templates
        for i,name in enumerate(list(self.saved)+[v["name"] for v in self.templates]):
            self.choices.addItem(name)
            self.choices.item(i).setToolTip("Hồ sơ tự tạo" if i<len(self.saved) else "Ngữ cảnh mẫu")

    def buttons(self):
        self.delete.setEnabled(0<=self.choices.currentRow()<len(self.saved))
        self.save.setEnabled(bool(self.name.text().strip() and self.body()))
        self.use.setEnabled(bool(self.body()))
        self.save.setDefault(self.save.isEnabled())
        self.use.setDefault(not self.save.isEnabled())

    def create(self):
        self.choices.setCurrentRow(-1)
        self.name.clear()
        self.name.setFocus()
        self.buttons()

    def load(self,i):
        if i<0:return
        v=self.entries[i]
        self.name.setText(list(self.saved)[i] if i<len(self.saved) else "")
        self.genre.setCurrentIndex(max(0,self.genre.findData(profile_id(v.get("id")))))
        self.tone.setCurrentIndex(max(0,self.tone.findData(v.get("tone",""))))
        self.notes.setPlainText(v.get("notes",""))
        self.buttons()

    def remove(self):
        if not self.delete.isEnabled():return
        del self.saved[self.choices.currentItem().text()]
        self.modified=True
        self.populate()
        self.create()

    def store(self):
        name=self.name.text().strip()
        i=self.choices.currentRow()
        editing=0<=i<len(self.saved)
        old=list(self.saved)[i] if editing else None
        if any(k!=old and k.casefold()==name.casefold() for k in self.saved):
            return QMessageBox.information(self,"Hồ sơ ngữ cảnh","Tên hồ sơ đã có. Chọn hồ sơ đó để sửa hoặc nhập tên khác.")
        if not editing and len(self.saved)>=50:
            return QMessageBox.information(self,"Hồ sơ ngữ cảnh","Bạn đã lưu 50 hồ sơ.")
        entry=dict(name=name,id=self.genre.currentData(),tone=self.tone.currentData(),notes=self.body())
        if editing:self.saved={name if k==old else k:entry if k==old else v for k,v in self.saved.items()}
        else:self.saved[name]=entry
        self.modified=True
        self.accept()
