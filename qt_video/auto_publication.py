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
"TikTok":"""Dùng tài khoản có quyền Direct Post. Mỗi lượt chọn một video MP4, MOV hoặc WebM. Chọn tài khoản trong Kết nối nền tảng. Quyền xem phải có trong danh sách tài khoản cho phép. Thiết lập bình luận, Duet, Stitch và khai báo nội dung thương mại, AI trước khi đăng.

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
    if kind!="publish-api":
        from auto225 import fill_connections
        if kind in ("youtube","tiktok"):
            from subtitle_page import card
            panel=card(l)
            panel.parentWidget().setStyleSheet("QFrame#card{background:#141c2c;border:1px dashed #405477;border-radius:9px}")
            title="YouTube" if kind=="youtube" else "TikTok"
            badge(panel,"● Đang phát triển").setStyleSheet("color:#ffcc7a;font-weight:600")
            badge(panel,f"Đăng {title} đang được phát triển",14).setWordWrap(True)
            detail=badge(panel,f"Tính năng kết nối và xuất bản tự động lên {title} đang được hoàn thiện. Hiện tại bạn có thể sử dụng Đăng Facebook Reels đã sẵn sàng.")
            detail.setWordWrap(True)
            detail.setStyleSheet("color:#99abc6")
            return
        from subtitle_page import card
        from PySide6.QtWidgets import QSizePolicy
        from auto_content import posts as saved_posts,post_mode
        catalog=saved_posts(page.db)
        pid=post_mode(o)
        selected=next((c for c in catalog if c["id"]==pid),catalog[0] if pid=="default" else None)
        cid=(selected or {}).get("connection_id") or o.get("connection_id","")
        accounts=QComboBox()
        accounts.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        accounts.setMinimumWidth(55)
        fill_connections(page,accounts,kind,cid)
        def manage():
            page.connections(kind)
            page.inspect(node)
        def select():
            for key in ("connection_pending","credential","channel","creator","privacy_options","Target"):
                o.pop(key,None)
            update("connection_id",accounts.currentData())
            page.inspect(node)
        accounts.activated.connect(lambda _:select())
        channels=[c for c in page.db["connections"] if c["kind"]==kind]
        if not channels:
            panel=card(l)
            panel.parentWidget().setStyleSheet("QFrame#card{background:#181e30;border:1px dashed #4e5e8a;border-radius:10px}")
            badge(panel,"Chưa có kết nối Facebook Page").setWordWrap(True)
            desc=badge(panel,"Thêm tài khoản một lần tại Kết nối nền tảng — mọi khối đăng trong Auto sẽ tự nhận thông tin.")
            desc.setWordWrap(True)
            desc.setStyleSheet("color:#9bb0d1;font-size:11px")
            page.btn(panel,"+ Kết nối Facebook Page…",manage,"account").setToolTip("Kết nối nền tảng")
        else:
            badge(l,"Tài khoản Facebook Page")
            l.addWidget(accounts)
            current=next((c for c in channels if (c["id"]==cid if cid else c.get("default"))),None)
            if current:
                panel=card(l)
                panel.parentWidget().setStyleSheet("QFrame#card{background:#132234;border:1px solid #2a5b7a;border-radius:10px}")
                active=badge(panel,"● Đang dùng: "+current["name"])
                active.setStyleSheet("color:#6ee7c8;font-weight:700")
                active.setWordWrap(True)
                badge(panel,f'Page ID: {current.get("Target","")} · Graph {current.get("api_version","v27.0")} · Tự đồng bộ').setWordWrap(True)
            page.btn(l,"Quản lý kết nối nền tảng…",manage,"account").setToolTip("Kết nối nền tảng")
        if o.get("credential") and not o.get("connection_id"):
            hint("Đang dùng kết nối cũ trên máy. Chọn kết nối để thay đổi.")
    if kind=="facebook":
        from auto_content import hashtag_sets,merge_hashtags
        badge(l,"Bài đã soạn")
        posts=QComboBox()
        posts.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        posts.addItem("Tự động dùng bài mặc định ("+catalog[0]["name"]+")","default")
        for post in catalog:
            if post.get("platform","facebook")=="facebook":posts.addItem(post["name"],post["id"])
        posts.addItem("Tự nhập nội dung cho khối này","manual")
        if posts.findData(pid)<0:posts.addItem("Bài không còn khả dụng · chọn lại",pid)
        posts.setCurrentIndex(posts.findData(pid))
        l.addWidget(posts)
        def select_post(index):
            key=posts.itemData(index)
            item=next((c for c in catalog if c["id"]==key),catalog[0] if key=="default" else None)
            if item:
                for field_name in ("Title","Description","hashtags","thumbnail_path","connection_id"):
                    o[field_name]=item.get(field_name,"")
                for old_key in ("credential","Target","connection_pending"):o.pop(old_key,None)
            update("compose_post_id",key)
            page.inspect(node)
        posts.activated.connect(select_post)
        page.btn(l,"Soạn bài",lambda:page.show_tab(6))
        if selected and selected.get("connection_id"):
            accounts.setEnabled(False)
            hint("Kênh đăng được chọn trong bài soạn.")
        if not selected and pid!="manual":hint("Hãy chọn lại bài đã soạn.")
    if kind=="publish-api":
        field("Target","URL dịch vụ HTTPS")
        field("Field","Trường tệp","file")
    shown=(selected or o) if kind=="facebook" else o
    title=field("Title","Tiêu đề · dùng {filename}","{filename}")
    title.setText(shown.get("Title","{filename}"))
    badge(l,"Mô tả")
    desc=QPlainTextEdit(shown.get("Description",""))
    desc.setPlaceholderText("Mô tả Reel · lời nhắn cho người xem")
    desc.setFixedHeight(95)
    l.addWidget(desc)
    desc.textChanged.connect(lambda:update("Description",desc.toPlainText()))
    if kind=="facebook":
        tags=field("hashtags","Hashtag")
        tags.setText(shown.get("hashtags",""))
        tags.setPlaceholderText("#review #phimhay #reels")
        sets=QComboBox()
        sets.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        sets.addItem("Chèn bộ Hashtag đã lưu…","")
        for t in hashtag_sets(page.db):sets.addItem(t["name"],t["tags"])
        def insert(index):
            tags.setText(merge_hashtags(tags.text(),sets.itemData(index)))
            update("hashtags",tags.text())
            sets.setCurrentIndex(0)
        sets.activated.connect(insert)
        l.addWidget(sets)
        if pid!="manual":
            for w in (title,desc,tags):w.setReadOnly(True)
            sets.setEnabled(False)
        hint("Chọn sẵn bài từ tab Soạn bài để tự đồng bộ Tiêu đề, Mô tả, Hashtag và Ảnh bìa khi chạy quy trình.")
    if kind!="publish-api":
        badge(l,"Quyền riêng tư")
        privacy=QComboBox()
        privacy.addItem("Bản nháp","DRAFT")
        privacy.addItem("Xuất bản","PUBLISHED")
        privacy.setCurrentIndex(privacy.findData(o.get("Privacy","DRAFT")))
        privacy.currentIndexChanged.connect(lambda _:update("Privacy",privacy.currentData()))
        l.addWidget(privacy)
    if kind=="facebook" and pid=="manual":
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
        hint("Ảnh áp dụng cho mọi video qua khối này. Tối đa 10 MB, cần quyền quản lý ảnh bìa của Trang.")
    field("batch","Cho phép đăng nhiều video",False)
    field("Live","Đăng thật · xác nhận từng lượt",False)
