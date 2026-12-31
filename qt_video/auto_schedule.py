"""Schedule inspector for Auto. Only change the selected block's configuration."""
from datetime import datetime
from PySide6.QtCore import QDateTime, QTime, Qt
from PySide6.QtWidgets import (QCalendarWidget, QCheckBox, QComboBox, QDateTimeEdit,
    QHeaderView, QSpinBox, QTableWidget, QTableWidgetItem, QTimeEdit, QAbstractItemView)
from subtitle_page import badge, row


def configure(page,layout,n,update):
    options=n["options"]
    enabled=QCheckBox("Bật lịch chạy",checked=options.get("enabled",True))
    layout.addWidget(enabled)
    enabled.toggled.connect(lambda value:update("enabled",value))
    badge(layout,"Kiểu lịch")
    modes=QComboBox()
    for name,key in (("Theo chu kỳ","interval"),("Mỗi ngày","daily"),("Ngày trong tuần","weekly"),
                     ("Ngày/giờ tùy chọn","dates")):
        modes.addItem(name,key)
    modes.setCurrentIndex(modes.findData(options.get("Mode","daily")))
    layout.addWidget(modes)
    def switch():
        update("Mode",modes.currentData())
        page.inspect(n)
    modes.currentIndexChanged.connect(switch)
    mode=modes.currentData()
    if mode=="interval":
        badge(layout,"Lặp lại mỗi")
        line=row(layout,5)
        count=QSpinBox(minimum=1,maximum=999999,value=options.get("Minutes",1))
        line.addWidget(count)
        units=QComboBox()
        for text,key in (("Giây","seconds"),("Phút","minutes"),("Giờ","hours"),("Ngày","days")):
            units.addItem(text,key)
        units.setCurrentIndex(units.findData(options.get("unit","days")))
        line.addWidget(units)
        count.valueChanged.connect(lambda v:update("Minutes",v))
        units.currentIndexChanged.connect(lambda:update("unit",units.currentData()))
        badge(layout,"Bắt đầu từ")
        start=QDateTime.fromString(options.get("start_at",""),Qt.ISODate)
        editor=QDateTimeEdit(start if start.isValid() else QDateTime.currentDateTime())
        editor.setDisplayFormat("dd/MM/yyyy HH:mm:ss")
        editor.setCalendarPopup(True)
        layout.addWidget(editor)
        editor.dateTimeChanged.connect(lambda dt:update("start_at",dt.toString("yyyy-MM-ddTHH:mm:ss")))
    elif mode in ("weekly","daily"):
        if mode=="weekly":
            badge(layout,"Ngày chạy")
            for j,name in enumerate(("T2","T3","T4","T5","T6","T7","CN")):
                if j%4==0:line=row(layout,4)
                mask=1<<((j+1)%7)
                day=QCheckBox(name,checked=bool(options.get("Days",127)&mask))
                line.addWidget(day)
                day.toggled.connect(lambda checked,m=mask:update("Days",options.get("Days",127)|m if checked else options.get("Days",127)&~m))
        badge(layout,"Giờ chạy")
        time=QTimeEdit(QTime(0,0).addSecs(60*options.get("MinuteOfDay",540)))
        time.setDisplayFormat("HH:mm")
        layout.addWidget(time)
        time.timeChanged.connect(lambda t:update("MinuteOfDay",t.hour()*60+t.minute()))
    else:
        badge(layout,"Chọn ngày chạy")
        calendar=QCalendarWidget()
        calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        calendar.setFixedHeight(185)
        calendar.setHorizontalHeaderFormat(QCalendarWidget.NoHorizontalHeader)
        from PySide6.QtCore import QLocale
        from PySide6.QtGui import QTextCharFormat,QColor
        calendar.setLocale(QLocale(QLocale.Vietnamese,QLocale.Vietnam))
        calendar.setFirstDayOfWeek(Qt.Monday)
        header=QTextCharFormat()
        header.setBackground(QColor("#233047"))
        header.setForeground(QColor("#cbdafa"))
        calendar.setHeaderTextFormat(header)
        weekend=QTextCharFormat()
        weekend.setForeground(QColor("#f89caa"))
        for day in (Qt.Saturday,Qt.Sunday):calendar.setWeekdayTextFormat(day,weekend)
        calendar.setStyleSheet("""
            QCalendarWidget QWidget{background:#151c2b;color:#d9e5ff}
            QCalendarWidget QWidget#qt_calendar_navigationbar{background:#202c44}
            QCalendarWidget QToolButton{padding:1px;font-size:11px;background:#202c44}
            QCalendarWidget QToolButton:hover{background:#33436a}
            QCalendarWidget QAbstractItemView{background:#101826;color:#e8eeff;
                selection-background-color:#535dcc;selection-color:white;font-size:11px}
            QCalendarWidget QAbstractItemView:disabled{color:#73839e}
        """)
        calendar.setMinimumWidth(0)
        from PySide6.QtWidgets import QSizePolicy
        calendar.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        headers=row(layout,0)
        for day in ("T2","T3","T4","T5","T6","T7","CN"):
            label=badge(headers,day)
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet("background:#233047;color:#cbdafa;font-size:11px;padding:1px")
        layout.addWidget(calendar)
        line=row(layout)
        time=QTimeEdit(QTime(9,0))
        time.setDisplayFormat("HH:mm")
        line.addWidget(time)
        def add():
            stamp=calendar.selectedDate().toString("yyyy-MM-dd")+" "+time.time().toString("HH:mm")
            update("runs",sorted(set(options.get("runs",[]))|{stamp}))
            refresh()
        page.btn(line,"Thêm mốc",add,"add")
        badge(layout,"Bảng lịch chạy")
        table=QTableWidget(0,3)
        table.setHorizontalHeaderLabels(["Ngày","Giờ","Trạng thái"])
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        table.setFixedHeight(175)
        layout.addWidget(table)
        def refresh():
            runs=options.get("runs",[])
            table.setRowCount(len(runs))
            for i,value in enumerate(runs):
                dt=datetime.fromisoformat(value)
                for j,text in enumerate((dt.strftime("%d/%m/%Y"),dt.strftime("%H:%M"),
                                         "Đã chạy" if value in options.get("completed_runs",[]) else "Chờ chạy")):
                    cell=QTableWidgetItem(text)
                    cell.setToolTip(text)
                    table.setItem(i,j,cell)
        def remove():
            ids={index.row() for index in table.selectionModel().selectedRows()}
            update("runs",[v for i,v in enumerate(options.get("runs",[])) if i not in ids])
            refresh()
        refresh()
        page.btn(layout,"Xóa mốc đã chọn",remove,"delete")
        badge(layout,"Các mốc ngày/giờ không đều được giữ trong bảng cho tới khi xóa.").setWordWrap(True)
    badge(layout,"Cần bật Lịch tự động ở thanh trên. Lịch chỉ chạy khi ứng dụng đang mở.").setWordWrap(True)
