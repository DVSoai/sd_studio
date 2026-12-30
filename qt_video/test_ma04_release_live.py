"""Opt-in MA04 end-to-end check against five public sources using the actual windowed EXE."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import threading
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from PySide6.QtGui import QImageReader
import manga_library as lib
from manga_runtime import Runtime


def run(exe,root,i):
    runtime=Runtime(exe)
    try:
        name=["One Piece","Blue Lock","DESIRES","Anti-Gravity Boy","Bocchi"][i]
        home=runtime.catalog.call("search",[i,"",1,"en"])
        rows=runtime.catalog.call("search",[i,name,1,"en"])
        b=next((x for x in rows if x["title"].strip().casefold()==name.casefold()),rows[0])
        chapters=runtime.catalog.call("chapters",[b,"en"])
        ch=next(c for c in chapters if c["title"]=="Chương 1") if i==2 else chapters[0]
        print(i+1,"home",len(home),"search",len(rows),b["title"],"chapters",len(chapters),ch["title"],flush=True)
        stop=threading.Event()
        progress=[]
        def notify(n,total):
            progress.append(n)
            if i==2 and n>=1:stop.set()
        dest=runtime.download(root,b,ch,stop,notify)
        if i==2:
            old=lib.record(dest)
            assert old["status"]=="Đã dừng",old["status"]
            stamps={p:p.stat().st_mtime_ns for p in lib.files(dest,old)}
            stop.clear()
            dest=runtime.download(root,b,ch,stop,lambda *_:None)
            assert stamps and all(p.stat().st_mtime_ns==t for p,t in stamps.items())
            print("Resume preserved",len(stamps),flush=True)
        data=lib.record(dest)
        files=lib.files(dest,data)
        assert len(files)==data["total"]>0 and data["status"]=="Hoàn tất"
        assert files==sorted(files) and all(not QImageReader(str(x)).read().isNull() for x in files)
        assert not list(dest.glob("*.part"))
        z=root/f"{i}.cbz"
        lib.export(dest,z)
        with ZipFile(z) as archive:
            assert len(archive.namelist())==len(files) and not archive.testzip()
        print("PASS",i+1,b["title"],len(files),sum(p.stat().st_size for p in files),flush=True)
        return len(files)
    finally:
        runtime.close()


if __name__=="__main__":
    exe=Path(__file__).resolve().parents[1]/"bin"/"Release"/"SD Studio.exe"
    numbers=[int(x)-1 for x in sys.argv[1:]] or list(range(5))
    with TemporaryDirectory(prefix="ma04-live-") as tmp,ThreadPoolExecutor(2) as pool:
        jobs={i:pool.submit(run,exe,Path(tmp),i) for i in numbers}
        passed=[]
        for i,t in jobs.items():
            if t.exception():
                print("FAIL",i+1,repr(t.exception()),flush=True)
            else:passed.append(t.result())
        print("Total pages",sum(passed),"chapters",len(passed),flush=True)
        assert len(passed)==len(numbers)==len(lib.shelf(Path(tmp)))
