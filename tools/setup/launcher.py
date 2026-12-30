"""One-file PyInstaller entry point for SD Studio Setup and subsequent launches."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from PySide6.QtCore import QLockFile, QThread, Signal
from PySide6.QtWidgets import QApplication, QProgressDialog, QMessageBox
from release_engine import APP, EXTRA, Updater, Cancelled, valid_url

BUNDLE=Path(__file__).resolve().parent
SELF=Path(sys.executable).resolve()


def shortcut(root):
    ps=r"""
$w=New-Object -ComObject WScript.Shell
$s=$w.CreateShortcut((Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'SD Studio.lnk'))
$s.TargetPath=Join-Path $env:SD_INSTALL_ROOT 'SD Studio.exe'
$s.WorkingDirectory=$env:SD_INSTALL_ROOT
$s.Save()
"""
    subprocess.run([str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"),
                    "-NoProfile","-NonInteractive","-Command",ps],check=True,
                   env=dict(os.environ,SD_INSTALL_ROOT=str(root)),creationflags=subprocess.CREATE_NO_WINDOW)


def run(args,notify):
    installed=(SELF.parent/".sd-source").is_file() and SELF.name=="SD Studio.exe"
    root=Path(args.target or (SELF.parent if installed else Path(os.environ["LOCALAPPDATA"])/"Programs/SD Studio")).resolve()
    state=root/".sd-source"
    if root.exists() and not state.is_file() and any(root.iterdir()):
        raise ValueError("Vui lòng chọn thư mục cài đặt trống.")
    root.mkdir(exist_ok=True,parents=True)
    lock=QLockFile(str(root/".sd-update.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise OSError("SD Studio đang cài đặt hoặc cập nhật. Hãy thử lại sau.")
    try:
        source=args.feed or (state.read_text("utf8") if state.is_file() else
                            (BUNDLE/"endpoint.txt").read_text("utf8").strip())
        if not source:
            raise ValueError("Bản phát triển chưa có máy chủ phát hành. Chỉ dùng để thử với --feed.")
        source=valid_url(source) if "://" in source else str(Path(source).resolve())
        if not state.exists():
            state.write_text(source,"utf8")
        worker=Updater(root,(BUNDLE/"publisher.pub").read_bytes(),source,notify)
        if args.component:
            worker.component(args.component)
            return "Đã xác minh thư viện "+args.component
        msg=worker.update(args.check)
        if not installed:
            exe=root/"SD Studio.exe"
            if SELF!=exe:
                tmp=root/".launcher.tmp"
                shutil.copyfile(SELF,tmp)
                tmp.replace(exe)
            state.write_text(source,"utf8")
            if not args.no_shortcut:
                shortcut(root)
        if not args.no_launch and not args.check:
            exe=root/"app"/APP
            subprocess.Popen([str(exe)],cwd=exe.parent,env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1"))
        return msg
    finally:
        lock.unlock()


class Installer(QThread):
    progress=Signal(str,int)
    def notify(self,text,percent):
        if self.isInterruptionRequested():raise Cancelled()
        if (text,percent)!=self.previous:
            self.progress.emit(text,percent)
            self.previous=text,percent

    def run(self):
        self.previous=None
        self.code=1
        try:
            self.msg=run(self.args,self.notify)
            self.code=0
        except Cancelled:
            self.msg="Đã dừng."
            self.code=2
        except Exception as exc:
            self.msg=str(exc)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--feed")
    p.add_argument("--target")
    p.add_argument("--component",choices=EXTRA)
    for flag in ("--silent","--check","--no-launch","--no-shortcut"):
        p.add_argument(flag,action="store_true")
    args=p.parse_args()
    if args.silent:
        try:
            run(args,lambda text,percent:None)
            return 0
        except Exception as exc:
            if sys.stderr:print(exc,file=sys.stderr)
            return 1
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet("QWidget{background:#121926;color:#f5f8ff;font:14px 'Segoe UI'}"
                      "QProgressBar{background:#293551;border:0;height:10px}"
                      "QProgressBar::chunk{background:#68cfda}QPushButton{padding:6px;background:#34456a}")
    win=QProgressDialog("Đang chuẩn bị SD Studio…","Dừng",0,100)
    win.setWindowTitle("SD Studio · Cài đặt và cập nhật")
    win.setMinimumWidth(480)
    win.setAutoClose(False)
    win.setAutoReset(False)
    win.setMinimumDuration(0)
    job=Installer()
    job.args=args
    def status(msg,value):
        win.setLabelText(msg)
        win.setValue(value)
    def finish():
        job.wait()
        win.hide()
        if job.code==1:QMessageBox.warning(None,"SD Studio",job.msg)
        elif args.check and not job.code:QMessageBox.information(None,"Cập nhật SD Studio",job.msg)
        app.exit(job.code)
    job.progress.connect(status)
    job.finished.connect(finish)
    win.canceled.connect(job.requestInterruption)
    win.show()
    job.start()
    return app.exec()


if __name__=="__main__":
    sys.exit(main())
