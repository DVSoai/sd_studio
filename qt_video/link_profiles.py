"""Opt-in local Netscape files. Only pass cookies for the selected platform."""
import json
from pathlib import Path
from profile_store import atomic

SITES={"YouTube":("youtube.com","youtu.be"),"TikTok":("tiktok.com",),"Facebook":("facebook.com","fb.com","fb.watch"),
       "BiliBili":("bilibili.com","b23.tv"),"WeTV":("wetv.vip",),"iQIYI":("iq.com",),"MangoTV":("mgtv.com",)}

def config():
    from video_worker import state_folder
    file=state_folder()/"download-profiles.json"
    try:
        data=json.loads(file.read_text("utf8"))
        if isinstance(data,dict):return file,data
    except (OSError,ValueError):pass
    return file,{}

def cookie_rows(path, name, *, require_header=False):
    import time
    file=Path(path)
    if not file.is_absolute() or not file.is_file() or file.stat().st_size>8388608:
        raise ValueError("Hãy chọn lại tệp Cookie hoặc chuyển sang phiên khách.")
    with file.open("r",encoding="utf-8-sig",errors="replace") as stream:
        if require_header and "Cookie File" not in stream.readline(200):
            raise ValueError("Chọn tệp cookie Netscape hợp lệ.")
        lines=[]
        expired=False
        for raw in stream:
            line=raw.rstrip("\r\n")
            fields=line.removeprefix("#HttpOnly_").split("\t")
            host=fields[0].lstrip(".").lower()
            if len(fields)!=7 or not any(host==d or host.endswith("."+d) for d in SITES[name]):
                continue
            if fields[1] not in ("TRUE","FALSE") or not fields[2].startswith("/") or fields[3] not in ("TRUE","FALSE"):
                continue
            if not fields[5] or not fields[4].isascii() or not fields[4].isdigit() or len(fields[4])>12:
                continue
            expiry=int(fields[4])
            if expiry and expiry<=time.time():
                expired=True
                continue
            lines.append(line)
    if not lines:
        if expired:
            raise ValueError(f"Cookie {name} đã hết hạn. Chọn lại hồ sơ hoặc dùng phiên khách.")
        raise ValueError(f"Tệp Cookie không có dữ liệu Netscape cho {name}.")
    return lines


def cookie_options(url,temp):
    from video_sources import platform
    name="YouTube" if url.startswith("ytsearch") else platform(url)
    if name not in SITES:return []
    path=config()[1].get(name,{}).get("active")
    if not path:return []
    lines=cookie_rows(path,name)
    out=temp/"cookies.txt"
    if out.resolve()==Path(path).resolve():
        raise ValueError("Không thể ghi đè tệp Cookie đã chọn.")
    out.write_text("# Netscape HTTP Cookie File\n"+"\n".join(lines)+"\n","utf8")
    return ["--cookies",str(out)]


def site_cookies(url):
    """Build only the explicitly selected site's jar, never browser or system cookies."""
    from http.cookiejar import MozillaCookieJar
    from tempfile import TemporaryDirectory
    jar=MozillaCookieJar()
    with TemporaryDirectory(prefix="sd-site-") as temp:
        opts=cookie_options(url,Path(temp))
        if opts:
            try:
                jar.load(opts[-1],ignore_discard=True,ignore_expires=True)
            except (OSError,ValueError):
                raise ValueError("Chọn tệp cookie Netscape hợp lệ.") from None
            for cookie in jar:
                if cookie.expires==0:
                    cookie.expires=None
    return jar


