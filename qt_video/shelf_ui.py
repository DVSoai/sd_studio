"""Library hub and responsive video cards. All file operations belong to Library."""
from PySide6.QtCore import Qt, QItemSelectionModel, QRectF, QSize, QProcess, QTimer, QSignalBlocker
from PySide6.QtGui import (QPainter, QPainterPath, QLinearGradient, QColor,
                           QImageReader, QPixmap, QFontMetrics)
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QFrame, QHeaderView,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu, QPushButton, QScrollArea, QSizePolicy,
    QStyledItemDelegate, QStyle, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)
from video_page import action_icon
from video_merge import shelf_icon

STYLE = """
QDialog#hub {background:#0e131d}
QWidget#shelf, QWidget#shelf QWidget {color:#e6ecf7;font:13px "Segoe UI"}
#shelf QLabel {background:transparent;border:0}
#shelf #top, #shelf #footer {background:#131a28;border-bottom:1px solid #263144}
#shelf #footer {border:0;border-top:1px solid #263144}
#shelf #media, #shelf #tools, #shelf #side, #shelf #preview, #shelf #sidePane, #shelf #previewPane {background:#121926;border:0}
#shelf #tools {border-bottom:1px solid #242f41}
#shelf #side {border-right:1px solid #253044}
#shelf #preview {border-left:1px solid #253044}
#shelf #center {background:#0e131d}
#shelf #pill, #shelf #art {background:#0b1019;border:1px solid #263249;border-radius:10px}
#shelf #panel {background:#121926;border:1px solid #263249;border-radius:12px}
#shelf #title {font-size:21px;font-weight:700;color:white}
#shelf #emblem {background:#202849;border:1px solid #485280;border-radius:9px}
#shelf #summary {color:#a9b6ca;background:#1b2434;border:1px solid #2a364b;border-radius:8px;padding:3px 12px;font-size:12px}
#shelf #strong, #shelf #meta {font-weight:600;color:#f2f6ff}
#shelf #muted {color:#98a7bd}
#shelf #head {font-weight:700;color:#718098;padding-left:9px}
#shelf #detail {color:#c0cbff;background:#1a2239;border:1px solid #343c5e;border-radius:7px;padding:4px 12px}
#shelf QPushButton, #shelf QComboBox, #shelf QLineEdit {background:#222e43;color:#e9effa;border:1px solid #394b66;border-radius:8px;padding:0 10px}
#shelf QComboBox {background:#192334;border-radius:3px}
#shelf QLineEdit {background:#0b1019;border-color:#28364d;border-radius:10px}
#shelf QLineEdit:focus {border-color:#706bff}
#shelf #flat, #shelf #tab, #shelf #filter {background:transparent;border:1px solid transparent;color:#cbd5e1}
#shelf #tab {padding:0 6px}
#shelf #flat {font-weight:600;color:#aab6ca}
#shelf #filter {text-align:left}
#shelf #filter:checked {background:#22274b;color:white;border-color:#4d5880;font-weight:600}
#shelf #count {color:#b7c4d9;background:rgba(123,142,173,36);border-radius:8px;font-size:11px}
#shelf #minor {background:#1b2434;border-color:#303d51}
#shelf #danger {background:#401b2d;border-color:#99485b}
#shelf #primary, #shelf #flat:checked, #shelf #tab:checked {color:white;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6669ef,stop:1 #5046e5);border-color:#8685ff;font-weight:600}
#shelf QPushButton:hover, #shelf #filter:hover, #shelf #flat:hover, #shelf #tab:hover, #shelf #minor:hover {background:#303d57;border-color:#566c92}
#shelf #primary:hover {background:#7272f8}
#shelf QPushButton:disabled,#shelf #primary:disabled, #shelf #danger:disabled {color:#8593a8;background:#1a2334;border-color:#344157}
#shelf #artPlay {background:rgba(8,14,28,190);border:2px solid #a4b1dc;border-radius:28px;padding:0}
#shelf #artPlay:hover {background:#5451df}
#shelf #cards, #shelf #episodes {background:transparent;border:0;outline:0}
#shelf #episodes::item {background:#191f2d;border-radius:7px;padding-left:12px;height:42px;margin-bottom:4px}
#shelf #episodes::item:hover,#shelf #episodes::item:selected {background:#262d50}
#shelf QScrollBar:vertical {background:transparent;width:6px;margin:1px}
#shelf QScrollBar::handle:vertical {background:#34435d;min-height:26px}
#shelf QScrollBar::add-line:vertical,#shelf QScrollBar::sub-line:vertical {height:0}
#shelf QScrollBar::add-page:vertical,#shelf QScrollBar::sub-page:vertical {background:none}
#shelf QTreeWidget {background:#0e141f;alternate-background-color:#131b2a;border:0;outline:0}
#shelf QTreeWidget::item {height:40px;padding:0 6px}
#shelf QTreeWidget::item:selected {background:#23294d;color:white}
#shelf QHeaderView::section {background:#172031;color:#a5b4cc;border:0;padding:8px 10px;font-weight:600}
"""
ICONS = ('video', 'audio', 'image', 'cc')


