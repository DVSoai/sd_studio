"""Qt dialogs for Auto account authorization and series selection."""
from pathlib import Path
import json
import shutil
from PySide6.QtCore import Qt,QProcess,QProcessEnvironment
from PySide6.QtWidgets import (QDialog,QLineEdit,QProgressBar,QMessageBox,QListWidget,
    QListWidgetItem,QDialogButtonBox,QLabel,QVBoxLayout,QHBoxLayout,QPushButton)

def helper(page,request):
    dlg=QDialog(page,windowTitle="SD Studio · Auto")
    dlg.setMinimumWidth(460)
    layout=QVBoxLayout(dlg)
    layout.setContentsMargins(22,20,22,20)
    title={"scan":"Đang lấy danh sách tập…","connect":"Hoàn tất đăng nhập YouTube trong trình duyệt…",
           "remove":"Đang gỡ kết nối…"}[request["action"]]
    layout.addWidget(QLabel(title))
    layout.addWidget(QProgressBar(minimum=0,maximum=0))
    stop=QPushButton("Hủy")
    stop.setFixedHeight(34)
    layout.addWidget(stop,0,Qt.AlignRight)
    stop.clicked.connect(dlg.reject)
    proc=QProcess(dlg)
    env=QProcessEnvironment.systemEnvironment()
    env.insert("RINACHI_CLONE_EXE",str(page.exe))
    env.remove("PYTHONHOME")
    env.remove("PYTHONPATH")
    proc.setProcessEnvironment(env)
    proc.finished.connect(dlg.accept)
    proc.errorOccurred.connect(lambda _:dlg.reject())
    proc.start(shutil.which("python.exe") or "python.exe",["-B","-X","utf8",str(page.exe.parents[2]/"editor/auto_accounts.py")])
    proc.write(json.dumps(request).encode())
    proc.closeWriteChannel()
    ok=dlg.exec()
    if proc.state()!=QProcess.NotRunning:
        proc.kill()
        proc.waitForFinished(2000)
    raw=bytes(proc.readAllStandardOutput())
    dlg.deleteLater()
    if not ok:return {}
    data=json.loads(raw.split(b"@RESULT ")[-1]) if b"@RESULT " in raw else {"error":"Không chạy được tiện ích Auto."}
    if data.get("error"):
        QMessageBox.warning(page,title,data["error"])
        return {}
    return data

def connect_channel(page):
    dlg=QDialog(page,windowTitle="Kết nối YouTube")
    dlg.setMinimumWidth(520)
    l=QVBoxLayout(dlg)
    l.setContentsMargins(22,20,22,20)
    l.setSpacing(10)
    title=QLabel("Kết nối kênh YouTube")
    title.setStyleSheet("font-size:20px;font-weight:bold")
    l.addWidget(title)
    hint=QLabel("Dùng thông tin OAuth của ứng dụng Desktop. Trình duyệt sẽ mở để bạn xác nhận kênh. Windows lưu quyền truy cập trên máy này.")
    hint.setWordWrap(True)
    l.addWidget(hint)
    client=QLineEdit(placeholderText="Client ID")
    secret=QLineEdit(placeholderText="Client Secret",echoMode=QLineEdit.Password)
    l.addWidget(client)
    l.addWidget(secret)
    actions=QDialogButtonBox(QDialogButtonBox.Cancel|QDialogButtonBox.Ok)
    actions.button(QDialogButtonBox.Ok).setText("Đăng nhập Google")
    actions.button(QDialogButtonBox.Cancel).setText("Hủy")
    actions.accepted.connect(dlg.accept)
    actions.rejected.connect(dlg.reject)
    l.addWidget(actions)
    if not dlg.exec():
        dlg.deleteLater()
        return {}
    req=dict(action="connect",client=client.text(),secret=secret.text())
    secret.clear()
    dlg.deleteLater()
    return helper(page,req)

def choose_episodes(page,url,source,field):
    if not url or "\n" in url:
        return page.info("Nhập một liên kết bộ phim hoặc mã bộ để quét.")
    rows=helper(page,dict(action="scan",url=url,source=source)).get("rows",[])
    if not rows:return
    from auto_sources import select
    dlg=QDialog(page,windowTitle="Chọn tập phim")
    dlg.resize(710,600)
    l=QVBoxLayout(dlg)
    l.setContentsMargins(20,18,20,18)
    label=QLabel(f"Danh sách tập · {len(rows)} tập")
    label.setStyleSheet("font-size:18px;font-weight:bold")
    l.addWidget(label)
    r=QHBoxLayout()
    l.addLayout(r)
    numbers=QLineEdit(field.text(),placeholderText="Ví dụ 1-3, 5")
    view=QListWidget()
    view.setStyleSheet("QListWidget{background:#0d121e;border:1px solid #33425b} QListWidget::item{padding:9px;border-bottom:1px solid #223048}")
    l.addWidget(view,1)
    counter=QLabel()
    l.addWidget(counter)
    def picked():
        return [str(row["number"]) for i,row in enumerate(rows) if view.item(i).checkState()==Qt.Checked]
    def mark(ids):
        view.blockSignals(True)
        for i,row in enumerate(rows):view.item(i).setCheckState(Qt.Checked if row["number"] in ids else Qt.Unchecked)
        view.blockSignals(False)
        counter.setText(f"Đã chọn {len(picked())} tập")
    for row in rows:
        item=QListWidgetItem(f'Tập {row["number"]}    ·    {row["title"]}')
        view.addItem(item)
    def apply():
        try:mark({v["number"] for v in select(rows,numbers.text())})
        except ValueError as e:counter.setText(str(e))
    view.itemChanged.connect(lambda *_:counter.setText(f"Đã chọn {len(picked())} tập"))
    mark(set())
    if numbers.text():apply()
    for text,fn in [("Chọn tất cả",lambda:mark({v["number"] for v in rows})),("Bỏ chọn",lambda:mark(set()))]:
        b=QPushButton(text)
        b.setFixedHeight(34)
        b.clicked.connect(fn)
        r.addWidget(b)
    r.addWidget(numbers,1)
    b=QPushButton("Chọn khoảng")
    b.setFixedHeight(34)
    b.clicked.connect(apply)
    r.addWidget(b)
    done=QPushButton("Dùng các tập đã chọn",objectName="primary")
    done.setFixedHeight(36)
    done.clicked.connect(lambda:dlg.accept() if picked() else counter.setText("Chọn ít nhất một tập."))
    l.addWidget(done)
    if dlg.exec():
        selection=",".join(picked())
        field.setText(selection)
        field.textEdited.emit(selection)
    dlg.deleteLater()