def profile_dialog(parent,source=""):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,
        QComboBox,QPushButton,QFileDialog,QMessageBox,QListWidget,QListWidgetItem,QLineEdit)
    from link_dialog import THEME,label
    from video_page import action_icon
    file,data=config()
    dlg=QDialog(parent)
    dlg.setWindowTitle("Quản lý Cookie · SD Studio")
    dlg.setStyleSheet(THEME+"""
        QListWidget,QLineEdit,QComboBox,QLabel#empty {background:#101723;color:#eff4ff;
            border:1px solid #30415a;border-radius:8px;padding:7px;font:13px 'Segoe UI'}
        QListWidget::item {padding:11px;border-radius:6px}
        QListWidget::item:selected {background:#303d68}
        QPushButton:disabled {color:#71829e;background:#192334;border-color:#293750}
        QLabel#empty {color:#9baac4}
    """)
    dlg.resize(740,560)
    layout=QVBoxLayout(dlg)
    layout.setContentsMargins(22,18,22,18)
    layout.setSpacing(12)
    top=QHBoxLayout()
    layout.addLayout(top)
    top.addWidget(label("Hồ sơ kết nối","title"),1)
    site=QComboBox()
    site.addItems(list(SITES))
    site.setAccessibleName("Nguồn video")
    if source in SITES:site.setCurrentText(source)
    top.addWidget(site)
    def button(row,text,icon,fn,primary=False):
        b=QPushButton(action_icon(icon),text) if icon else QPushButton(text)
        if primary:b.setObjectName("primary")
        b.setAutoDefault(False)
        b.clicked.connect(lambda:fn())
        row.addWidget(b)
        return b
    button(top,"Thêm hồ sơ","add",lambda:edit(-1),True)
    layout.addWidget(label("Chọn tệp cookie Netscape đã xuất để dùng khi quét hoặc tải các nguồn cần đăng nhập."))
    listing=QListWidget()
    listing.setAccessibleName("Hồ sơ cookie")
    layout.addWidget(listing,1)
    empty=label("Chưa có hồ sơ cookie","empty")
    empty.setAlignment(Qt.AlignCenter)
    layout.addWidget(empty,1)
    actions=QHBoxLayout()
    layout.addLayout(actions)
    def row():
        return data.setdefault(site.currentText(),{})
    def refresh(index=None):
        entry=row()
        files=entry.setdefault("files",[])
        active=entry.get("active")
        if active and active not in files:files.append(active)
        listing.clear()
        for path in files:
            item=QListWidgetItem(entry.get("names",{}).get(path) or Path(path).stem)
            item.setToolTip(path)
            item.setData(Qt.UserRole,path)
            listing.addItem(item)
        listing.setVisible(bool(files))
        empty.setVisible(not files)
        listing.setCurrentRow(index if index is not None else files.index(active) if active in files else -1)
        enable()
    def enable():
        for b in (modify,remove,use):b.setEnabled(listing.currentRow()>=0)
    def valid(path,owner):
        try:cookie_rows(path,site.currentText(),require_header=True)
        except (OSError,ValueError) as exc:
            QMessageBox.warning(owner,"Cookie",str(exc) if isinstance(exc,ValueError) else "Không đọc được tệp cookie.")
            return False
        return True
    def edit(index):
        entry=row()
        files=entry["files"]
        names=entry.setdefault("names",{})
        old=files[index] if index>=0 else ""
        editor=QDialog(dlg)
        editor.setWindowTitle("Sửa hồ sơ" if old else "Thêm hồ sơ")
        editor.setMinimumWidth(485)
        body=QVBoxLayout(editor)
        form=QFormLayout()
        body.addLayout(form)
        name=QLineEdit(names.get(old,Path(old).stem))
        path=QLineEdit(old)
        form.addRow("Tên hồ sơ",name)
        line=QHBoxLayout()
        line.addWidget(path,1)
        form.addRow("Tệp Netscape",line)
        def browse():
            selected=QFileDialog.getOpenFileName(editor,"Chọn tệp cookie","","Cookie (*.txt *.cookies)")[0]
            if selected:path.setText(selected)
        def save():
            value=path.text().strip()
            if not valid(value,editor):return
            value=str(Path(value).resolve())
            if value in files and value!=old:
                QMessageBox.warning(editor,"Cookie","Tệp này đã có trong danh sách.")
                return
            if old:
                files[index]=value
                names.pop(old,None)
                if entry.get("active")==old:entry["active"]=value
            else:files.append(value)
            names[value]=name.text().strip() or Path(value).stem
            refresh(files.index(value))
            editor.accept()
        button(line,"Chọn tệp","open",browse)
        button(body,"Lưu","save",save,True)
        editor.exec()
        editor.deleteLater()
    def discard():
        entry=row()
        idx=listing.currentRow()
        path=entry["files"].pop(idx)
        entry.get("names",{}).pop(path,None)
        if entry.get("active")==path:entry["active"]=""
        refresh(min(idx,len(entry["files"])-1))
    def choose(guest=False):
        path="" if guest else listing.currentItem().data(Qt.UserRole)
        if path and not valid(path,dlg):return
        row()["active"]=path
        try:atomic(file,json.dumps(data,ensure_ascii=False).encode())
        except OSError:
            QMessageBox.warning(dlg,"Cookie","Không thể lưu hồ sơ kết nối.")
            return
        dlg.accept()
    modify=button(actions,"Sửa","",lambda:edit(listing.currentRow()))
    remove=button(actions,"Xóa hồ sơ","delete",discard)
    actions.addStretch()
    button(actions,"Không dùng cookie","cancel",lambda:choose(True))
    use=button(actions,"Dùng hồ sơ","check",choose,True)
    listing.currentRowChanged.connect(lambda _:enable())
    listing.itemActivated.connect(lambda _:choose())
    site.currentTextChanged.connect(lambda _:refresh())
    refresh()
    return dlg


def manage(parent):
    dlg=profile_dialog(parent,getattr(parent,"source",""))
    dlg.exec()
    dlg.deleteLater()
