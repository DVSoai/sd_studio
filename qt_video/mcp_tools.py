"""MCP HTTP inspector. Tool calls require user confirmation."""
import json
import os
from threading import Thread
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLineEdit,QPlainTextEdit,QComboBox,
                               QMessageBox,QLabel)
from ai_api import request, decode, LIMIT
from profile_store import validate_url, atomic


class Client:
    def __init__(self,url,token=""):
        validate_url(url)
        self.url=url
        self.headers={"Accept":"application/json, text/event-stream"}
        if token.strip():
            self.headers["Authorization"]="Bearer "+token.strip()
        self.serial=0
        self.tools={}

    def rpc(self,method,params=None,notify=False):
        self.serial+=1
        obj=dict(jsonrpc="2.0",method=method)
        if not notify:
            obj["id"]=self.serial
        if params is not None:
            obj["params"]=params
        with request(self.url,self.headers,obj) as response:
            if notify:
                return
            if method=="initialize" and response.headers.get("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"]=response.headers["Mcp-Session-Id"]
            if response.headers.get_content_type()=="text/event-stream":
                result=self.stream(response)
            else:
                result=decode(response)
        if str(result.get("id"))!=str(self.serial):
            raise ValueError("Mã phản hồi MCP không khớp.")
        if "error" in result:
            raise ValueError(json.dumps(result["error"],ensure_ascii=False)[:500])
        if not isinstance(result.get("result"),dict):
            raise ValueError("Phản hồi thiếu kết quả MCP.")
        return result["result"]

    def stream(self,response):
        lines=[]
        remaining=LIMIT
        for _ in range(10000):
            line=response.readline(remaining+1)
            remaining-=len(line)
            if remaining<0:
                raise ValueError("Phản hồi MCP quá dài.")
            if line.startswith(b"data:"):
                lines.append(line[5:].strip())
            elif not line.strip() and lines:
                item=json.loads(b"\n".join(lines))
                if str(item.get("id"))==str(self.serial):
                    return item
                lines.clear()
            if not line:
                break
        raise ValueError("Chưa nhận được kết quả MCP.")

    def connect(self):
        versions=("2025-11-25","2025-06-18","2025-03-26")
        init=self.rpc("initialize",dict(protocolVersion=versions[0],capabilities={},clientInfo=dict(name="SD Studio",version="1.0")))
        if init.get("protocolVersion") not in versions:
            raise ValueError("Phiên bản MCP chưa hỗ trợ.")
        self.headers["MCP-Protocol-Version"]=init["protocolVersion"]
        self.rpc("notifications/initialized",notify=True)
        seen=set()
        cursor=None
        catalog={}
        for _ in range(25):
            page=self.rpc("tools/list",{"cursor":cursor} if cursor else {})
            for tool in page["tools"]:
                catalog.setdefault(tool["name"],tool)
            cursor=page.get("nextCursor")
            if not cursor:
                self.tools=catalog
                return self
            if cursor in seen:
                raise ValueError("Máy chủ MCP lặp con trỏ phân trang.")
            seen.add(cursor)
        raise ValueError("Danh sách công cụ MCP vượt quá 25 trang.")

    def call(self,name,params):
        if name not in self.tools or not isinstance(params,dict):
            raise ValueError("Chọn công cụ và nhập tham số dạng đối tượng JSON.")
        return self.rpc("tools/call",dict(name=name,arguments=params))


