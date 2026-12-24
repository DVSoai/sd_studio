"""Opt-in full chapter tests against public sources, outside the user library."""
import tempfile
import threading
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

root=Path(__file__).resolve().parents[1]/"bin"
if "--release" in sys.argv:
    sys.path.insert(0,str(root/"Release/qt_video"))
import manga_sources as m
import manga_library as lib
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication


def check(i):
    query=["One Piece","Blue Lock","DESIRES","Naruto","Bocchi"][i]
    home=m.search(i)
    results=m.search(i,query)
    b=next((r for r in results if r["title"]==query),results[0]) if i!=3 else results[0]
    chapters=m.chapters(b)
    c=chapters[0]
    print(i,len(home),len(results),b["title"],len(chapters),c["title"],flush=True)
    stop=threading.Event()
    def notify(n,total):
        if n==1 and total>1:
            stop.set()
    folder=lib.download(tmp,b,c,stop,notify)
    first=lib.files(folder,lib.record(folder))[0]
    stamp=first.stat().st_mtime_ns
    stop.clear()
    lib.download(tmp,b,c,stop,lambda *_:None)
    data=lib.record(folder)
    files=lib.files(folder,data)
    assert data["status"]=="Hoàn tất" and len(files)==data["total"]>0
    assert first.stat().st_mtime_ns==stamp
    assert all(QImageReader(str(x)).canRead() for x in files)
    print("PASS",m.NAMES[i],len(files),sum(x.stat().st_size for x in files),flush=True)


if __name__=="__main__":
    app=QApplication([])
    tmp=Path(tempfile.mkdtemp(prefix="manga-live-",dir=root))
    print(tmp)
    with ThreadPoolExecutor(3) as pool:
        tests=[pool.submit(check,i) for i in (list(map(int,filter(str.isdigit,sys.argv[1:]))) or range(5))]
        for job in tests:
            if job.exception():
                print("ERROR",job.exception())
        assert all(not t.exception() for t in tests)

