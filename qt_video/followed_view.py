"""Followed series. Refresh one record at a time without blocking catalogue navigation."""
import time
import shiboken6
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QPixmap,QPainter,QPainterPath,QLinearGradient,QColor
from PySide6.QtNetwork import QNetworkRequest
from PySide6.QtWidgets import (QDialog,QWidget,QLabel,QPushButton,QLineEdit,QComboBox,QHBoxLayout,
    QVBoxLayout,QGridLayout,QScrollArea,QMessageBox,QMenu,QCheckBox)
from video_sources import SERIES
from video_page import STYLE,action_icon


class Poster(QLabel):
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip=QPainterPath()
        clip.addRoundedRect(self.rect().toRectF(),11,11)
        p.setClipPath(clip)
        p.fillRect(self.rect(),QColor("#1b253c"))
        pm=self.pixmap()
        if pm and not pm.isNull():
            p.drawPixmap((self.width()-pm.width())//2,(self.height()-pm.height())//2,pm)
        g=QLinearGradient(0,200,0,295)
        g.setColorAt(0,QColor(0,0,0,0))
        g.setColorAt(1,QColor(0,0,0,205))
        p.fillRect(self.rect(),g)
        p.end()


class Watchlist(QDialog):
    def __init__(self,page):
        super().__init__(page,Qt.Dialog|Qt.FramelessWindowHint)
        self.page=page
        self.setWindowTitle("Theo dõi phim")
        self.setStyleSheet(STYLE+"""
        QDialog,QScrollArea,QWidget#cards {background:#101321;border:1px solid #27334b;border-radius:12px}
        QScrollArea,QWidget#cards{border:none}
        QPushButton,QLineEdit,QComboBox{background:#1c2538;border:1px solid #364567;border-radius:8px;padding:6px}
        QPushButton:hover,QLineEdit:focus{border-color:#8786ff}
        QPushButton#danger{background:#381c2a;border-color:#7f394c;color:#ffbec9}
        QLabel,QWidget#tile{background:transparent}
        """)
        screen=self.screen().availableGeometry()
        self.resize(min(1220,screen.width()-28),min(740,screen.height()-32))
        self.tiles=[]
        self.selecting=False
        self.queue=[]
        self.errors=0
        self.closed=False
        self.timer=QTimer(self,interval=600000)
        self.timer.timeout.connect(self.periodic)
        self.timer.setSingleShot(True)
        self.finished.connect(self.stop)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(20,16,20,14)
        layout.setSpacing(12)
        def row():
            bar=QHBoxLayout()
            bar.setSpacing(8)
            layout.addLayout(bar)
            return bar
        def button(bar,title,fn,w,h=38):
            b=QPushButton(title)
            b.setFixedSize(w,h)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            bar.addWidget(b)
            return b
        top=row()
        title=QLabel("Theo dõi phim")
        title.setStyleSheet("font-size:20px;font-weight:700")
        top.addWidget(title,1)
        self.counter=QLabel()
        top.addWidget(self.counter)
        button(top,"×",self.reject,32,29).setAccessibleName("Đóng hộp thoại Theo dõi phim")
        bar=row()
        self.finder=QLineEdit(placeholderText="Tìm tên phim…")
        self.finder.setFixedHeight(34)
        self.finder.textChanged.connect(self.render)
        bar.addWidget(self.finder,1)
        self.source=QComboBox()
        self.order=QComboBox()
        for field,w,items in [(self.source,146,["Tất cả nguồn",*SERIES]),(self.order,100,["Mới nhất","Tên A–Z"])]:
            field.addItems(items)
            field.setFixedSize(w,38)
            bar.addWidget(field)
            field.currentIndexChanged.connect(self.render)
        self.select=button(bar,"Chọn xóa",self.toggle,92)
        self.remove=button(bar,"Xóa tất cả",self.remove_selected,100)
        self.remove.setObjectName("danger")
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        cards=QWidget()
        cards.setObjectName("cards")
        self.grid=QGridLayout(cards)
        self.grid.setContentsMargins(0,0,0,0)
        self.grid.setSpacing(13)
        self.grid.setAlignment(Qt.AlignLeft|Qt.AlignTop)
        self.scroll.setWidget(cards)
        layout.addWidget(self.scroll,1)
        self.empty=QLabel("Đang đọc danh sách…")
        self.grid.addWidget(self.empty,0,0)
        foot=row()
        self.summary=QLabel()
        foot.addWidget(self.summary,1)
        button(foot,"Thông báo tập mới",lambda:page.request(dict(action="follow-updates"),self.updates),146,32)
        self.retry=button(foot,"Đồng bộ lại",self.periodic,111,32)
        self.retry.hide()
        self.status=QLabel()
        self.status.setStyleSheet("color:#edc077")
        foot.addWidget(self.status)
        button(foot,"Đóng",self.reject,126,40)
        QTimer.singleShot(0,self,lambda:self.ask(dict(action="follow-list"),self.loaded))

    def updates(self,result):
        if not self.closed and shiboken6.isValid(self):
            self.accept()
            self.page.show_updates(result)

    def periodic(self):
        if not self.closed and self.isVisible() and not self.selecting:
            self.retry.hide()
            self.timer.stop()
            self.queue=list(self.tiles)
            self.errors=0
            self.next_sync()
        elif not self.closed:self.timer.start()

    def stop(self,*args):
        self.timer.stop()
        self.closed=True
        self.queue.clear()

    def ask(self,payload,fn):
        def done(result):
            if not self.closed and shiboken6.isValid(self):fn(result)
        self.page.request(payload,done)

    def loaded(self,result):
        if not result.get("ok"):
            self.empty.setText(result.get("error","Không đọc được danh sách."))
            return
        for entry in result["series"]:
            self.add(entry)
        self.queue=list(self.tiles)
        self.render()
        self.next_sync()

    def add(self,e):
        tile=QWidget(self.scroll.widget())
        tile.setObjectName("tile")
        tile.entry=e
        tile.setFixedSize(221,354)
        self.tiles.append(tile)
        poster=Poster(tile)
        poster.setGeometry(0,0,221,295)
        poster.setToolTip(e["title"])
        url=QUrl(e.get("cover") or "")
        if url.scheme() in ("http","https"):
            reply=self.page.network.get(QNetworkRequest(url))
            def ready():
                if shiboken6.isValid(poster):
                    pm=QPixmap()
                    if pm.loadFromData(reply.readAll()):poster.setPixmap(pm.scaled(221,295,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation))
                reply.deleteLater()
            reply.finished.connect(ready)
        logo=QLabel(tile)
        logo.setGeometry(7,7,24,24)
        logo.setToolTip(e["source"])
        if e["source"] in self.page.sources:logo.setPixmap(self.page.sources[e["source"]].icon().pixmap(22,22))
        def badge(x,y,w):
            label=QLabel(tile)
            label.setGeometry(x,y,w,22)
            label.setStyleSheet("background:rgba(11,19,33,210);border-radius:6px;color:white")
            label.setAlignment(Qt.AlignCenter)
            return label
        tile.count=badge(109,7,70)
        tile.score=badge(7,267,53)
        tile.state=badge(110,267,105)
        tile.heart=QPushButton("♥",tile)
        tile.heart.setGeometry(183,6,32,26)
        tile.heart.setStyleSheet("padding:0;background:#191e34;color:#ff9bbe;font-size:17px")
        tile.heart.setAccessibleName("Bỏ theo dõi · "+e["title"])
        tile.heart.clicked.connect(lambda:self.drop([tile]))
        tile.tick=QCheckBox(tile)
        tile.tick.setGeometry(184,5,30,30)
        tile.tick.hide()
        label=QLabel(tile)
        label.setTextFormat(Qt.PlainText)
        label.setGeometry(2,307,181,46)
        label.setWordWrap(True)
        label.setToolTip(e["title"])
        label.setText(e["title"] if len(e["title"])<43 else e["title"][:41]+"…")
        label.setStyleSheet("font-weight:600")
        tile.open=QPushButton(action_icon("download"),"",tile)
        tile.open.setGeometry(190,318,30,24)
        tile.open.setStyleSheet("padding:0")
        tile.open.setAccessibleName("Chọn tập · "+e["title"])
        tile.open.clicked.connect(lambda:self.choose(tile))
        poster.mouseReleaseEvent=lambda ev:tile.tick.toggle() if self.selecting else self.choose(tile)
        self.update_tile(tile)

    def update_tile(self,tile):
        e=tile.entry
        tile.count.setText(f"{e['episodes']} tập")
        tile.score.setText("★ "+str(e.get("score") or "—"))
        tile.state.setText(e.get("completion") or e["source"])
        if e.get("completion"):tile.state.setStyleSheet("background:#12483e;color:#acffde;border-radius:6px")
        tile.open.setToolTip("Chọn tập" if not e.get("related") else "Chọn phần và tập")

        if getattr(tile,"strip",None):
            tile.strip.hide()
            tile.strip.deleteLater()
            tile.strip=None
        if e.get("part") and e.get("related"):
            entries=sorted([e,*e["related"]],key=lambda x:x["part"])
            tile.score.move(7,224)
            tile.state.move(110,224)
            bar=tile.strip=QWidget(tile)
            bar.setGeometry(6,251,209,36)
            bar.setObjectName("seasonStrip")
            bar.setStyleSheet("#seasonStrip{background:#0e1422;border:1px solid #334058;border-radius:8px}"
                              "QPushButton{padding:0;border-radius:5px;background:#192032;color:white}"
                              "QPushButton:checked{background:#332918;color:#ffd168;border:1px solid #a68640}"
                              "QPushButton:hover{border:1px solid #889aff}")
            row=QHBoxLayout(bar)
            row.setContentsMargins(5,4,5,4)
            row.setSpacing(4)
            def button(label,width,handler):
                b=QPushButton(label,bar)
                b.setAutoDefault(False)
                b.setFixedSize(width,22)
                b.clicked.connect(handler)
                row.addWidget(b)
                return b
            buttons=[]
            def scroll(start):
                for i,b in enumerate(buttons):
                    b.setVisible(start<=i<start+3)
                bar.start=start
                left.setEnabled(start>0)
                right.setEnabled(start+3<len(entries))
            if len(entries)>4:
                left=button("‹",23,lambda:scroll(bar.start-1))
            for entry in entries:
                b=button(f"P{entry['part']}",43,lambda checked=False,x=entry:self.open_part(x))
                b.setToolTip(entry["title"])
                b.setCheckable(True)
                b.setChecked(entry is e)
                buttons.append(b)
            if len(entries)>4:
                right=button("›",23,lambda:scroll(bar.start+1))
                scroll(min(entries.index(e),len(entries)-3))
            else:row.addStretch()
            bar.setEnabled(not self.selecting)
            bar.show()

    def open_part(self,entry):
        self.accept()
        self.page.show_episodes(entry,refresh=True)

    def choose(self,tile):
        e=tile.entry
        if e.get("related"):
            menu=QMenu(self)
            entries=[e,*e["related"]]
            if e.get("part"):
                entries.sort(key=lambda x:x.get("part",0))
            for entry in entries:
                prefix=f"Phần {entry['part']} · " if e.get("part") and entry.get("part") else ""
                action=menu.addAction(prefix+entry["title"])
                action.setData(entry)
            action=menu.exec(tile.open.mapToGlobal(tile.open.rect().bottomLeft()))
            if not action:return
            e=action.data()
        self.accept()
        self.page.show_episodes(e,refresh=True)

    def next_sync(self):
        if self.closed:return
        if not self.queue:
            self.timer.start()
            self.retry.setVisible(bool(self.errors))
            self.status.setText(f"{self.errors} phim chưa đồng bộ" if self.errors else "Đã đồng bộ")
            self.summary.setText(f"{len(self.tiles)} phim · Cập nhật "+time.strftime("%d/%m/%Y · %H:%M"))
            return
        tile=self.queue.pop(0)
        self.status.setText(f"Đang đồng bộ · {len(self.tiles)-len(self.queue)}/{len(self.tiles)}")
        def synced(result):
            if tile in self.tiles:
                if result.get("ok"):
                    tile.entry.update(result)
                    self.update_tile(tile)
                else:
                    self.errors+=1
                    tile.state.setToolTip(result.get("error",""))
            QTimer.singleShot(250,self,self.next_sync)
        self.ask(dict(action="follow-refresh",source=tile.entry["source"],id=tile.entry["id"],discover=True),synced)

    def toggle(self):
        self.selecting=not self.selecting
        self.select.setText("Hủy" if self.selecting else "Chọn xóa")
        self.remove.setText("Xóa đã chọn" if self.selecting else "Xóa tất cả")
        for t in self.tiles:
            t.tick.setChecked(False)
            t.tick.setVisible(self.selecting)
            t.heart.setVisible(not self.selecting)
            t.open.setEnabled(not self.selecting)
            if getattr(t,"strip",None):t.strip.setEnabled(not self.selecting)

    def remove_selected(self):
        self.drop([t for t in self.tiles if not t.isHidden() and (not self.selecting or t.tick.isChecked())])

    def drop(self,chosen):
        if not chosen:return
        if QMessageBox.question(self,"Theo dõi phim",f"Bỏ theo dõi {len(chosen)} phim?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        def done(result):
            if not result.get("ok"):return QMessageBox.warning(self,"Theo dõi phim",result.get("error",""))
            for t in chosen:
                if t not in self.tiles:continue
                if t in self.queue:self.queue.remove(t)
                self.tiles.remove(t)
                if t.entry["source"]==self.page.source:self.page.favorite_ids.discard(t.entry["id"])
                t.hide()
                t.deleteLater()
            if self.selecting:self.toggle()
            self.render()
            self.page.refresh_cards()
            self.summary.setText(f"{len(self.tiles)} phim")
        self.ask(dict(action="follow-remove",items=[dict(source=t.entry["source"],id=t.entry["id"]) for t in chosen]),done)

    def render(self,*args):
        while self.grid.count():self.grid.takeAt(0)
        query=self.finder.text().strip().casefold()
        matches=[]
        for t in self.tiles:
            e=t.entry
            visible=(not self.source.currentIndex() or self.source.currentText()==e["source"]) and query in (e["title"]+" "+(e.get("original") or "")).casefold()
            t.setVisible(visible)
            if visible:matches.append(t)
        matches.sort(key=lambda t:t.entry["title"].casefold() if self.order.currentIndex() else -int(t.entry.get("followed") or 0))
        self.counter.setText(f"{len(matches)} phim")
        self.empty.setVisible(not matches)
        if not matches:
            self.empty.setText("Không tìm thấy phim phù hợp." if self.tiles else "Bạn chưa theo dõi phim nào.")
            self.grid.addWidget(self.empty,0,0)
        columns=max(1,(self.scroll.viewport().width()+13)//234)
        for i,t in enumerate(matches):self.grid.addWidget(t,i//columns,i%columns)
