"""Text to speech preferences for the SD Studio voice workbench."""
import json
from pathlib import Path
from PySide6.QtCore import Qt,QSize
from PySide6.QtWidgets import (QComboBox,QGridLayout,QLineEdit,QRadioButton,QSlider,
                               QSizePolicy,QDialog,QVBoxLayout)
from general_settings import button,label,row
from dubbing_settings import Dubbing,VOICE_STYLE,ONLINE,ENGINES,voices,decode

CHATTER=dict(zip("en zh ja ko es fr de it pt ru hi".split(),
    ["English","中文","日本語","한국어","Español","Français","Deutsch","Italiano","Português","Русский","Tiếng Hindi"]))

class SpeechSettings(Dubbing):
    page_index=4
    prefix="tts-"

    def __init__(self,d):
        self.d=d
        d.page=4
        self.ready=False
        self.groups=[]
        self.buttons=[]
        self.panels={}
        self.worker=None
        self.data={}
        self.tab=1
        self.legacy={p["Id"]:p for p in d.state.get("ttsProfiles",[]) if p.get("Id")}
        self.value("engine","capcut")
        if self.data["engine"] in ONLINE:d.values["tts-online-provider"]=self.data["engine"]
        self.value("online-provider","capcut")
        self.value("local-model","vieneu")
        for k in ("catalog-edge","catalog-capcut","capcut-catalog-url","clone-profile"):
            self.value(k,"")
        for k in [*ENGINES,*ONLINE,"capcut-web"]:self.value("voice-"+k,"")
        for i,(name,width) in enumerate([("Cục bộ",77),("Trực tuyến",96),("Tốc độ đọc",96)]):
            b=button(name,lambda j=i:self.select(j))
            b.setCheckable(True)
            b.setStyleSheet("min-height:36px;padding:0 6px")
            b.setFixedSize(width,38)
            self.buttons.append(b)
        bar=row(*self.buttons,None)
        bar.layout().setSpacing(6)
        bar.setFixedHeight(38)
        d.tts_nav.setContentsMargins(0,5,0,0)
        d.tts_nav.addWidget(bar)
        d.layouts[4].setContentsMargins(0,1,9,6)
        d.layouts[4].setSpacing(18)
        self.panel(True)
        self.panel(False)
        f=self.group(1,"Kết nối CapCut TTS")
        self.cap=f.parentWidget()
        self.connection=label("Kết nối trực tiếp tới CapCut với giọng đã chọn.","hint")
        f.addRow(self.connection)
        self.private=d.field("tts-capcut-private","Dùng URL dịch vụ riêng","0","flag")
        self.url=QLineEdit()
        self.url.setPlaceholderText("http://127.0.0.1:8080")
        d.bind("tts-capcut-url","",lambda:self.url.text().strip(),self.url.setText)
        self.fetch=button("Tải danh sách giọng",lambda:self.load_catalog("capcut"))
        self.address=row(self.url,self.fetch)
        f.addRow("URL dịch vụ",self.address)
        self.url.textChanged.connect(self.refresh)
        self.url.textChanged.connect(d.changed)
        self.private.toggled.connect(self.refresh)
        f=self.group(2,"TỐC ĐỘ ĐỌC VĂN BẢN")
        self.speed=QSlider(Qt.Horizontal)
        self.speed.setRange(50,150)
        self.speed.setAccessibleName("Tốc độ đọc TTS")
        self.speed.setStyleSheet("""QSlider::groove:horizontal{background:#28354a;height:4px;border-radius:2px}
          QSlider::sub-page:horizontal{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7062ed,stop:1 #3bc3f1)}
          QSlider::handle:horizontal{background:white;border:2px solid #7968eb;width:13px;margin:-5px 0;border-radius:7px}""")
        self.number("speed",self.speed,100)
        percent=label(str(self.speed.value())+"%")
        percent.setFixedWidth(47)
        self.speed.valueChanged.connect(lambda v:percent.setText(f"{v}%"))
        self.speed.valueChanged.connect(d.changed)
        title=label("Tốc độ đọc TTS")
        title.setFixedWidth(180)
        f.addRow(row(title,self.speed,percent))
        d.finished.connect(self.cancel_load)
        self.ready=True
        self.select(0 if self.local() else 1)

    def local(self):
        return self.data["engine"] in ("local","windows")

    def value(self,key,default):
        self.d.bind(self.prefix+key,default,lambda:self.data[key],lambda v:self.data.update({key:v}))

    def panel(self,local):
        f=self.group(int(not local),"NGÔN NGỮ VÀ GIỌNG ĐỌC")
        f.setContentsMargins(18,26,18,47 if local else 18)
        f.parentWidget().setStyleSheet(VOICE_STYLE)
        f.setHorizontalSpacing(14)
        f.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        radio=QRadioButton("Dùng TTS "+("cục bộ" if local else "trực tuyến"))
        radio.setAutoExclusive(False)
        radio.clicked.connect(lambda:self.activate(local))
        status=label("","smalltag")
        status.setAlignment(Qt.AlignCenter)
        status.setFixedSize(98,25)
        f.addRow(row(radio,None,status))
        tiles={}
        grid=QGridLayout()
        grid.setSpacing(7)
        for i,(key,title) in enumerate((ENGINES if local else ONLINE).items()):
            if key=="kokoro":title+=" · tiếng Anh và Trung"
            b=button(title,lambda k=key:self.activate(local,k))
            b.setCheckable(True)
            b.setIcon(self.d.shell.icon("voice"))
            b.setIconSize(QSize(18,18))
            b.setFixedHeight(42)
            b.setObjectName("voiceProvider")
            grid.addWidget(b,*divmod(i,2))
            tiles[key]=b
        for i in range(2):grid.setColumnStretch(i,1)
        f.addRow(grid)
        if local:
            from PySide6.QtWidgets import QCheckBox
            self.clone=QCheckBox("Dùng giọng clone · tùy chọn")
            if hasattr(self.d.shell,"icons"):
                check=(self.d.shell.icons/"settings/check.svg").as_posix()
                self.clone.setStyleSheet("QCheckBox::indicator:checked{image:url("+check+")}")
            self.d.bind("tts-use-reference","0",lambda:str(int(self.clone.isChecked())),lambda v:self.clone.setChecked(v=="1"))
            self.manage=button("Hồ sơ giọng…",self.open_profiles)
            self.manage.setIcon(self.d.shell.icon("voice"))
            f.addRow(row(self.clone,None,self.manage))
            self.model=QComboBox()
            self.language=QComboBox()
            for k in ("vieneu","chatterbox"):self.model.addItem(ENGINES[k],k)
            self.d.bind("tts-clone-model","vieneu",self.model.currentData,lambda v:self.model.setCurrentIndex(max(0,self.model.findData(v))))
            self.d.bind("tts-clone-language","vi",self.language.currentData,self.fill_languages)
            self.clone_row=row(label("Model clone"),self.model,label("Ngôn ngữ"),self.language)
            self.clone_row.layout().setStretch(1,2)
            self.clone_row.layout().setStretch(3,1)
            f.addRow(self.clone_row)
            self.clone.toggled.connect(self.toggle_clone)
            self.model.activated.connect(self.clone_changed)
            self.language.activated.connect(self.clone_changed)
        combo=QComboBox()
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        combo.setFixedHeight(36)
        combo.setAccessibleName("Giọng mặc định")
        combo.activated.connect(lambda:self.choose(local))
        if local:
            f.addRow("Giọng mặc định",combo)
            self.chatter=self.d.field("tts-chatter-language","Ngôn ngữ Chatterbox","en",CHATTER)
        else:
            self.more=button("Tải thêm giọng Edge",lambda:self.load_catalog("edge"))
            f.addRow("Giọng mặc định",row(combo,self.more))
        self.panels[local]=(radio,status,tiles,combo)

    def select(self,i):
        self.tab=i
        for j,b in enumerate(self.buttons):b.setChecked(i==j)
        for j,w in self.groups:w.setVisible(j==i)
        self.refresh()
        self.d.tts_area.verticalScrollBar().setValue(0)

    def activate(self,local,k=None):
        if local:
            if k:
                self.data["local-model"]=k
                self.clone.setChecked(False)
            self.data["engine"]="local"
        else:
            if k:self.data["online-provider"]=k
            self.data["engine"]=self.data["online-provider"]
        self.refresh()
        self.d.changed()

    def fill_languages(self,wanted):
        self.language.clear()
        options={"vi":"Tiếng Việt","en":"English"} if self.model.currentData()=="vieneu" else CHATTER
        for k,name in options.items():self.language.addItem(name,k)
        self.language.setCurrentIndex(max(0,self.language.findData(wanted)))

    def toggle_clone(self,on):
        if not self.ready:return
        if on:self.activate(True)
        else:
            self.refresh()
            self.d.changed()

    def clone_changed(self):
        self.fill_languages(self.language.currentData())
        self.refresh()
        self.data["clone-profile"]=self.panels[True][-1].currentData() or ""
        self.d.changed()

    def open_profiles(self):
        from voice_profiles import VoiceLibrary
        dlg=QDialog(self.d)
        dlg.setWindowTitle("Hồ sơ giọng · SD Studio")
        dlg.resize(1050,780)
        view=VoiceLibrary(self.d.shell,default=self.data["clone-profile"])
        layout=QVBoxLayout(dlg)
        layout.addWidget(view)
        layout.addWidget(button("Dùng hồ sơ đã chọn",dlg.accept,True))
        if dlg.exec() and view.current:self.data["clone-profile"]=str(view.current)
        dlg.deleteLater()
        self.refresh()
        self.d.changed()

    def engine(self,local):
        if local:return self.data["local-model"]
        k=self.data["online-provider"]
        return "capcut-web" if k=="capcut" and not self.private.isChecked() else k

    def voice_key(self,local):
        return "clone-profile" if local and self.clone.isChecked() else "voice-"+self.engine(local)

    def choose(self,local):
        self.data[self.voice_key(local)]=self.panels[local][-1].currentData() or ""
        self.activate(local)

    def available(self,local):
        k=self.engine(local)
        if local and self.clone.isChecked():
            from voice_profiles import profiles
            result=[("","Chọn hồ sơ giọng clone")]
            result.extend((v["Id"],v["Name"]) for v in self.legacy.values() if v["Model"]==self.model.currentData() and v["Language"]==self.language.currentData())
            result.extend((str(p),name) for p,name,_,_ in profiles())
            return result
        if local:
            records=self.d.state.get("ttsChoices",{}).get(k,[])
            if k not in ENGINES:return [("","Giọng hệ thống đã lưu")]
            if not records:records=[(v["id"],v["name"]) for v in voices(self.d,k,"",{}) if v["id"]]
            return ([("","Tự chọn theo model")] if k=="vieneu" else [])+records
        if k=="capcut-web":
            return [(v["id"],v["label"]) for v in voices(self.d,"capcut","",{})]
        if k=="google":return [("google:"+code,"Google · "+title) for code,title in [("vi","Tiếng Việt"),("en","Tiếng Anh"),("zh","Tiếng Trung")]]
        if k=="capcut" and self.url.text().strip().rstrip("/")!=self.data["capcut-catalog-url"]:return []
        records=decode(self.data.get("catalog-"+k),[])
        if not records and k=="edge":return [("vi-VN-HoaiMyNeural","Hoài My · vi-VN"),("vi-VN-NamMinhNeural","Nam Minh · vi-VN")]
        return records

    def catalog_loaded(self,provider,url,items):
        if url:self.data["capcut-catalog-url"]=url
        records=[[v["id"],v.get("label") or v["name"]+" · "+v["language"]] for v in items]
        self.data["catalog-"+provider]=json.dumps(records,ensure_ascii=False)
        self.refresh()
        if self.engine(False)==provider:self.choose(False)

    def badges(self,dirty):
        for local,(radio,status,tiles,combo) in self.panels.items():
            active=self.local()==local
            status.setVisible(active or dirty)
            status.setText(("Chờ áp dụng" if active else "Chưa lưu") if dirty else "Đang áp dụng")
            status.setStyleSheet("background:#292313;color:#ffca56;border:1px solid #805d18;border-radius:8px" if dirty else "background:#123029;color:#64e6bf;border:1px solid #22735b;border-radius:8px")

    def refresh(self,*_):
        if not self.ready:return
        clone=self.clone.isChecked()
        self.clone_row.setVisible(clone)
        self.manage.setVisible(clone)
        self.chatter.setEnabled(not clone and self.engine(True)=="chatterbox")
        self.more.setVisible(self.engine(False)=="edge")
        self.cap.setVisible(self.tab==1 and self.data["online-provider"]=="capcut")
        self.cap.layout().setRowVisible(self.address,self.private.isChecked())
        self.connection.setText("Nhập URL dịch vụ rồi tải danh sách giọng." if self.private.isChecked() else "Kết nối trực tiếp tới CapCut với giọng đã chọn.")
        for local,(radio,status,tiles,combo) in self.panels.items():
            radio.setChecked(self.local()==local)
            for k,b in tiles.items():
                b.setChecked(k==self.data["local-model" if local else "online-provider"] and not (local and clone))
            combo.clear()
            for key,name in self.available(local):combo.addItem(name,key)
            if not combo.count():combo.addItem("Tải danh sách giọng CapCut","")
            selected=self.data.get(self.voice_key(local),"")
            idx=combo.findData(selected)
            if idx<0 and selected:idx=combo.findText(selected)
            combo.setCurrentIndex(max(0,idx))
        self.badges(any(k.startswith("tts-") for k in self.d.diff()))

    def validate(self):
        if self.local() and self.clone.isChecked():
            key=self.panels[True][-1].currentData()
            audio=self.legacy.get(key,{}).get("Audio",key)
            if not audio or not Path(audio).is_file():return "Chọn hồ sơ giọng còn mẫu âm thanh trong thư viện."
        if not self.local() and self.engine(False)=="capcut" and not self.panels[False][-1].currentData():
            return "Tải danh sách giọng từ dịch vụ CapCut trước khi lưu."
        return ""
