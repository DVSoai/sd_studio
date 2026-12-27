"""Release integration check. Pass a disposable test video as the first argument."""
import sys, os, tempfile, time, json, types
from pathlib import Path
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtCore import Qt
from PyInstaller.archive.readers import CArchiveReader

def main():
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root/"editor"))
    sample=Path(sys.argv[1]).resolve()
    (root/"bin/phase7").mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(dir=root/"bin/phase7"))
    print(work)
    os.environ["LOCALAPPDATA"]=str(work)
    pyz=CArchiveReader(str(root/'bin/Release/SD Studio.exe')).open_embedded_archive("PYZ.pyz")
    for name in ("edit_session","automation_page","ai_agent"):
        mod=sys.modules[name]=types.ModuleType(name)
        mod.__file__=str(root/"qt_video"/(name+".py"))
        exec(pyz.extract(name),mod.__dict__)
    from desktop_main import Desktop
    from auto_graph import graph
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    errors=[]
    def warn(parent,title,message,*args):
        print(title,message)
        errors.append(message)
        return QMessageBox.Ok
    QMessageBox.warning=QMessageBox.critical=warn
    def wait(fn,seconds=70):
        until=time.monotonic()+seconds
        while not fn() and time.monotonic()<until and not errors:
            app.processEvents()
            time.sleep(.025)
        assert fn() and not errors,(errors,fn)
    w=Desktop()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    try:
        wait(lambda:w.view)
        e=w.edit_session
        e.folder.mkdir(exist_ok=True,parents=True)
        legacy=e.folder/"old.rncclone"
        legacy.write_text(f"RINACHI-CLONE-VIDEO-1\nLegacy\n{sample}\n0\n0\n1\n","utf8")
        (e.folder/"invalid.rncclone").write_bytes(b"invalid")
        w.projects.file_command("new",str(sample))
        assert e.loading and e.loading.isVisible()
        wait(lambda:e.ready and len(w.projects.rows)==2)
        assert e.loading is None
        assert {row["name"] for row in w.projects.rows}=={"Legacy",sample.stem}
        assert e.path.parent==e.folder and w.stack.currentWidget() is w.editor_panel
        print('opened',e.info())
        w.dispatch("Auto")
        g=graph("phase7","current-project render")
        a=w.automation
        a.hydrate(g)
        assert g["nodes"][1]["value"]==str(e.path)
        assert e.last.endswith(" 0\n")
        w.dispatch("Edit Video")
        assert e.last.endswith(" 1\n")
        e.proc.write(b"close\n")
        wait(lambda:e.proc is None)
        assert not w.editor
        w.dispatch("Auto")
        g=graph("Auto project","video open-edit")
        g["nodes"][1]["value"]=str(sample)
        a.start(g,str(work/"pipeline"))
        wait(lambda:not a.active)
        print('auto',a.db['history'][0]['status'],a.db['history'][0]['message'])
        wait(lambda:e.proc and e.ready)
        assert e.path.name=="Auto.rncclone"
        print("auto opened",e.info())
        w.dispatch("Auto")
        g=graph("Render","current-project render")
        a.hydrate(g)
        a.start(g,str(work/"output"))
        wait(lambda:not a.active,180)
        row=a.db["history"][0]
        assert row["status"]=="Hoàn tất",row["message"]
        print("output",row["files"])
        assert any(Path(x).suffix==".mp4" and Path(x).stat().st_size>1000 for x in row["files"])
    finally:
        w.close()
        wait(lambda:w.ended)
    print('PASS')

if __name__=="__main__":main()
