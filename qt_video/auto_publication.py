"""Publishing inspector. Secret input stays outside undo, save and template data."""
from pathlib import Path
from PySide6.QtCore import Qt,QDateTime
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication,QLabel,QDialog,QVBoxLayout,QTabWidget,QTextBrowser,QComboBox,
    QCheckBox,QLineEdit,QPlainTextEdit,QMessageBox,QDoubleSpinBox,QDateTimeEdit,QFileDialog)
from subtitle_page import row,badge
from auto_dialogs import helper

HELP={
"Bắt đầu":"""Chọn một video từ đĩa hoặc Kho và nối với khối đăng. Dùng {filename} để lấy tên tệp. Chạy thử trước khi bật Đăng thật.

Khi cần ghép nhiều video, nối Lưu video vào Kho → Lấy kết quả vừa lưu → khối đăng. Khối này chỉ nhận kết quả đã lưu thành công của đúng mục đang chạy.

Mỗi lượt đăng thật cần xác nhận đích và quyền xem. Không đăng từ lịch tự động. Không đưa mã truy cập vào ô mô tả hoặc mẫu quy trình.""",
"YouTube":"""Tạo OAuth Client loại Desktop và bật YouTube Data API. Nhập Client ID và Client Secret, kết nối tài khoản rồi chọn đúng kênh trong trình duyệt. Lặp lại để thêm kênh. Quyền truy cập được lưu trong kho thông tin đăng nhập của hệ điều hành.

Chọn kênh, tiêu đề, mô tả, thẻ và khai báo đối tượng. Để phát hành sau, chọn Riêng tư và thời điểm tương lai theo giờ máy. Bìa JPG hoặc PNG tối đa 2 MB. Chờ YouTube xử lý video rồi mới gắn bìa.

Nếu gián đoạn, mở Lịch sử và tiếp tục đúng lượt. Không tạo lượt mới khi chưa kiểm tra kênh.""",
"TikTok":"""Dùng tài khoản có quyền Direct Post. Mỗi lượt chọn một video MP4, MOV hoặc WebM. Nhập access token khi chạy. Quyền xem phải có trong danh sách tài khoản cho phép. Thiết lập bình luận, Duet, Stitch và khai báo nội dung thương mại, AI trước khi đăng.

Chọn thời điểm nằm trong video để đặt ảnh bìa. Kiểm tra nhật ký để phân biệt đã tải, đang xử lý và cần hoàn tất trong hộp thư.""",
"Facebook":"""Nhập Page ID dạng số và phiên bản Graph API. Cần Page Access Token có quyền đăng video lên Trang. Mặc định lưu bản nháp. Chọn Xuất bản để đăng.

Ảnh bìa tối đa 10 MB và cần quyền đặt ảnh bìa. SD Studio tải Reel, đặt ảnh bìa rồi mới hoàn tất. Nếu ảnh bìa lỗi, kiểm tra mã video trên Trang trước khi thử lại.""",
"Lỗi tiếp tục":"""Nếu quyền đã hết hạn, kết nối lại kênh hoặc nhập mã mới. Kiểm tra quyền đăng và dung lượng ảnh bìa.

Nếu YouTube đã nhận video nhưng chưa đặt được ảnh bìa, dùng mã video để đặt bìa thủ công. Nếu TikTok vẫn xử lý hoặc Facebook chưa xác nhận, kiểm tra nền tảng trước. SD Studio không tự gửi lại khi kết quả chưa rõ.

Khi tiếp tục tải YouTube, giữ nguyên video và quy trình. SD Studio hỏi máy chủ vị trí đã nhận và chỉ gửi các byte còn thiếu của phiên cũ."""}