def icon(name, size=16):
    if name in ('audio','image','refresh','search','open','delete','add','download','editor-filters'):
        return action_icon(name)
    return shelf_icon(name,size)


def amount(size):
    for unit in ('B','KB','MB','GB','TB'):
        if size < 1024 or unit=='TB':
            return f'{size} B' if unit=='B' else f'{size:.1f} {unit}'
        size/=1024


def details(rows, series=False):
    r=rows[0]
    source=r['source']
    if r['section']==2:
        source='Fast Edit' if ' - Fast Edit' in r['path'].stem else 'Video đã xuất'
    elif source=='Video khác':
        source='Tệp cục bộ'
    tag=(f"{len(rows)} tập" if series else
         f"{r['source_count']} tập" if r.get('source_count') else
         'Đã xử lý' if r['done'] else 'Video gốc')
    return source,amount(sum(x['size'] for x in rows)),tag


def cover(p,rect,pix,radius):
    clip=QPainterPath()
    clip.addRoundedRect(rect,radius,radius)
    p.setClipPath(clip,Qt.IntersectClip)
    p.fillRect(rect,QColor('#1c2639'))
    if pix and not pix.isNull():
        scale=max(rect.width()/pix.width(),rect.height()/pix.height())
        w,h=rect.width()/scale,rect.height()/scale
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(rect,pix,QRectF((pix.width()-w)/2,(pix.height()-h)/2,w,h))


class Artwork(QLabel):
    def paintEvent(self,event):
        if self.pixmap().isNull():
            return super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            cover(p,QRectF(self.rect()),self.pixmap(),11)


class Cards(QListWidget):
    def __init__(self,hub):
        super().__init__()
        self.hub=hub
        self.setMouseTracking(True)
        self.setObjectName('cards')
        self.setSelectionMode(QAbstractItemView.MultiSelection)
        self.setResizeMode(QListWidget.Adjust)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setItemDelegate(CardPainter(self))

    def fit(self):
        width=max(120,self.viewport().width())
        cell=max(120,(width-24)//max(1,width//188))
        font=self.font()
        font.setBold(True)
        height=round((cell-12)/.69)+2*QFontMetrics(font).lineSpacing()+17
        size=QSize(cell,height) if self.hub.grid else QSize(width,92)
        if self.gridSize()!=size:
            self.setGridSize(size)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()

    def mouseDoubleClickEvent(self,event):
        item=self.itemAt(event.position().toPoint())
        if item and event.button()==Qt.LeftButton:
            self.setCurrentItem(item,QItemSelectionModel.NoUpdate)
            self.hub.enter()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self,event):
        item=self.itemAt(event.position().toPoint())
        if item and event.button()==Qt.LeftButton:
            series=item.data(Qt.UserRole+2)
            self.setCurrentItem(item,QItemSelectionModel.NoUpdate)
            if action_rect(self.visualItemRect(item),self.hub.grid).contains(event.position()):
                self.hub.enter()
                return
            if series and not (self.hub.picker or self.hub.mode in ('delete','project')):
                return
        super().mousePressEvent(event)


def action_rect(rect,grid):
    if grid:
        return QRectF(rect.center().x()-50,rect.y()+rect.height()/2-16,100,32)
    return QRectF(rect.right()-119,rect.top()+30,100,32)