class Inspector(QDialog):
    finished_job=Signal(object,str)

    def __init__(self,parent,profile):
        super().__init__(parent)
        from general_settings import button,row
        self.profile=profile
        self.client=None
        self.setWindowTitle("Công cụ MCP · SD Studio")
        self.resize(940,570)
        self.setStyleSheet("""
        QDialog{background:#0e131c} QLabel{background:transparent;color:#e6efff}
        QLineEdit,QPlainTextEdit,QComboBox,QPushButton{background:#151d2c;color:#ebf3ff;
        padding:8px;border:1px solid #334560;border-radius:8px;font:13px 'Segoe UI'}
        QPushButton{background:#22314a} QPushButton:hover{background:#394969}
        QPushButton:disabled{color:#8296ad} QPushButton#primary{background:#5854e6}
        """)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(22,18,22,18)
        title=QLabel("Công cụ MCP")
        title.setStyleSheet("font:bold 22px 'Segoe UI'")
        layout.addWidget(title)
        self.url=QLineEdit(profile.read("mcp-url"))
        self.url.setPlaceholderText("URL máy chủ MCP")
        self.token=QLineEdit(os.getenv("RINACHI_MCP_TOKEN",""))
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setPlaceholderText("Token tùy chọn")
        self.status=QLabel("Nhập địa chỉ máy chủ MCP của bạn.")
        self.tools=QComboBox()
        self.schema=QPlainTextEdit()
        self.schema.setReadOnly(True)
        self.params=QPlainTextEdit("{}")
        self.output=QPlainTextEdit()
        self.output.setReadOnly(True)
        self.connect_btn=button("Kết nối",self.connect_server,True)
        self.call_btn=button("Gọi công cụ đã chọn",self.call,True)
        self.restore=button("Mặc định",lambda:self.url.setText(profile.read("mcp-url")))
        self.save=button("Lưu URL",self.save_url)
        layout.addWidget(row(self.url,self.restore,self.save,self.connect_btn))
        layout.addWidget(row(self.token,self.tools,self.call_btn))
        layout.addWidget(self.status)
        layout.addWidget(row(QLabel("Mô tả và cấu trúc tham số"),None,QLabel("Tham số JSON")))
        layout.addWidget(row(self.schema,self.params),1)
        layout.addWidget(QLabel("Kết quả"))
        layout.addWidget(self.output,2)
        layout.addWidget(row(None,button("Đóng",self.reject)))
        self.finished_job.connect(self.finish)
        self.url.textChanged.connect(self.reset)
        self.token.textChanged.connect(self.reset)
        self.tools.currentTextChanged.connect(self.describe)
        self.reset()

    def reset(self):
        self.client=None
        self.tools.clear()
        self.schema.clear()
        self.call_btn.setEnabled(False)

    def save_url(self):
        url=self.url.text().strip()
        try:
            if url:
                validate_url(url)
            self.profile.root.mkdir(parents=True,exist_ok=True)
            atomic(self.profile.root/"mcp-url.txt",url.encode())
            self.status.setText("Đã lưu URL.")
        except (OSError,ValueError) as exc:
            self.status.setText(str(exc))

    def describe(self,name):
        if self.client and name:
            tool=self.client.tools[name]
            self.schema.setPlainText(str(tool.get("description",""))+"\n\n"+json.dumps(tool.get("inputSchema",{}),indent=2,ensure_ascii=False))

    def connect_server(self):
        self.reset()
        url,token=self.url.text().strip(),self.token.text()
        self.run(lambda:Client(url,token).connect())

    def call(self):
        name=self.tools.currentText()
        client=self.client
        try:
            data=json.loads(self.params.toPlainText())
            if not isinstance(data,dict):
                raise ValueError()
        except ValueError:
            self.status.setText("Tham số phải là một đối tượng JSON.")
            return
        if QMessageBox.question(self,"Xác nhận gọi MCP",f"Gửi tham số JSON đến công cụ {name} trên máy chủ đã kết nối?",
                                QMessageBox.Ok|QMessageBox.Cancel,QMessageBox.Cancel)==QMessageBox.Ok:
            self.run(lambda:client.call(name,data))

    def busy(self,flag):
        for control in (self.connect_btn,self.tools,self.url,self.token,self.restore,self.save,self.params):
            control.setEnabled(not flag)
        self.call_btn.setEnabled(not flag and bool(self.client and self.client.tools))

    def run(self,fn):
        self.busy(True)
        self.status.setText("Đang xử lý…")
        self.output.clear()
        def work():
            try:
                result,error=fn(),""
            except Exception as exc:
                result,error=None,str(exc) if type(exc) is ValueError else "Lỗi kết nối hoặc phản hồi MCP."
            try:
                self.finished_job.emit(result,error)
            except RuntimeError:
                pass
        Thread(target=work,daemon=True).start()

    def finish(self,result,error):
        if isinstance(result,Client):
            self.client=result
            self.tools.addItems(list(result.tools))
            self.status.setText(f"Đã kết nối · {len(result.tools)} công cụ")
        else:
            self.output.setPlainText(error or json.dumps(result,ensure_ascii=False,indent=2))
            self.status.setText("Không hoàn thành yêu cầu." if error else "Đã nhận kết quả.")
        self.busy(False)