def help_dialog(page):
    dlg=QDialog(page,windowTitle="Hướng dẫn xuất bản · Auto")
    dlg.resize(820,580)
    l=QVBoxLayout(dlg)
    l.setContentsMargins(18,18,18,18)
    badge(l,"Đăng video lên YouTube · TikTok · Facebook",19)
    badge(l,"Từng bước kết nối, cấu hình khối và kiểm tra kết quả")
    tabs=QTabWidget()
    l.addWidget(tabs)
    for title,body in HELP.items():
        view=QTextBrowser()
        view.setStyleSheet("background:#121b29;color:#d7e2f2;padding:14px;font-size:14px")
        view.setPlainText(body)
        tabs.addTab(view,title)
    r=row(l)
    page.btn(r,"Sao chép trang đang xem",lambda:QApplication.clipboard().setText(tabs.currentWidget().toPlainText()),"editor-duplicate")
    r.addStretch()
    page.btn(r,"Đóng",dlg.accept,primary=True)
    dlg.exec()
    dlg.deleteLater()


def configure(page,l,node,field,update):
    kind=node["kind"]
    o=node["options"]
    def hint(text):
        b=badge(l,text)
        b.setWordWrap(True)
        b.setStyleSheet("color:#99abc6")
    if kind=="youtube":
        channels=page.db["channels"]
        badge(l,"Kênh YouTube")
        combo=QComboBox()
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(8)
        combo.addItem("Chọn kênh trong Tài khoản…","")
        for key,name in channels.items():combo.addItem(name,key)
        combo.setCurrentIndex(max(0,combo.findData(o.get("channel",""))))
        combo.currentIndexChanged.connect(lambda _:update("channel",combo.currentData()))
        l.addWidget(combo)
        badge(l,"Kết nối YouTube")
        client=QLineEdit(placeholderText="OAuth Client ID (Desktop app)")
        l.addWidget(client)
        badge(l,"Client secret")
        secret=QLineEdit(placeholderText="OAuth Client Secret",echoMode=QLineEdit.Password)
        l.addWidget(secret)
        def connect():
            if not client.text().strip() or not secret.text().strip():
                return page.info("Nhập OAuth Client ID và Client Secret loại Desktop.")
            req=dict(action="connect",client=client.text().strip(),secret=secret.text().strip())
            secret.clear()
            account=helper(page,req)
            if account:
                channels[account["id"]]=account["name"]
                update("channel",account["id"])
                page.save_db()
                page.inspect(node)
        def remove():
            key=combo.currentData()
            if not key:return
            if QMessageBox.question(page,"Ngắt kết nối","Ngắt kết nối "+combo.currentText()+"?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            if helper(page,dict(action="remove",id=key)).get("removed"):
                channels.pop(key,None)
                update("channel","")
                page.save_db()
                page.inspect(node)
        page.btn(l,"Kết nối tài khoản YouTube",connect,"account")
        disconnect=page.btn(l,"Ngắt kênh đã chọn",remove,"delete")
        disconnect.setEnabled(bool(combo.currentData()))
        combo.currentIndexChanged.connect(lambda _:disconnect.setEnabled(bool(combo.currentData())))
    if kind in ("facebook","tiktok"):
        tt=kind=="tiktok"
        if not tt:field("Target","Facebook Page ID")
        badge(l,"TikTok access token" if tt else "Page Access Token")
        secret=QLineEdit(echoMode=QLineEdit.Password)
        secret.setPlaceholderText("Đã lưu trên máy" if o.get("credential") else "Có thể nhập riêng khi chạy")
        l.addWidget(secret)
        def pending(value):
            changed=bool(value.strip())
            if tt:show_rights(changed)
            if changed!=bool(o.get("connection_pending")):
                update("connection_pending",changed)
        secret.textEdited.connect(pending)
        if o.get("connection_pending"):
            hint("Mã mới chưa được lưu. Nhập lại mã để kết nối hoặc bỏ thay đổi.")
            def cancel_change():
                secret.clear()
                update("connection_pending",False)
                page.inspect(node)
            page.btn(l,"Bỏ thay đổi kết nối",cancel_change,"delete")
        def account(forget=False):
            if not forget and not secret.text().strip() and not (tt and o.get("credential") and not o.get("connection_pending")):
                return page.info("Nhập access token trước.")
            if forget and QMessageBox.question(page,"Ngắt kết nối","Gỡ mã truy cập đã lưu trên máy?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            data=helper(page,dict(action="social",kind=kind,token=secret.text(),credential=o.get("credential",""),forget=forget))
            if not data:return
            secret.clear()
            if tt:
                options=data.get("choices",[])
                update("creator",data.get("creator",""))
                update("privacy_options",options)
                if options and o.get("Privacy","SELF_ONLY") not in options:
                    update("Privacy","SELF_ONLY" if "SELF_ONLY" in options else "")
            update("credential",data.get("credential",""))
            update("connection_pending",False)
            page.inspect(node)
        if not tt:page.btn(l,"Lưu kết nối trên máy",account,"account")
        if o.get("credential"):page.btn(l,"Ngắt kết nối",lambda:account(True),"delete")
        hint("Nút kết nối lưu mã trong kho thông tin đăng nhập trên máy. Tệp xuất quy trình không chứa mã.")
    if kind=="facebook":
        field("api_version","Phiên bản Graph API","v26.0")
    if kind=="publish-api":
        field("Target","URL dịch vụ HTTPS")
        field("Field","Trường tệp","file")
    field("Title","Tiêu đề","{filename}").setPlaceholderText("Tiêu đề · dùng {filename}")
    if kind!="tiktok":
        badge(l,"Mô tả")
        desc=QPlainTextEdit(o.get("Description",""))
        desc.setFixedHeight(84)
        l.addWidget(desc)
        desc.textChanged.connect(lambda:update("Description",desc.toPlainText()))
    if kind=="youtube":
        field("Tags","Thẻ YouTube").setPlaceholderText("thẻ 1, thẻ 2")
        field("Category","Mã danh mục","22")
        field("made_for_kids","Dành cho trẻ em",False)
        field("contains_synthetic_media","Nội dung đã chỉnh sửa / tổng hợp",False)
    if kind!="publish-api":
        badge(l,"Quyền riêng tư")
        privacy=QComboBox()
        labels={"youtube":[("Riêng tư","private"),("Không công khai","unlisted"),("Công khai","public")],
                "facebook":[("Bản nháp","DRAFT"),("Xuất bản","PUBLISHED")],
                "tiktok":[("Chỉ mình tôi","SELF_ONLY"),("Công khai","PUBLIC_TO_EVERYONE"),
                          ("Bạn bè","MUTUAL_FOLLOW_FRIENDS"),("Người theo dõi","FOLLOWER_OF_CREATOR")]}
        allowed=o.get("privacy_options") if kind=="tiktok" else None
        for name,key in labels[kind]:
            if not allowed or key in allowed:privacy.addItem(name,key)
        privacy.setPlaceholderText("Chọn quyền xem…")
        privacy.setCurrentIndex(privacy.findData(o.get("Privacy",labels[kind][0][1])))
        privacy.currentIndexChanged.connect(lambda _:update("Privacy",privacy.currentData()))
        l.addWidget(privacy)
    if kind=="youtube":
        schedule=QCheckBox("Hẹn giờ YouTube",checked=bool(o.get("PublishAt")))
        l.addWidget(schedule)
        badge(l,"Thời điểm phát hành")
        dt=QDateTime.fromString(str(o.get("PublishAt","")).replace(" ","T"),Qt.ISODate)
        when=QDateTimeEdit(dt.toLocalTime() if dt.isValid() else QDateTime.currentDateTime().addSecs(3600))
        when.setDisplayFormat("yyyy-MM-dd HH:mm")
        when.setCalendarPopup(True)
        when.setEnabled(schedule.isChecked())
        l.addWidget(when)
        def change_time():
            when.setEnabled(schedule.isChecked())
            update("PublishAt",when.dateTime().toString("yyyy-MM-dd HH:mm") if schedule.isChecked() else "")
        when.dateTimeChanged.connect(change_time)
        schedule.toggled.connect(change_time)
        hint("Hẹn phát hành cần quyền riêng tư Riêng tư. Khi chưa chọn kênh, nhập token riêng cho lượt chạy.")
    if kind in ("youtube","facebook"):
        badge(l,"Ảnh bìa · JPG / PNG")
        path=QLineEdit(readOnly=True,placeholderText="Dùng ảnh bìa tự động")
        l.addWidget(path)
        r=row(l)
        preview=QLabel(alignment=Qt.AlignCenter)
        preview.setFixedHeight(100)
        def apply(value,initial=False):
            from auto_cover import thumbnail
            preview.clear()
            preview.setVisible(bool(value))
            if value:
                try:thumbnail(kind,value)
                except (ValueError,OSError) as e:
                    if not initial:
                        QMessageBox.warning(page,"Ảnh bìa không hợp lệ",str(e))
                        return apply(o.get("thumbnail_path",""),True)
                    preview.setText("Ảnh bìa không còn hợp lệ.")
                else:preview.setPixmap(QPixmap(str(value)).scaled(160,90,Qt.KeepAspectRatio,Qt.SmoothTransformation))
            path.setText(str(value))
            path.setToolTip(str(value))
            if not initial:update("thumbnail_path",str(value))
        def choose_disk():
            value=QFileDialog.getOpenFileName(page,"Chọn ảnh bìa","","Ảnh bìa (*.jpg *.jpeg *.png)")[0]
            if value:apply(value)
        def choose_shelf():
            from video_library import pick_media
            values=pick_media(page,page.exe.parent,2,single=True)
            if values:apply(values[0])
        page.btn(r,"Từ ổ đĩa…",choose_disk)
        page.btn(r,"Từ Kho…",choose_shelf)
        page.btn(r,"Bỏ",lambda:apply(""))
        l.addWidget(preview)
        apply(o.get("thumbnail_path",""),True)
        hint("Ảnh áp dụng cho mọi video qua khối này. "+("Tối đa 2 MB, chờ xử lý video trước khi đặt bìa." if kind=="youtube" else "Tối đa 10 MB, cần quyền quản lý ảnh bìa của Trang."))
    if kind=="tiktok":
        status=QLabel(wordWrap=True)
        status.setStyleSheet("color:#99abc6")
        l.addWidget(status)
        def show_rights(changed):
            privacy.setEnabled(not changed)
            privacy.blockSignals(True)
            privacy.setCurrentIndex(-1 if changed else privacy.findData(o.get("Privacy","SELF_ONLY")))
            privacy.blockSignals(False)
            status.setText("Mã đã đổi. Hãy tải lại quyền riêng tư của tài khoản." if changed else
                           ("Đã tải quyền xem của "+o["creator"] if o.get("creator") else "Chưa tải quyền riêng tư của tài khoản."))
        show_rights(o.get("connection_pending",False))
        page.btn(l,"Tải cài đặt tài khoản TikTok",account,"account")
        for key,name in (("comment","bình luận"),("duet","Duet"),("stitch","Stitch")):field("disable_"+key,"Tắt "+name,True)
        field("brand_content_toggle","Nội dung thương hiệu",False)
        field("brand_organic_toggle","Quảng bá thương hiệu của tôi",False)
        field("is_aigc","Nội dung do AI tạo",False)
        use=QCheckBox("Chọn khung hình làm ảnh bìa",checked=o.get("cover_time_seconds") is not None)
        l.addWidget(use)
        badge(l,"Thời điểm ảnh bìa")
        seconds=QDoubleSpinBox(minimum=0,maximum=86400,decimals=3,suffix=" giây",value=o.get("cover_time_seconds") or 0)
        seconds.setEnabled(use.isChecked())
        l.addWidget(seconds)
        seconds.valueChanged.connect(lambda value:update("cover_time_seconds",value))
        use.toggled.connect(lambda val:(seconds.setEnabled(val),update("cover_time_seconds",seconds.value() if val else None)))
        hint("Thời điểm phải nhỏ hơn thời lượng video. Bỏ chọn để TikTok tự chọn.")
    else:field("batch","Cho phép đăng nhiều video",False)
    field("Live","Đăng thật · xác nhận từng lượt",False)