class CardPainter(QStyledItemDelegate):
    def sizeHint(self,opt,index):
        return self.parent().gridSize()

    def paint(self,p,opt,index):
        view=self.parent()
        view.hub.load_cover(index)
        rows=index.data(Qt.UserRole)
        if not rows:return
        series=index.data(Qt.UserRole+2)
        selected=bool(opt.state & QStyle.State_Selected)
        hover=bool(opt.state & QStyle.State_MouseOver)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        f=opt.font
        f.setBold(True)
        p.setFont(f)
        r=QRectF(opt.rect)
        if view.hub.grid:
            rect=r.adjusted(6,3,-6,0)
            rect.setHeight(round(rect.width()/.69))
        else:
            rect=QRectF(r.x()+5,r.y()+5,112,82)
            p.setBrush(QColor('#242c4d' if selected else '#151b26'))
            p.setPen(QColor('#2a3345'))
            p.drawRoundedRect(r.adjusted(1,2,-6,-2),10,10)
        icon=index.data(Qt.DecorationRole)
        p.save()
        cover(p,rect,icon.pixmap(560,320) if icon else None,11 if view.hub.grid else 7)
        source,size,tag=details(rows,series)
        if view.hub.grid:
            gradient=QLinearGradient(rect.bottomLeft(),rect.topLeft())
            gradient.setColorAt(0,QColor(0,0,0,211))
            gradient.setColorAt(.36,QColor(0,0,0,0))
            p.fillRect(rect,gradient)
            p.setPen(Qt.white)
            p.drawText(rect.adjusted(9,0,-6,-8),Qt.AlignBottom|Qt.AlignLeft,tag)
        p.restore()
        p.setPen(Qt.white)
        if view.hub.grid:
            title=QRectF(rect.left()+1,rect.bottom()+7,rect.width()-2,2*p.fontMetrics().lineSpacing()+1)
            fm=p.fontMetrics()
            text=index.data()
            if fm.horizontalAdvance(text)>title.width():
                n=fm.elidedText(text,Qt.ElideRight,int(title.width())).removesuffix('…')
                cut=n.rfind(' ')
                if cut>len(n)//2:n=n[:cut]
                text=n+'\n'+fm.elidedText(text[len(n):].strip(),Qt.ElideRight,int(title.width()))
            p.drawText(title,Qt.AlignTop|Qt.AlignLeft,text)
        else:
            area=r.adjusted(130,8,-130,-8)
            p.drawText(area,Qt.AlignTop|Qt.AlignLeft,p.fontMetrics().elidedText(index.data(),Qt.ElideRight,max(1,int(area.width()))))
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor('#a6b2c6'))
            p.drawText(area.adjusted(0,0,0,-8),Qt.AlignBottom|Qt.AlignLeft,' · '.join((source,size,tag)))
        partial=index.data(Qt.UserRole+1)
        if selected or partial or view.hub.mode or view.hub.picker:
            box=QRectF(rect.right()-28,rect.y()+8,20,20)
            p.setBrush(QColor('#6565ef' if selected or partial else '#151c32'))
            p.setPen(QColor('#b7bdff'))
            p.drawRoundedRect(box,5,5)
            if selected or partial:p.drawText(box,Qt.AlignCenter,'✓' if selected else '−')
        if hover:
            box=action_rect(opt.rect,view.hub.grid)
            p.setPen(QColor('#a4b3ff'))
            p.setBrush(QColor('#554de5'))
            p.drawRoundedRect(box,7,7)
            p.setPen(Qt.white)
            p.drawText(box,Qt.AlignCenter,('Chọn tập' if view.hub.mode else 'Mở bộ') if series else 'Phát video')
        p.restore()


def row(parent,name='',vertical=False,pad=(0,0,0,0),gap=0,height=0,stretch=0):
    w=QFrame()
    w.setObjectName(name)
    if height:w.setFixedHeight(height)
    parent.addWidget(w,stretch)
    layout=(QVBoxLayout if vertical else QHBoxLayout)(w)
    layout.setContentsMargins(*pad)
    layout.setSpacing(gap)
    return layout


def label(parent,text='',name='strong',h=0):
    w=QLabel(text)
    w.setObjectName(name)
    w.setTextFormat(Qt.PlainText)
    if h:w.setFixedHeight(h)
    parent.addWidget(w)
    return w


