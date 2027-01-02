"""Qt controls for dialogue translation and speech generation."""
import json
import sys
from pathlib import Path
from PySide6.QtCore import Qt,QSize,QProcess,QUrl
from PySide6.QtWidgets import (QLineEdit,QComboBox,QFormLayout,QGridLayout,QGroupBox,QRadioButton,
                               QSlider,QSpinBox,QVBoxLayout,QWidget)
from general_settings import button,label,row

if not getattr(sys,"frozen",False):
    sys.path.append(str(Path(__file__).resolve().parents[1]/"editor"))
from dubbing_local_voice import choices,ENGINES
from dubbing_cast import scope,role_voices,DEFAULTS

VOICE_STYLE="""
            QComboBox {min-height:22px}
            QRadioButton {spacing:8px}
            QRadioButton::indicator {width:12px;height:12px;border-radius:7px;background:#131b28;border:1px solid #080e18}
            QRadioButton::indicator:checked {background:qradialgradient(cx:.5,cy:.5,radius:.5,fx:.5,fy:.5,stop:0 #99a1b0,stop:.4 #99a1b0,stop:.5 #172132);border-color:#070e17}
            QCheckBox::indicator {width:12px;height:12px;border:1px solid #080e18;border-radius:1px;background:#131b28}
            QCheckBox::indicator:checked {background:#1c2636;border-color:#080e18}
            QCheckBox::indicator:hover {border-color:#7286ae}
            QPushButton#voiceProvider {padding:0 10px;text-align:left;min-height:40px;background:#233047;border:1px solid #3b506f}
            QPushButton#voiceProvider:hover {border-color:#8795df}
            QPushButton#voiceProvider:checked {background:#242e51;border-color:#666cf2;font-weight:600}
        """

ONLINE={"capcut":"CapCut TTS","edge":"Microsoft Edge TTS","google":"Google TTS"}
LANG=dict(vi="Tiếng Việt",en="Tiếng Anh",zh="Tiếng Trung",ja="Tiếng Nhật",ko="Tiếng Hàn",
          fr="Tiếng Pháp",de="Tiếng Đức",es="Tiếng Tây Ban Nha",th="Tiếng Thái",id="Tiếng Indonesia",
          ru="Tiếng Nga",it="Tiếng Ý",pt="Tiếng Bồ Đào Nha",hi="Tiếng Hindi")
PROMPT=("Dịch sát lời gốc sang ngôn ngữ đích, tự nhiên và dễ đọc. Dùng câu trước và sau để hiểu nghĩa. "
        "Giữ đúng người nói, tên riêng, quan hệ, xưng hô và sắc thái. Không thêm lời dẫn, bình luận hoặc tình tiết. "
        "Giữ mã câu, thứ tự và mốc thời gian; chỉ trả lời thoại đã dịch.")

def decode(value,default):
    try:
        data=json.loads(value)
        if isinstance(data,type(default)):return data
    except (TypeError,ValueError):pass
    return default

def voices(d,engine,url,data):
    if engine in ENGINES:return choices(engine)
    if engine=="google":
        return [dict(id=k,language=k,name="Google · "+LANG[k.split("-")[0]]) for k in ("vi","en","zh-CN")]
    if engine=="edge" or url:
        if engine=="edge" or url==data.get("capcut-catalog-url"):
            cache=decode(data.get("online-records-"+engine),[])
            if cache:return cache
        if url and engine=="capcut":return []
        return [dict(id="vi-VN-"+i+"Neural",language="vi-VN",name=n,gender=g)
                for i,n,g in [("HoaiMy","Hoài My","female"),("NamMinh","Nam Minh","male")]]
    root=Path(getattr(d.shell,"icons","bin/Release/action-icons")).parent
    launcher=getattr(getattr(d.shell,"projects",None),"exe",None)
    release=Path(launcher or sys.executable).resolve().parent
    for path in (root,release,Path(sys.executable).parent,Path(__file__).resolve().parents[1]/"bin/Release"):
        file=path/"capcut-voice-catalog.json"
        if file.is_file():
            return [dict(v,language=v["locale"]) for v in decode(file.read_text("utf-8-sig"),[])]
    return []

