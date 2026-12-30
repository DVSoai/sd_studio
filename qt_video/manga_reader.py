"""Continuous manga reader. Keep a small band decoded and anchor on page + fraction."""
from bisect import bisect_right
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSize, Signal
from PySide6.QtGui import QImageReader, QIcon, QPixmap, QShortcut, QKeySequence
from PySide6.QtWidgets import (QScrollArea, QLabel, QWidget, QListWidget, QComboBox,
                               QFrame, QMenu, QSlider, QAbstractItemView, QSizePolicy)
import manga_library as lib


def image_reader(path):
    r=QImageReader(str(path))
    r.setAutoTransform(True)
    return r


class Strip(QScrollArea):
    moved=Signal(int)

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setMinimumSize(120,120)
        self.zoom=100
        self.fit_page=False
        self.labels=[]
        self.loaded=set()
        self.tops=[]
        self.paths=[]
        self.laying_out=False
        self.verticalScrollBar().valueChanged.connect(self.refresh)
        self.timer=QTimer(self,singleShot=True,interval=35)
        self.timer.timeout.connect(self.reflow)

    def load(self,paths,anchor):
        self.timer.stop()
        self.laying_out=True
        self.paths=paths
        self.sizes=[image_reader(path).size() for path in paths]
        self.body=QWidget()
        self.labels=[]
        self.loaded.clear()
        for _ in paths:
            label=QLabel(self.body)
            label.setAlignment(Qt.AlignCenter)
            self.labels.append(label)
        self.setWidget(self.body)
        self.laying_out=False
        self.reflow(anchor)

    def anchor(self):
        if not self.tops:return (0,0)
        y=self.verticalScrollBar().value()
        i=max(0,bisect_right(self.tops,y)-1)
        return i,min(1,(y-self.tops[i])/max(1,self.labels[i].height()))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.paths and not self.laying_out:
            self.timer.start()

    def reflow(self,anchor=None):
        if not self.paths:return
        i,frac=anchor or self.anchor()
        self.laying_out=True
        width=min(getattr(self,"focus_width",2800),max(120,self.viewport().width()-28))
        height=max(100,self.viewport().height()-24)
        self.tops=[]
        top=0
        for k in self.loaded:
            self.labels[k].clear()
        self.loaded.clear()
        maxw=0
        for label,size in zip(self.labels,self.sizes):
            ratio=size.width()/size.height() if size.isValid() and size.height()>0 and size.width()>0 else .70
            w=min(width,round(height*ratio)) if self.fit_page else width
            w=max(100,min(2800,round(w*self.zoom/100)))
            h=max(1,min(100000,round(w/ratio)))
            label.resize(w,h)
            self.tops.append(top)
            top+=h+4
            maxw=max(maxw,w)
        pad=max(0,self.viewport().height()-self.labels[-1].height()) if self.labels else 0
        self.body.resize(maxw,max(1,top-4+pad))
        for label,y in zip(self.labels,self.tops):
            label.move((maxw-label.width())//2,y)
            label.show()
        self.laying_out=False
        self.jump(i,frac)
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().maximum()//2)

    def jump(self,i,frac=0):
        if not self.tops:return
        i=max(0,min(i,len(self.tops)-1))
        y=self.tops[i]+round(max(0,min(1,frac))*self.labels[i].height())
        self.verticalScrollBar().setValue(y)
        self.refresh()

    def decode(self,k,label):
        reader=image_reader(self.paths[k])
        if reader.size().isValid():
            reader.setScaledSize(label.size())
        return reader.read()

    def refresh(self,*_):
        if self.laying_out or not self.tops:return
        i,_=self.anchor()
        bottom=self.verticalScrollBar().value()+self.viewport().height()
        visible=set(range(max(0,i-2),min(len(self.paths),bisect_right(self.tops,bottom)+2)))
        for k in self.loaded-visible:
            self.labels[k].clear()
        for k in visible-self.loaded:
            label=self.labels[k]
            image=self.decode(k,label)
            if image.isNull():
                label.setText(f"Không đọc được trang {k+1}.")
            else:
                label.setPixmap(QPixmap.fromImage(image))
        self.loaded=visible
        self.moved.emit(i)


class Reader:
    def __init__(self,page):
        from manga_page import layout,label,entry
        self.page=page
        self.folder=None
        self.origin=2
        self.force_side=None
        self.thumbs_loaded=set()
        col=page.panel()
        self.widget=col.parentWidget()
        page.read_title=label("","title")
        page.read_title.setStyleSheet("font: bold 19px 'Segoe UI'")
        page.read_title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        col.addWidget(page.read_title)
        bar=layout(gap=5)
        col.addLayout(bar)
        def tool(text,icon,callback,width=0):
            b=page.btn(text,icon,callback)
            b.setFixedHeight(32)
            if width:b.setFixedWidth(width)
            bar.addWidget(b)
            return b
        tool("Thoát đọc","back",self.exit)
        self.drawer=tool("","library",self.toggle_side,34)
        self.drawer.setToolTip("Danh sách chương")
        tool("","previous",lambda:self.change(-1),44).setToolTip("Chương trước")
        self.combo=QComboBox()
        self.combo.setFixedHeight(32)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.activated.connect(self.select)
        bar.addWidget(self.combo,1)
        tool("","next",lambda:self.change(1),44).setToolTip("Chương sau")
        self.fit=QComboBox()
        self.fit.addItems(["Vừa chiều rộng","Vừa trang"])
        self.fit.setFixedSize(126,32)
        self.fit.currentIndexChanged.connect(lambda _:self.zoom(0))
        bar.addWidget(self.fit)
        tool("−","",lambda:self.zoom(-10),28)
        self.scale=label("100%")
        bar.addWidget(self.scale)
        tool("+","",lambda:self.zoom(10),28)
        tools=tool("Công cụ","transcript",None)
        menu=QMenu(tools)
        tools.setMenu(menu)
        tools.setStyleSheet("QPushButton::menu-indicator{width:0;image:none}")
        main=layout(gap=10)
        col.addLayout(main,1)
        self.side=QFrame()
        self.side.setObjectName("panel")
        self.side.setFixedWidth(270)
        main.addWidget(self.side)
        side=layout(self.side,True,9,6)
        side.addWidget(label("DANH SÁCH CHƯƠNG","title"))
        self.search=entry("Tìm chương…")
        side.addWidget(self.search)
        self.list=QListWidget()
        self.list.setStyleSheet("QListWidget{border:1px solid #283449;background:#0e121b} QListWidget::item{padding:9px;color:#eef3ff} QListWidget::item:selected{background:#242f52;border-radius:7px}")
        self.search.textChanged.connect(self.filter)
        self.list.itemClicked.connect(lambda item:self.select(self.list.row(item)))
        side.addWidget(self.list,1)
        self.canvas=page.canvas=Strip()
        self.canvas.moved.connect(self.update)
        main.addWidget(self.canvas,1)
        self.thumbs=QListWidget()
        self.thumbs.setIconSize(QSize(60,86))
        self.thumbs.setFixedWidth(92)
        self.thumbs.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.thumbs.itemClicked.connect(lambda it:self.canvas.jump(self.thumbs.row(it)))
        self.thumbs.hide()
        main.addWidget(self.thumbs)
        self.thumb_btn=page.btn("","image",self.toggle_thumbs)
        self.thumb_btn.setParent(self.canvas.viewport())
        self.thumb_btn.setFixedSize(34,34)
        self.thumb_btn.setToolTip("Ảnh nhỏ các trang")
        menu.addAction("Thông tin truyện",self.details)
        for text,icon,fn in [("Lưu vị trí đọc","save",self.remember),("Tải chương","download",self.transfer),
                             ("Dịch chương","translate",lambda:page.host.comic.import_chapter(self.folder))]:
            menu.addAction(text,fn)
            side.addWidget(page.btn(text,icon,fn))
        menu.addAction("Xuất chương thành CBZ",lambda:page.export_chapter(self.folder))
        menu.addAction("Mở thư mục tải",page.open_folder)
        menu.addAction("Ảnh nhỏ các trang",self.toggle_thumbs)
        menu.addAction("Dừng tải",page.stop.set)
        foot=layout(gap=6)
        col.addLayout(foot)
        page.position=label("Trang 0 / 0")
        foot.addWidget(page.position)
        self.slider=QSlider(Qt.Horizontal)
        self.slider.setAccessibleName("Vị trí trang đang đọc")
        self.slider.valueChanged.connect(self.canvas.jump)
        foot.addWidget(self.slider,1)
        for n,text in [(-1,"Chương trước"),(1,"Chương sau")]:
            b=page.btn(text,"",lambda n=n:self.change(n))
            b.setFixedHeight(26)
            foot.addWidget(b)
        foot.addWidget(label("Đã lưu ngoại tuyến","muted"))
        shortcut=QShortcut(QKeySequence("Esc"),self.widget)
        shortcut.activated.connect(self.exit)
        self.save_timer=QTimer(self.widget,singleShot=True,interval=350)
        self.save_timer.timeout.connect(self.save)

    def responsive(self):
        narrow=self.widget.width()<1020
        self.drawer.setVisible(narrow or self.force_side is not None)
        self.side.setVisible(not narrow if self.force_side is None else self.force_side)
        self.side.setFixedWidth(min(270,max(180,self.widget.width()//4)))

    def toggle_side(self):
        self.force_side=self.side.isHidden()
        self.responsive()

    def toggle_thumbs(self):
        self.thumbs.setVisible(self.thumbs.isHidden())
        self.update(self.page.index)

    def zoom(self,delta):
        self.canvas.zoom=max(50,min(200,self.canvas.zoom+delta))
        self.canvas.fit_page=bool(self.fit.currentIndex())
        self.scale.setText(str(self.canvas.zoom)+"%")
        self.canvas.reflow()

    def filter(self,q):
        for i in range(self.list.count()):
            item=self.list.item(i)
            item.setHidden(q.strip().casefold() not in item.text().casefold())

    def select(self,i):
        if 0<=i<len(self.chapters):
            path,data=self.chapters[i]
            if path!=self.folder:
                self.open(path)

    def change(self,n):
        self.select(self.combo.currentIndex()+n)

    def transfer(self):
        if self.data.get("chapter",{}).get("url"):
            self.page.info.setText("Các chương đã chọn đã tải đầy đủ trong Thư viện.")
        else:
            self.page.info.setText("Chương đã lưu trên máy.")

    def details(self):
        from PySide6.QtWidgets import QMessageBox
        b=self.data["book"]
        QMessageBox.information(self.widget,b["title"],"\n".join(filter(None,[
            b.get("author"),b.get("provider"),b.get("description"),self.data["chapter"]["title"]])))

    def exit(self):
        self.save()
        if self.origin==1 and hasattr(self.page,"book") and lib.book_key(self.page.book)==lib.book_key(self.data["book"]):
            self.page.show_panel(1)
        else:
            self.page.library(lib.book_key(self.data["book"]))
            for i in range(self.page.books.count()):
                if self.page.books.item(i).data(Qt.UserRole)==str(self.folder):
                    self.page.books.setCurrentRow(i)
                    break

    def remember(self):
        self.save()
        self.page.info.setText("Đã lưu vị trí đọc trên máy.")

    def save(self):
        if not self.folder or not self.canvas.tops:return
        page=self.page
        i,f=self.canvas.anchor()
        page.settings.setValue(page.key,i)
        page.settings.setValue(page.key+"/fraction",f)
        page.settings.setValue("last",str(self.folder))

    def update(self,i):
        page=self.page
        page.index=i
        page.sheet=self.canvas.labels[i]
        page.position.setText(f"Trang {i+1} / {len(page.pages)}")
        self.thumb_btn.move(max(0,self.canvas.viewport().width()-42),8)
        self.thumb_btn.raise_()
        self.slider.blockSignals(True)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        self.thumbs.setCurrentRow(i)
        if not self.thumbs.isHidden():
            near=set(range(max(i-3,0),min(len(page.pages),i+5)))
            for k in self.thumbs_loaded-near:
                self.thumbs.item(k).setIcon(QIcon())
            for k in near-self.thumbs_loaded:
                r=image_reader(page.pages[k])
                if r.size().isValid():
                    r.setScaledSize(r.size().scaled(QSize(60,86),Qt.KeepAspectRatio))
                self.thumbs.item(k).setIcon(QIcon(QPixmap.fromImage(r.read())))
            self.thumbs_loaded=near
        if page.stack.currentIndex()==3:
            self.save_timer.start()

    def open(self,folder):
        p=self.page
        root=lib.owner(p.roots(),folder)
        data=lib.record(folder) if root else {}
        paths=lib.files(folder,data)
        if not lib.complete(data,len(paths)):
            p.info.setText("Chương chưa tải đầy đủ. Hãy tải tiếp để đọc.")
            return
        self.save()
        self.folder,self.data=folder,data
        if p.stack.currentIndex()!=3:self.origin=p.stack.currentIndex()
        key=lib.book_key(data["book"])
        records=[(f,d) for f,d in lib.inventory(p.roots()) if lib.book_key(d["book"])==key
                 and lib.complete(d,len(lib.files(f,d)))]
        if not any(f==folder for f,d in records):records.append((folder,data))
        self.chapters=sorted(records,key=lambda x:lib.natural(x[1]["chapter"]["title"]))
        self.search.clear()
        self.list.clear()
        self.combo.clear()
        for path,record in self.chapters:
            title=record["chapter"]["title"]
            self.combo.addItem(title)
            self.list.addItem(title)
            if path==folder:
                self.combo.setCurrentIndex(self.combo.count()-1)
                self.list.setCurrentRow(self.list.count()-1)
        self.thumbs.clear()
        self.thumbs_loaded.clear()
        for n in range(len(paths)):
            self.thumbs.addItem(str(n+1))
            self.thumbs.item(n).setSizeHint(QSize(76,90))
        self.slider.blockSignals(True)
        self.slider.setRange(0,len(paths)-1)
        self.slider.blockSignals(False)
        p.read_title.setText(data["book"]["title"]+" · "+data["chapter"]["title"])
        from hashlib import sha256
        p.key="reader/"+sha256(str(folder.resolve()).casefold().encode()).hexdigest()
        old=p.settings.value("position/"+folder.relative_to(root).as_posix(),
                            p.settings.value("position/"+folder.name,0,int),int)
        anchor=(p.settings.value(p.key,old,int),p.settings.value(p.key+"/fraction",0.,float))
        p.pages=paths
        p.show_panel(3)
        self.responsive()
        self.canvas.load(paths,anchor)
        self.save()
        p.info.setText(f"Đang đọc {len(paths)} trang · cuộn dọc để đọc liên tục.")