def btn(parent,text,fn,name='',style='',width=0,height=36):
    b=QPushButton(text)
    b.setObjectName(style)
    b.setAutoDefault(False)
    b.setFixedHeight(height)
    if width:b.setFixedWidth(width)
    if name:b.setIcon(icon(name))
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda:fn())
    parent.addWidget(b)
    return b


def search(parent):
    s=QLineEdit()
    s.setFixedHeight(36)
    s.addAction(icon('search'),QLineEdit.LeadingPosition)
    s.setClearButtonEnabled(True)
    parent.addWidget(s,1)
    return s


def scroll(parent,name):
    w=QScrollArea()
    w.setObjectName(name)
    w.setWidgetResizable(True)
    w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    inner=QWidget()
    inner.setObjectName(name+'Pane')
    w.setWidget(inner)
    parent.addWidget(w)
    return w,QVBoxLayout(inner)


def build(h,labels,kinds,platforms,folder):
    h.setObjectName('hub')
    h.setStyleSheet(STYLE)
    root=QVBoxLayout(h)
    root.setContentsMargins(0,0,0,0)
    main=row(root,'shelf',True)
    bar=row(main,'top',pad=(16,8,16,8),gap=10,height=60)
    emblem=label(bar,'','emblem',36)
    emblem.setFixedWidth(36)
    emblem.setAlignment(Qt.AlignCenter)
    emblem.setPixmap(icon('folder',20).pixmap(20,20))
    label(bar,'Kho','title')
    h.summary=label(bar,'','summary',26)
    bar.addStretch()
    h.pick_btn=btn(bar,'Dự án từ tệp…',h.pick,'file','minor',128,34)
    btn(bar,'Thư mục',folder,'folder','minor',96,34)
    for name,title,fn in [('refresh','Làm mới Kho',h.reload),('close','Đóng Kho',h.reject)]:
        b=btn(bar,'',fn,name,'minor',36,34)
        b.setToolTip(title)
        b.setAccessibleName(title)
    nav=row(main,'media',pad=(6,7,6,7),gap=10,height=50)
    h.kind=QComboBox(h)
    h.kind.addItems(labels)
    h.kind.setCurrentIndex(kinds[0])
    h.kind.hide()
    h.media_tabs=QButtonGroup(h)
    for i,t in enumerate(labels):
        b=btn(nav,t,lambda i=i:h.kind.setCurrentIndex(i),ICONS[i],'flat',[102,128,93,111][i])
        b.setCheckable(True)
        h.media_tabs.addButton(b,i)
        b.setChecked(i==kinds[0])
        b.setVisible(not h.picker or i in kinds)
    nav.addStretch()
    video=row(main,'videos',True,stretch=1)
    h.video=video.parentWidget()
    nav=row(video,'tools',pad=(14,10,14,10),gap=8,height=56)
    pill=row(nav,'pill',pad=(3,2,3,2),gap=3)
    h.section=0
    h.tabs=[]
    for i,(t,key,w) in enumerate([('Tải về','download',85),('Đã ghép','merge',101),('Đã xuất','upload',98)]):
        b=btn(pill,t,lambda i=i:h.change('section',i),key,'tab',w,32)
        b.setCheckable(True)
        h.tabs.append(b)
    h.search=search(nav)
    h.search.setPlaceholderText('Tìm video, bộ phim hoặc nền tảng…')
    h.sort=QComboBox()
    h.sort.setFixedSize(144,34)
    h.sort.setAccessibleName('Sắp xếp video')
    h.sort.addItems(['Mới nhất','Cũ nhất','Tên A → Z','Dung lượng'])
    nav.addWidget(h.sort)
    pill=row(nav,'pill',pad=(3,2,3,2),gap=2)
    h.views=[]
    for key,name in [('grid','Dạng lưới'),('list','Dạng danh sách')]:
        b=btn(pill,'',lambda key=key:h.change('grid',key=='grid'),key,'tab',34,32)
        b.setCheckable(True)
        b.setToolTip(name)
        b.setAccessibleName(name)
        h.views.append(b)
    body=row(video,stretch=1)
    h.sidebar,side=scroll(body,'side')
    side.setContentsMargins(10,11,10,10)
    side.setSpacing(3)
    h.filters=[]
    h.sources=[]
    h.filter=0
    h.source=''
    for caption,items,controls in [('BỘ SƯU TẬP',['Tất cả','Chưa xử lý','Đã xử lý','Video gốc'],h.filters),
                                    ('NỀN TẢNG',platforms,h.sources)]:
        if controls is h.sources:
            div=label(side,'','divider',3)
            div.setStyleSheet('QLabel#divider{background:#243044;margin:0 6px}')
        label(side,caption,'head',29)
        for i,t in enumerate(items):
            if controls is h.filters:
                key=['folder','clock','check','camera'][i]
                fn=lambda i=i:h.change('filter',i)
            else:
                key='folder'
                fn=lambda t=t:h.change('source','' if h.source==t else t)
            b=btn(side,t,fn,key,'filter')
            b.setCheckable(True)
            b.setIconSize(QSize(15,15))
            b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
            l=QHBoxLayout(b)
            l.setContentsMargins(0,0,8,0)
            l.addStretch()
            b.counter=label(l,'','count',18)
            b.counter.setMinimumWidth(34)
            b.counter.setAlignment(Qt.AlignCenter)
            b.counter.setAttribute(Qt.WA_TransparentForMouseEvents)
            controls.append(b)
    side.addStretch()
    center=row(body,'center',True,(14,8,10,8),5,stretch=1)
    top=row(center,gap=6,height=29)
    h.back=btn(top,'Quay lại',lambda:h.change('series',None),'left','minor',94,28)
    h.headline=label(top)
    h.headline.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    top.setStretchFactor(h.headline,1)
    h.count=label(top,'','muted')
    h.details=btn(top,'Xem trước',lambda:h.right.setVisible(h.details.isChecked()),'video','minor',105,28)
    h.details.setCheckable(True)
    h.list=Cards(h)
    h.list.setContextMenuPolicy(Qt.CustomContextMenu)
    h.list.customContextMenuRequested.connect(h.menu)
    h.requested=set()
    center.addWidget(h.list,1)
    empty=row(center,'empty',True,gap=12,stretch=1)
    h.empty_page=empty.parentWidget()
    empty.addStretch()
    for attr,style in [('empty_title','title'),('empty_hint','muted')]:
        w=label(empty,'',style)
        w.setAlignment(Qt.AlignCenter)
        w.setWordWrap(True)
        setattr(h,attr,w)
    h.empty=btn(empty,'',h.reset_or_discover,'download','primary',234)
    empty.setAlignment(h.empty,Qt.AlignHCenter)
    empty.addStretch()
    h.shown=label(center,'','muted',23)
    h.right,right=scroll(body,'preview')
    right.setContentsMargins(14,12,14,12)
    right.setSpacing(10)
    label(right,'Xem trước','strong',20)
    h.image=Artwork()
    h.image.setObjectName('art')
    h.image.setAlignment(Qt.AlignCenter)
    h.image.setFixedHeight(200)
    h.image.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    right.addWidget(h.image)
    h.overlay=btn(QHBoxLayout(h.image),'',h.play,'video','artPlay',56,56)
    h.overlay.setAccessibleName('Phát video (Mở trình phát)')
    h.overlay.setIconSize(QSize(24,24))
    h.info=label(right)
    h.info.setWordWrap(True)
    h.info.setMinimumHeight(18)
    h.info.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    h.detail=label(right,'','detail',30)
    h.detail.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    controls=row(right,gap=8)
    h.play_btn=btn(controls,'Phát video',h.play,'video','primary')
    controls.setStretchFactor(h.play_btn,1)
    h.folder_btn=btn(controls,'Thư mục',h.folder,'folder','',102)
    h.episode_title=label(right,'Các tập trong bộ')
    h.episodes=QListWidget()
    h.episodes.setObjectName('episodes')
    h.episodes.setIconSize(QSize(22,22))
    right.addWidget(h.episodes)
    h.expand=btn(right,'Xem tất cả các tập',h.enter,'right','minor',height=34)
    right.addStretch()
    foot=row(video,'footer',pad=(16,12,16,12),gap=8,height=64)
    h.status=label(foot)
    h.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    foot.setStretchFactor(h.status,1)
    h.cancel_mode=btn(foot,'Bỏ chọn',lambda:h.set_mode(''))
    h.all_btn=btn(foot,'Chọn tất cả',h.toggle_visible)
    h.range=QLineEdit(placeholderText='1-5')
    h.range.setFixedSize(74,34)
    foot.addWidget(h.range)
    h.interval=btn(foot,'Chọn khoảng',h.select_range)
    h.mergebtn=btn(foot,'Ghép tập',lambda:h.operation('merge'),'merge')
    if h.picker:
        h.mergebtn.hide()
        btn(foot,'Chọn',h.accept,'add','primary')
    else:
        h.deletebtn=btn(foot,'Xóa',lambda:h.operation('delete'),'delete','danger')
        h.projectbtn=btn(foot,'Tạo dự án',lambda:h.operation('project'),'add','primary')
        for b,w in [(h.deletebtn,78),(h.projectbtn,118),(h.mergebtn,104)]:b.setMinimumWidth(w)
    btn(foot,'Đóng',h.reject,width=61)
    h.files=Files(h,main)
    h.compact=None
    fit(h)
    h.empty_page.hide()
    h.list.setToolTip('Chuột phải để xem thao tác với video')
    h.pick_btn.setToolTip('Tạo dự án từ tệp. Chuột phải để mở ghép ảo hoặc thêm vào kho.')
    h.pick_btn.setContextMenuPolicy(Qt.CustomContextMenu)
    h.pick_btn.customContextMenuRequested.connect(lambda pos:h.file_menu(h.pick_btn.mapToGlobal(pos)))
    h.kind.currentIndexChanged.connect(h.reload)
    h.list.itemSelectionChanged.connect(h.track_selection)
    h.search.textChanged.connect(h.render)
    h.sort.currentIndexChanged.connect(h.render)
    h.list.itemSelectionChanged.connect(h.preview)
    h.list.currentItemChanged.connect(h.preview)
    h.episodes.itemClicked.connect(lambda item:h.play(item.data(Qt.UserRole)))


