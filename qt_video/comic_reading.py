"""Continuous reading of the live comic document, with a floating page drawer."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget, QComboBox, QSlider, QFrame, QListWidget
from manga_reader import Strip
import comic_engine as eng


class ComicStrip(Strip):
    def __init__(self,editor):
        super().__init__()
        self.editor=editor
        self.focus_width=1280
        self.fit_page=True

    def wheelEvent(self,event):
        if event.modifiers() & Qt.ControlModifier:
            delta=event.angleDelta().y() or event.pixelDelta().y()
            if delta:self.editor.reading.zoom(10 if delta>0 else -10)
            event.accept()
        else:super().wheelEvent(event)

    def decode(self,k,label):
        e=self.editor
        page=e.data["pages"][k]
        source=e.image(page)
        if source.isNull():return source
        image=eng.render(source,page["regions"],assets=e.assets,page=page)
        return image.scaled(label.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)


class Reading(QWidget):
    def __init__(self,editor):
        super().__init__()
        from studio_workspace import box,label
        self.editor=editor
        layout=box(self,True,(6,4,6,4),4)
        tools=box(spacing=6)
        layout.addLayout(tools)
        tools.addWidget(editor.button("Biên tập","back",lambda:editor.mode(0),96))
        self.drawer=editor.button("Trang","image",lambda:None,80)
        self.drawer.setCheckable(True)
        tools.addWidget(self.drawer)
        self.title=label("")
        tools.addWidget(self.title,1)
        self.fit=QComboBox()
        self.fit.addItems(["Vừa chiều rộng","Vừa trang"])
        self.fit.setCurrentIndex(1)
        self.fit.setFixedSize(120,34)
        self.fit.currentIndexChanged.connect(lambda _:self.zoom(0))
        tools.addWidget(self.fit)
        for name,step in [("−",-10),("+",10)]:
            tools.addWidget(editor.button(name,"",lambda delta=step:self.zoom(delta),32))
        self.strip=ComicStrip(editor)
        layout.addWidget(self.strip,1)
        self.panel=QFrame(self.strip.viewport())
        self.panel.setObjectName("strip")
        self.panel.hide()
        self.drawer.toggled.connect(self.panel.setVisible)
        panel=box(self.panel,True,(6,6,6,6),5)
        header=box(spacing=3)
        header.addWidget(label("Danh sách trang"),1)
        header.addWidget(editor.button("×","",lambda:self.drawer.setChecked(False),32))
        panel.addLayout(header)
        self.pages=QListWidget()
        panel.addWidget(self.pages)
        self.pages.itemClicked.connect(lambda item:self.strip.jump(self.pages.row(item)))
        foot=box(spacing=5)
        layout.addLayout(foot)
        self.position=label("Trang 0 / 0")
        foot.addWidget(self.position)
        self.slider=QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self.strip.jump)
        foot.addWidget(self.slider,1)
        self.strip.moved.connect(self.sync)
        self.last=None

    def zoom(self,delta):
        self.strip.fit_page=self.fit.currentIndex()==1
        self.strip.zoom=max(50,min(200,self.strip.zoom+delta))
        self.strip.reflow()
        self.fit.setToolTip(str(self.strip.zoom)+"%")

    def sync(self,i):
        self.slider.blockSignals(True)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        self.pages.setCurrentRow(i)
        self.position.setText(f"Trang {i+1} / {len(self.strip.paths)}")
        self.panel.setGeometry(8,8,230,max(120,self.strip.viewport().height()-16))
        self.panel.raise_()

    def enter(self):
        e=self.editor
        self.title.setText(e.name.text())
        self.pages.clear()
        self.pages.addItems([f"Trang {i+1:03}" for i in range(e.pages.count())])
        self.slider.blockSignals(True)
        self.slider.setRange(0,e.pages.count()-1)
        self.slider.blockSignals(False)
        n=e.pages.currentRow()
        paths=[e.assets/page["image"] for page in e.data["pages"]]
        anchor=(n,0)
        if self.last and self.last[:3]==(e.path,n,paths[n]):anchor=self.last[3]
        self.strip.load(paths,anchor)

    def leave(self):
        if not self.strip.paths:return
        e=self.editor
        i,frac=self.strip.anchor()
        self.last=(e.path,i,self.strip.paths[i],(i,frac))
        self.drawer.setChecked(False)
        self.strip.timer.stop()
        self.strip.paths=[]
        self.strip.tops=[]
        self.strip.labels=[]
        self.strip.loaded.clear()
        self.strip.takeWidget().deleteLater()
        e.pages.setCurrentRow(i)
