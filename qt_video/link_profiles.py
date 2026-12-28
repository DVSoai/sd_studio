"""Opt-in local Netscape files. Only pass cookies for the selected platform."""
import json
from pathlib import Path
from urllib.parse import urlsplit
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

def cookie_options(url,temp):
    from video_sources import platform
    name="YouTube" if url.startswith("ytsearch") else platform(url)
    if name not in SITES:return []
    row=config()[1].get(name,{})
    path=row.get("active")
    if not path:return []
    file=Path(path)
    if not file.is_absolute() or not file.is_file() or file.stat().st_size>8388608:
        raise ValueError("Hãy chọn lại tệp Cookie hoặc chuyển sang phiên khách.")
    lines=[]
    for line in file.read_text("utf-8-sig").splitlines():
        fields=line.removeprefix("#HttpOnly_").split("\t")
        host=fields[0].lstrip(".").lower()
        if len(fields)==7 and any(host==d or host.endswith("."+d) for d in SITES[name]):
            lines.append(line)
    if not lines:raise ValueError(f"Tệp Cookie không có dữ liệu Netscape cho {name}.")
    out=temp/"cookies.txt"
    out.write_text("# Netscape HTTP Cookie File\n"+"\n".join(lines)+"\n","utf8")
    return ["--cookies",str(out)]

def manage(parent):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QPushButton,QFileDialog,QMessageBox
    dlg=QDialog(parent)
    dlg.setWindowTitle("Quản lý Cookie · SD Studio")
    dlg.resize(610,240)
    file,data=config()
    layout=QVBoxLayout(dlg)
    layout.addWidget(QLabel("<h3>Hồ sơ kết nối</h3>"))
    site=QComboBox()
    site.addItems(list(SITES))
    layout.addWidget(site)
    profiles=QComboBox()
    layout.addWidget(profiles)
    layout.addWidget(QLabel("Chọn tệp Netscape cho từng nguồn tải qua link. Chỉ đường dẫn được lưu trên máy."))
    bar=QHBoxLayout()
    layout.addLayout(bar)
    def refresh():
        row=data.get(site.currentText(),{})
        profiles.blockSignals(True)
        profiles.clear()
        profiles.addItem("Phiên khách","")
        for path in row.get("files",[]):profiles.addItem(Path(path).stem+" · "+path,path)
        profiles.setCurrentIndex(max(0,profiles.findData(row.get("active",""))))
        profiles.blockSignals(False)
    def select():
        data.setdefault(site.currentText(),{})["active"]=profiles.currentData()
    def add():
        path=QFileDialog.getOpenFileName(dlg,"Chọn Cookie Netscape","","Cookie (*.txt *.cookies)")[0]
        if not path:return
        row=data.setdefault(site.currentText(),{})
        files=row.setdefault("files",[])
        if path not in files:files.append(path)
        row["active"]=path
        refresh()
    def remove():
        if profiles.currentData():
            row=data[site.currentText()]
            row["files"].remove(profiles.currentData())
            row["active"]=""
            refresh()
    def save():
        try:atomic(file,json.dumps(data,ensure_ascii=False).encode())
        except OSError as exc:return QMessageBox.warning(dlg,"Hồ sơ",str(exc))
        dlg.accept()
    for label,fn in [("Thêm hồ sơ",add),("Gỡ hồ sơ",remove),("Hủy",dlg.reject),("Lưu",save)]:
        b=QPushButton(label)
        b.clicked.connect(fn)
        bar.addWidget(b)
    profiles.currentIndexChanged.connect(select)
    site.currentIndexChanged.connect(refresh)
    refresh()
    dlg.exec()
    dlg.deleteLater()