def fit(h):
    w=h.width()
    compact=w<1060
    h.pick_btn.setText('Từ tệp…' if compact else 'Dự án từ tệp…')
    h.pick_btn.setFixedWidth(98 if compact else 128)
    h.sidebar.setFixedWidth(212 if w>=1360 else 184)
    h.right.setFixedWidth(240 if compact else 290 if w<1360 else 330)
    if compact!=h.compact:
        h.details.setVisible(compact)
        h.right.setVisible(not compact)
        h.details.setChecked(not compact)
        h.compact=compact
    h.folder_btn.setText('' if compact else 'Thư mục')
    h.folder_btn.setToolTip('Thư mục')
    h.folder_btn.setFixedWidth(40 if compact else 102)
    h.list.fit()


class Files:
    """Non-video collections use a table, with the image inspector only on the image tab."""
    def __init__(self,hub,layout):
        self.hub=hub
        l=row(layout,'files',True,(22,25,22,16),12,stretch=1)
        self.page=l.parentWidget()
        self.page.hide()
        area=row(l,gap=12,stretch=1)
        files=row(area,'panel',True,(10,10,10,10),8,stretch=6)
        self.query=search(files)
        self.query.textChanged.connect(hub.render)
        self.tree=t=QTreeWidget()
        t.setRootIsDecorated(False)
        t.setAlternatingRowColors(True)
        t.setUniformRowHeights(True)
        t.setHeaderLabels(['Tên tệp','Thư mục','Dung lượng'])
        t.header().setStretchLastSection(False)
        for i in (0,1):t.header().setSectionResizeMode(i,QHeaderView.Stretch)
        t.header().setSectionResizeMode(2,QHeaderView.Fixed)
        t.setColumnWidth(2,100)
        t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.currentItemChanged.connect(self.preview)
        t.itemDoubleClicked.connect(lambda *_:self.open())
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self.menu)
        files.addWidget(t,1)
        self.empty=label(files,'','muted')
        self.empty.setAlignment(Qt.AlignCenter)
        files.setStretchFactor(self.empty,1)
        right=row(area,'panel',True,(12,12,12,12),8,stretch=5)
        self.inspector=right.parentWidget()
        label(right,'Xem trước','muted')
        self.art=label(right,'','art')
        self.art.setAlignment(Qt.AlignCenter)
        self.art.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        right.setStretchFactor(self.art,1)
        self.title=label(right)
        self.title.setWordWrap(True)
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.meta=label(right,'','muted')
        self.edit=btn(right,'Chỉnh sửa ảnh',self.edit_image,'editor-filters','primary')
        footer=row(l,'panel',pad=(12,9,12,9),gap=6,height=54)
        self.status=label(footer)
        footer.addStretch()
        btn(footer,'Thêm vào kho',hub.add,'add')
        self.folder=btn(footer,'Mở thư mục',lambda:self.open(True),'open')
        btn(footer,'Đóng',hub.reject)
        self.timer=QTimer(self.art,interval=75,singleShot=True)
        self.timer.timeout.connect(self.preview)

    def render(self,k,rows):
        t=self.tree
        old=t.currentItem()
        path=old.data(0,Qt.UserRole) if old else None
        query=self.query.text().strip().casefold()
        self.query.setPlaceholderText('Tìm trong kho '+self.hub.kind.itemText(k).lower()+'…')
        self.inspector.setVisible(k==2)
        t.setColumnHidden(1,k==2)
        selected=None
        with QSignalBlocker(t):
            t.clear()
            symbol=icon(ICONS[k])
            for r in sorted(rows,key=lambda r:-r['time']):
                p=r['path']
                if query not in str(p).casefold():continue
                it=QTreeWidgetItem(t,[p.stem,str(p.parent),amount(r['size'])])
                it.setData(0,Qt.UserRole,p)
                it.setIcon(0,symbol)
                it.setToolTip(0,str(p))
                it.setTextAlignment(2,Qt.AlignRight|Qt.AlignVCenter)
                if p==path:selected=it
            t.setCurrentItem(selected or t.topLevelItem(0))
        self.empty.setText('Không tìm thấy tệp phù hợp.' if query else 'Kho này chưa có tệp.')
        self.empty.setVisible(not t.topLevelItemCount())
        t.setVisible(bool(t.topLevelItemCount()))
        self.folder.setEnabled(bool(t.currentItem()))
        self.status.setText(f'{len(rows)} tệp trong kho')
        self.hub.summary.setText(f"{len(rows)} tệp · {amount(sum(r['size'] for r in rows))}")
        self.preview()
        if k==2:self.timer.start()

    def preview(self):
        if self.hub.kind.currentIndex()!=2:return
        self.art.clear()
        it=self.tree.currentItem()
        self.edit.setEnabled(bool(it))
        self.title.clear()
        self.meta.clear()
        if not it:return
        path=it.data(0,Qt.UserRole)
        self.title.setText(path.stem)
        self.meta.setText(path.suffix[1:].upper()+' · '+it.text(2))
        reader=QImageReader(str(path))
        reader.setAutoTransform(True)
        size=reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(max(1,self.art.width()-32),max(1,self.art.height()-32),Qt.KeepAspectRatio))
        image=reader.read()
        if image.isNull():self.art.setText('Không đọc được ảnh.')
        else:self.art.setPixmap(QPixmap.fromImage(image))

    def open(self,folder=False):
        if it:=self.tree.currentItem():
            p=it.data(0,Qt.UserRole)
            self.hub.open_path(p.parent if folder else p)

    def edit_image(self):
        if it:=self.tree.currentItem():
            if not QProcess.startDetached('mspaint.exe',[str(it.data(0,Qt.UserRole))]):
                self.status.setText('Không mở được trình sửa ảnh.')

    def menu(self,pos):
        if not self.tree.itemAt(pos):return
        paths={it.data(0,Qt.UserRole) for it in self.tree.selectedItems()}
        menu=QMenu(self.tree)
        menu.addAction('Mở tệp',lambda:self.open())
        menu.addAction('Mở thư mục',lambda:self.open(True))
        menu.addAction('Tạo dự án',lambda:self.hub.create(list(paths)))
        def remove():
            self.hub.selection=paths
            try:self.hub.remove()
            finally:self.hub.selection=set()
        menu.addAction('Xóa…',remove)
        menu.exec(self.tree.viewport().mapToGlobal(pos))
        menu.deleteLater()