class Dubbing:
    page_index=1
    prefix="voiceover-"
    review=False
    def __init__(self,d):
        self.d=d
        self.groups=[]
        self.primary=[]
        self.secondary=[]
        d.dub_nav.setContentsMargins(0,5,0,0)
        self.data={}
        self.pickers={}
        self.current=1
        self.sub=0
        self.ready=False
        d.page=0
        self.value("web-browsers","2")
        self.value("web-tabs","4")
        d.page=1
        for names,widths,buttons in [
            (["Cục bộ","Trực tuyến","Nhịp lồng tiếng","Dịch thuật ngữ cảnh","Lồng tiếng giọng nam nữ"],[77,96,127,157,183],self.primary),
            (["Dịch thuật","Lồng tiếng"],[97,97],self.secondary)]:
            for i,(name,width) in enumerate(zip(names,widths)):
                b=button(name,lambda j=i,sub=buttons is self.secondary:self.select(j,sub))
                b.setCheckable(True)
                b.setStyleSheet("min-height:36px;padding:0 6px")
                b.setFixedSize(width,38)
                buttons.append(b)
            bar=row(*buttons,None)
            bar.layout().setSpacing(6)
            bar.setFixedHeight(38)
            d.dub_nav.addWidget(bar)
        self.subbar=bar
        self.translation()
        self.rhythm()
        self.context()
        self.value("engine","capcut")
        current=self.data["engine"]
        if current in ENGINES or current in ONLINE:
            d.values["voiceover-"+("local" if current in ENGINES else "online")+"-engine"]=current
        self.value("cast-presets","")
        self.worker=None
        self.previous=None
        self.pending_tags=[]
        for name in ("online-records-edge","online-records-capcut","capcut-catalog-url"):self.value(name,"")
        self.voice_panel(False)
        self.voice_panel(True)
        self.cast_panel()
        self.ready=True
        self.select(1)
        self.d.finished.connect(self.cancel_load)

    def value(self,key,default):
        self.d.bind("voiceover-"+key,default,lambda:self.data[key],lambda v:self.data.update({key:v}))

    def group(self,index,title):
        g=QGroupBox(title)
        form=QFormLayout(g)
        form.setContentsMargins(19,27,19,18)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setSpacing(10)
        g.setStyleSheet("""QRadioButton::indicator{width:16px;height:16px;border:1px solid #6982aa;border-radius:9px;background:#0b101a}
            QRadioButton::indicator:checked{background:#6377fd;border:3px solid #bbcbff;width:12px;height:12px}
            QComboBox,QSpinBox{min-height:22px}""")
        self.d.layouts[self.page_index].addWidget(g)
        self.groups.append((index,g))
        self.d.form=form
        return form

    def select(self,i,sub=False):
        if sub:self.sub=i
        else:self.current=i
        self.subbar.setVisible(self.current==1)
        for buttons,active in [(self.primary,self.current),(self.secondary,self.sub)]:
            for j,b in enumerate(buttons):b.setChecked(j==active)
        for idx,g in self.groups:g.setVisible(idx==((1,self.sub) if self.current==1 else self.current))
        self.refresh()
        self.d.layouts[self.page_index].setContentsMargins(0,0 if self.current==1 and self.sub==1 else 1,9,6)
        self.d.layouts[self.page_index].setSpacing(14 if self.current==1 and self.sub==1 else 10)
        (self.d.review_area if self.review else self.d.dub_area).verticalScrollBar().setValue(0)

    def translation(self):
        f=self.group((1,0),"AI DỊCH LỜI THOẠI")
        self.mode=self.d.field("voiceover-translation","Chế độ dịch lời thoại","online",dict(online="Trực tuyến",local="Cục bộ") | ({"none":"Giữ nguyên lời thoại"} if self.d.values.get("voiceover-translation")=="none" else {}))
        self.sources=[]
        for mode,names in [("online",self.d.online),("local",self.d.local)]:
            c=self.d.field("voiceover-"+mode+"-source","Nguồn AI ưu tiên","shared-ai",{"shared-ai":"Theo thứ tự nguồn của Cấu hình AI",**names})
            self.sources.append((mode,c,names))
        self.google=self.d.field("voiceover-google-fallback","Cho phép Google Dịch dự phòng","0","flag")
        self.mode.currentIndexChanged.connect(self.refresh)
        f.addRow(label("AI phân tích cốt truyện và dịch lời thoại độc lập với nguồn giọng đọc. Có thể dịch trực tuyến rồi tạo giọng cục bộ.","hint"))
        f.addRow(label("Kết nối các nguồn đang mờ trong Cấu hình AI. Khi nguồn ưu tiên lỗi, SD Studio thử các nguồn dự phòng đã bật.","hint"))

    def rhythm(self):
        f=self.group(2,"NHỊP LỒNG TIẾNG")
        grid=QGridLayout()
        self.spins=[]
        info=label("","section")
        def update():
            speed,gap=[s.value() for s in self.spins]
            info.setText(("Nhịp tự nhiên" if (speed,gap)==(100,500) else "Tùy chỉnh")+f" · {speed}% · {gap} ms")
            self.d.changed()
        for i,(k,title,lo,hi,step,default,suffix) in enumerate([
            ("speed","Tốc độ đọc",50,150,5,100,"%"),("gap-ms","Dùng khoảng trống",0,1000,25,500," ms")]):
            w=QSpinBox()
            w.setRange(lo,hi)
            w.setSuffix(suffix)
            w.setSingleStep(step)
            w.setAccessibleName(title)
            self.number(k,w,default)
            self.spins.append(w)
            w.valueChanged.connect(update)
            grid.addWidget(label(title),0,i)
            grid.addWidget(w,1,i)
        update()
        f.addRow(grid)
        f.addRow(label("0 ms giữ nguyên khung của từng đoạn. Khi có khoảng trống trước đoạn kế tiếp, SD Studio có thể dùng thêm thời gian để giọng ít phải tăng tốc.","hint"))
        reset=button("Về nhịp tự nhiên",lambda:(self.spins[0].setValue(100),self.spins[1].setValue(500)))
        reset.setIcon(self.d.shell.icon("refresh"))
        f.addRow(row(info,None,reset))

    def number(self,key,w,default):
        def put(v):
            try:w.setValue(int(v))
            except (ValueError,TypeError):w.setValue(default)
        self.d.bind(self.prefix+key,str(default),lambda:str(w.value()),put)

    def context(self):
        f=self.group(3,"DỊCH SÁT LỜI GỐC")
        self.d.field("voiceover-target-language","Ngôn ngữ đích","vi",LANG)
        style=QComboBox()
        style.addItem("Dịch sát lời gốc")
        f.addRow("Ngữ cảnh",style)
        f.addRow(label("Dịch ngay từ phụ đề nguồn, dùng câu trước và sau để hiểu nghĩa. Giữ tên, xưng hô và lời thoại gốc, không dựng cốt truyện hoặc viết lời review.","hint"))
        from PySide6.QtWidgets import QPlainTextEdit
        memo=QPlainTextEdit()
        self.d.bind("voiceover-context",PROMPT,memo.toPlainText,memo.setPlainText)
        memo.textChanged.connect(self.d.changed)
        f.addRow(memo)
        memo.setFixedHeight(125)
        memo.setAccessibleName("Hướng dẫn dịch")
        f.addRow(row(None,button("Dùng mẫu ngắn",lambda:memo.setPlainText(PROMPT))))
        self.d.field("voiceover-glossary","Khóa tên và xưng hô").setPlaceholderText("Ví dụ: Xiao Yan → Tiêu Viêm, giữ xưng hô sư phụ")
        self.d.field("voiceover-translate-lyrics","Dịch lời bài hát","0","flag")
        f=self.group(3,"CHIA LƯỢT DỊCH")
        for name,default in [("Web",20),("API",50)]:
            s=QSlider(Qt.Horizontal)
            s.setRange(1,100)
            self.number(name.lower()+"-batch-size",s,default)
            count=label(f"{s.value()} câu","badge")
            s.valueChanged.connect(lambda v,l=count:l.setText(f"{v} câu"))
            s.valueChanged.connect(self.d.changed)
            s.setAccessibleName("Tối đa mỗi lượt "+name)
            f.addRow(s.accessibleName(),row(s,count))
        hint=label("Web mặc định 20 câu, API 50 câu. Sau 2 lần lỗi liên tiếp, giảm dần tới 8 câu Web hoặc 10 câu API. Tự tăng lại sau 3 lượt thành công.","hint")
        hint.setWordWrap(True)
        f.addRow(hint)

    def voice_panel(self,local):
        key="local" if local else "online"
        names=ENGINES if local else ONLINE
        self.value(key+"-engine",next(iter(names)))
        self.value(key+"-language","vi")
        for k in (["local-voice"] if local else ["online-voice-"+i for i in names]):self.value(k,"")
        if not local:
            self.source=QComboBox()
            self.source.setAccessibleName("Nguồn giọng đọc")
            self.source.addItems(["Trực tuyến","Cục bộ"])
            self.source.setStyleSheet("min-height:22px")
            self.source.setFixedHeight(36)
            self.source.activated.connect(lambda i:self.activate(bool(i)))
            self.source_bar=QWidget()
            container=QVBoxLayout(self.source_bar)
            container.setContentsMargins(0,0,0,0)
            container.setSpacing(10)
            title=label("Nguồn giọng đọc")
            title.setFixedWidth(105)
            top=row(title,self.source)
            top.layout().setSpacing(6)
            top.layout().setStretch(1,1)
            container.addWidget(top)
            note=label("Nguồn giọng đọc độc lập với AI dịch / viết lời dẫn. Có thể dùng AI trực tuyến cùng giọng cục bộ.","hint")
            note.setFixedHeight(24)
            container.addWidget(note)
            self.d.layouts[self.page_index].addWidget(self.source_bar)
            self.groups.append(((1,1),self.source_bar))
        f=self.group(0 if local else (1,1),"GIỌNG ĐỌC REVIEW" if self.review else "LỒNG TIẾNG")
        f.setContentsMargins(18,26,18,47 if local else 18)
        f.setHorizontalSpacing(13)
        f.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        f.parentWidget().setStyleSheet(VOICE_STYLE)
        radio=QRadioButton("Dùng giọng đọc "+("cục bộ" if local else "trực tuyến"))
        radio.setAutoExclusive(False)
        radio.clicked.connect(lambda:self.activate(local))
        status=label("Đang áp dụng","smalltag")
        status.setStyleSheet("QLabel#smalltag{background:#11302c;border-color:#1c7556;color:#61e5bd;padding:2px 5px}")
        dirty=label("Chưa lưu","smalltag")
        dirty.setStyleSheet("QLabel#smalltag{background:#2b2516;border-color:#805d18;color:#ffcd5c;padding:2px 5px}")
        status.setFixedSize(98,25)
        dirty.setFixedSize(71,25)
        for tag in (status,dirty):tag.setAlignment(Qt.AlignCenter)
        self.pending_tags.append(dirty)
        line=row(radio,None,status,dirty)
        line.layout().setSpacing(11)
        line.setFixedHeight(26)
        f.addRow(line)
        if local:
            self.local_note=label("Chỉ tạo giọng trên máy. Nguồn AI dịch được chọn độc lập ở Dịch thuật.","hint")
            self.local_note.setFixedHeight(21)
            if not self.review:f.addRow(self.local_note)
        tiles={}
        grid=QGridLayout()
        grid.setContentsMargins(0,1,0,0 if local else 3)
        grid.setSpacing(7)
        grid.setColumnStretch(0,1)
        grid.setColumnStretch(1,1)
        for i,(id_,name) in enumerate(names.items()):
            b=button(name+(" · tiếng Anh và Trung" if id_=="kokoro" else ""),lambda v=id_:self.activate(local,v))
            b.setObjectName("voiceProvider")
            b.setCheckable(True)
            b.setIcon(self.d.shell.icon("voice"))
            b.setIconSize(QSize(20,20))
            b.setFixedHeight(42)
            tiles[id_]=b
            grid.addWidget(b,*divmod(i,2))
        f.addRow(grid)
        if local:
            self.clone=self.d.field(self.prefix+"reference-enabled","Dùng giọng clone · tùy chọn","0","flag")
            if hasattr(self.d.shell,"icons"):
                check_icon=(self.d.shell.icons/"settings/check.svg").as_posix()
                self.clone.setStyleSheet('QCheckBox::indicator:checked {image:url("'+check_icon+'");background:#1c2636;border:1px solid #080e18}')
            self.clone.setFixedHeight(26)
            self.clone.toggled.connect(self.toggle_clone)
            self.ref=QComboBox()
            self.ref.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            self.ref.setFixedHeight(36)
            self.d.bind(self.prefix+"reference","",lambda:self.ref.currentData() or "",self.load_profiles)
            self.ref.currentIndexChanged.connect(self.d.changed)
            bar=row(self.ref,button("Hồ sơ giọng…",self.manage_profiles))
            bar.layout().setStretch(0,1)
            f.addRow("Hồ sơ giọng",bar)
        lang,voice=QComboBox(),QComboBox()
        for c,title in [(lang,"Ngôn ngữ lời dẫn" if self.review else "Ngôn ngữ lồng tiếng"),(voice,"Giọng mặc định")]:
            c.setAccessibleName(title)
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setFixedHeight(36)
            if c is voice and not local:
                self.more=button("Tải thêm giọng Edge",lambda:self.load_catalog("edge"))
                self.more.setFixedSize(151,36)
                bar=row(voice,self.more)
                bar.layout().setStretch(0,1)
                bar.layout().setSpacing(6)
                f.addRow(title,bar)
            else:f.addRow(title,c)
        self.pickers[local]=(f,tiles,radio,status,lang,voice)
        def choose_language():
            self.data[key+"-language"]=lang.currentData()
            self.refresh()
            self.data[self.voice_key(local)]=voice.currentData() or ""
            self.d.changed()
        def choose_voice():
            self.data[self.voice_key(local)]=voice.currentData() or ""
            self.d.changed()
        lang.activated.connect(choose_language)
        voice.activated.connect(choose_voice)
        if not local:
            cap=self.group((1,1),"Kết nối CapCut TTS")
            self.cap_box=cap.parentWidget()
            self.connection=label("Kết nối trực tiếp tới CapCut với giọng đã chọn.","hint")
            cap.addRow(self.connection)
            self.private=self.d.field(self.prefix+"capcut-private","Dùng URL dịch vụ riêng","0","flag")
            self.url=QLineEdit()
            self.url.setPlaceholderText("http://127.0.0.1:8080")
            self.d.bind(self.prefix+"capcut-url","",lambda:self.url.text().strip(),self.url.setText)
            self.fetch=button("Tải danh sách giọng",lambda:self.load_catalog("capcut"))
            self.address=row(self.url,self.fetch)
            cap.addRow("URL dịch vụ",self.address)
            self.private.toggled.connect(self.refresh)
            self.url.textChanged.connect(self.refresh)
            self.url.textChanged.connect(self.d.changed)

    def load_profiles(self,value):
        from voice_profiles import profiles
        self.ref.blockSignals(True)
        self.ref.clear()
        self.ref.addItem("Chọn hồ sơ giọng clone","")
        for path,name,seconds,_ in profiles():
            self.ref.addItem(f"{name} · {seconds:.1f} giây",str(path))
        if value and self.ref.findData(value)<0 and Path(value).is_file():
            self.ref.addItem(Path(value).name,value)
        self.ref.setCurrentIndex(max(0,self.ref.findData(value)))
        self.ref.blockSignals(False)

    def manage_profiles(self):
        from voice_profiles import VoiceLibrary,QDialog
        dialog=QDialog(self.d)
        dialog.setWindowTitle("Giọng clone · SD Studio")
        dialog.resize(1050,780)
        view=VoiceLibrary(self.d.shell,default=self.d.values.get(self.prefix+"reference",""))
        layout=QVBoxLayout(dialog)
        layout.addWidget(view)
        layout.addWidget(button("Dùng hồ sơ đã chọn",dialog.accept,True))
        accepted=dialog.exec()
        self.load_profiles(str(view.current) if accepted and view.current else self.ref.currentData())
        self.d.changed()
        dialog.deleteLater()

    def toggle_clone(self,on):
        if not self.ready:return
        if on:
            self.previous=(self.data["engine"],self.data["local-engine"])
            local=self.data["local-engine"]
            self.activate(True,local if local in ("vieneu","chatterbox") else "vieneu")
        elif self.previous:
            self.data["engine"],self.data["local-engine"]=self.previous
            self.previous=None
        self.refresh()
        self.d.changed()

    def load_catalog(self,provider):
        if self.worker or self.d.pending:return
        url=self.url.text().strip().rstrip("/") if provider=="capcut" else ""
        if provider=="capcut":
            parsed=QUrl(url)
            if not parsed.isValid() or parsed.scheme() not in ("http","https") or not parsed.host() or parsed.userInfo() or parsed.hasQuery() or parsed.hasFragment():
                self.d.msg.setText("Nhập URL gốc HTTP hoặc HTTPS của dịch vụ CapCut.")
                return
        root=Path(sys.executable).resolve().parents[2] if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]
        if not (root/"editor").is_dir():root=root.parents[1]
        from worker_runtime import worker_python
        python=worker_python(root)
        args=["studio_tts.py","--edge-voices"] if provider=="edge" else ["review_providers.py",url,"--tts-catalog"]
        proc=QProcess(self.d)
        self.worker=proc
        self.d.save.setEnabled(False)
        self.more.setEnabled(False)
        self.fetch.setEnabled(False)
        self.d.msg.setText("Đang tải danh sách giọng "+ONLINE[provider]+"…")
        def complete(*args):
            if self.worker is not proc:return
            self.worker=None
            self.d.save.setEnabled(not self.d.pending)
            self.more.setEnabled(True)
            self.fetch.setEnabled(True)
            items=decode(bytes(proc.readAllStandardOutput()).decode("utf8","replace"),[])
            error=bytes(proc.readAllStandardError()).decode("utf8","replace").strip()
            proc.deleteLater()
            if provider=="capcut" and (not self.private.isChecked() or self.url.text().strip().rstrip("/")!=url):
                self.d.changed()
                return
            if not items or not all(isinstance(v,dict) and all(isinstance(v.get(k),str) and v[k] for k in ("id","name","language")) for v in items):
                self.d.msg.setText(error[:155] or "Không lấy được danh sách giọng. Kiểm tra kết nối và thử lại.")
                return
            self.catalog_loaded(provider,url,items)
            self.d.changed()
            self.d.msg.setText(f"Đã lấy {len(items)} giọng {ONLINE[provider]}.")
        proc.finished.connect(complete)
        proc.errorOccurred.connect(complete)
        proc.start(python,["-B","-X","utf8",str(root/"editor"/args[0]),*args[1:]])
 
    def catalog_loaded(self,provider,url,items):
        if url:self.data["capcut-catalog-url"]=url
        self.data["online-records-"+provider]=json.dumps(items,ensure_ascii=False,separators=(",",":"))
        self.refresh()
        if self.data["online-engine"]==provider:
            lang,voice=self.pickers[False][-2:]
            self.data["online-language"]=lang.currentData() or "vi"
            self.data["online-voice-"+provider]=voice.currentData() or ""

    def cancel_load(self):
        if self.worker:
            proc,self.worker=self.worker,None
            proc.kill()
            proc.deleteLater()
            self.more.setEnabled(True)
            self.fetch.setEnabled(True)

    def voice_key(self,local):
        return "local-voice" if local else "online-voice-"+next(k for k,b in self.pickers[False][1].items() if b.isChecked())

    def activate(self,local,engine=None):
        key="local" if local else "online"
        if local and engine in ("kokoro","piper") and self.clone.isChecked():
            self.previous=None
            self.clone.setChecked(False)
        if engine:self.data[key+"-engine"]=engine
        self.data["engine"]=self.data[key+"-engine"]
        self.refresh()
        lang,voice=self.pickers[local][-2:]
        self.data[key+"-language"]=lang.currentData() or "vi"
        self.data[self.voice_key(local)]=voice.currentData() or ""
        self.d.changed()

    def cast_panel(self):
        f=self.group(4,"LỒNG TIẾNG GIỌNG NAM NỮ")
        self.cast=self.d.field(self.prefix+"cast","Bật lồng tiếng giọng nam nữ","0","flag")
        self.cast.toggled.connect(self.refresh)
        f.addRow(label("Chọn một giọng nam và một giọng nữ. SD Studio phân vai theo lời thoại và giữ giọng ổn định cho từng nhân vật. Câu chưa rõ vai dùng giọng chính.","hint"))
        self.cast_title=label("","section")
        f.addRow(self.cast_title)
        self.roles=[QComboBox(),QComboBox()]
        for c,title in zip(self.roles,["Giọng nam","Giọng nữ"]):
            c.setAccessibleName(title)
            c.activated.connect(self.save_roles)
            f.addRow(title,c)
        self.notice=label("","hint")
        f.addRow(self.notice)

    def save_roles(self):
        pairs=decode(self.data["cast-presets"],{})
        pairs[self.location]=[c.currentData() or "" for c in self.roles]
        self.data["cast-presets"]=json.dumps(pairs,ensure_ascii=False)
        self.d.changed()

    def refresh(self,*args):
        if not self.ready:return
        mode=self.mode.currentData()
        form=self.groups[0][1].layout()
        form.setRowVisible(self.google,mode=="online")
        for name,c,names in self.sources:
            form.setRowVisible(c,mode==name)
            for key,title in names.items():
                p=self.d.providers.get(key,{})
                enabled=key in ("m2m100","google") or p.get("web") or p.get("ready") or key in self.d.orders[name=="local"][0]
                idx=c.findData(key)
                c.model().item(idx).setEnabled(bool(enabled))
                c.setItemText(idx,title+("" if enabled else " · Chưa cấu hình"))
        self.refresh_voices()

    def refresh_voices(self):
        active=self.data["engine"] in ENGINES
        self.source.setCurrentIndex(int(active))
        for local,(f,tiles,radio,status,lang,voice) in self.pickers.items():
            key="local" if local else "online"
            engine=self.data[key+"-engine"]
            if self.data["engine"] in tiles:engine=self.data["engine"]
            if engine not in tiles:engine=next(iter(tiles))
            radio.setChecked(local==active)
            status.setVisible(local==active)
            for k,b in tiles.items():b.setChecked(k==engine)
            url=""
            if local:
                self.local_note.setText("Giọng clone chỉ thay giọng đọc. AI dịch giữ nguyên nguồn đã cấu hình." if self.clone.isChecked() else "Chỉ tạo giọng trên máy. Nguồn AI dịch được chọn độc lập ở Dịch thuật.")
                f.setRowVisible(self.ref.parentWidget(),self.clone.isChecked())
            else:
                self.more.setVisible(engine=="edge")
                self.cap_box.setVisible(self.current==1 and self.sub==1 and engine=="capcut")
                custom=engine=="capcut" and self.private.isChecked()
                self.cap_box.layout().setRowVisible(self.address,custom)
                if custom:url=self.url.text().strip().rstrip("/")
                self.connection.setText("Nhập URL dịch vụ rồi tải danh sách giọng." if custom else "Kết nối trực tiếp tới CapCut với giọng đã chọn.")
            records=voices(self.d,engine,url,self.data)
            if not local and custom:
                if not url:records=[]
                if records:self.connection.setText("Dùng danh sách giọng đã lưu của dịch vụ riêng.")
            lang.clear()
            for item in records:
                code=item.get("language","vi").split("-")[0].lower()
                if lang.findData(code)<0:lang.addItem(LANG.get(code,code),code)
            lang.setCurrentIndex(max(0,lang.findData(self.data[key+"-language"])))
            code=lang.currentData() or "vi"
            voice.clear()
            for item in records:
                if item.get("language","vi").split("-")[0].lower()==code:
                    name=item.get("label") or item["name"]
                    if not local and " · " not in name:name+=" · "+item["language"]
                    voice.addItem(name,item["id"])
            voice.setCurrentIndex(max(0,voice.findData(self.data[self.voice_key(local)])))
            if local:f.setRowVisible(voice,not self.clone.isChecked())
            if local and self.clone.isChecked():
                voice.setEnabled(False)
            else:voice.setEnabled(bool(voice.count()))
            if self.review or local!=active:continue
            self.location=scope(engine,code,url)
            self.cast_title.setText((ENGINES if local else ONLINE)[engine]+" · "+lang.currentText())
            pair=decode(self.data["cast-presets"],{}).get(self.location)
            if not isinstance(pair,list) or len(pair)!=2:pair=DEFAULTS.get((engine,code),("",""))
            for c,role,wanted in zip(self.roles,["male","female"],pair):
                c.clear()
                for item in role_voices(records,engine,code,role):
                    c.addItem(item.get("label") or item["name"],item["id"])
                c.setCurrentIndex(max(0,c.findData(wanted)))
                c.setEnabled(self.cast.isChecked() and c.count()>0)
            self.notice.setText("Giọng được lưu riêng theo nguồn và ngôn ngữ." if all(c.count() for c in self.roles) else "Nguồn này chưa có đủ giọng nam và nữ. Câu thiếu giọng sẽ dùng giọng chính.")
