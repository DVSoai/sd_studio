"""KH03 isolated release acceptance tests with actual streams, virtual video and subtitle files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch,Mock
import json,subprocess,sys,os,time,unittest
from PySide6.QtWidgets import QApplication,QComboBox,QPushButton
from PySide6.QtCore import Qt,QTimer,QPoint,QThreadPool
from PySide6.QtTest import QTest
from PySide6.QtGui import QImage
from media_picker import MediaPicker,ROLE
from video_library import save_merges,scan,pick_media
import rnv

release=Path(__file__).resolve().parents[1]/"bin/Release"
app=QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)

def wait(fn):
    end=time.monotonic()+15
    while not fn():
        app.processEvents()
        QTest.qWait(15)
        if time.monotonic()>end:raise AssertionError("timeout")

def shot(d,name):
    if os.getenv("SD_PICK_SHOTS"):
        dest=Path(os.environ["SD_PICK_SHOTS"])
        dest.mkdir(exist_ok=True,parents=True)
        d.grab().save(str(dest/(name+".png")))

class PickerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.env=patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=str(cls.root))
        cls.env.start()
        out=cls.root/"Output"
        show=out/"Hongguo"/"Bến cảng"
        show.mkdir(parents=True)
        cls.films=[]
        for i,color in [(1,"teal"),(2,"purple"),(3,"blue")]:
            p=show/f"Bến cảng - Tập 0{i}.mp4" if i<3 else out/"Du lịch.mp4"
            subprocess.run([release/"HongguoBridge/ffmpeg.exe","-v","error","-f","lavfi","-i",f"color=c={color}:s=320x180:r=24",
                            "-f","lavfi","-i","sine=440","-t","1","-c:v","libx264","-c:a","aac",p],check=True)
            cls.films.append(p)
        cls.audio=out/"Nhạc nền.wav"
        subprocess.run([release/"HongguoBridge/ffmpeg.exe","-v","error","-i",cls.films[0],"-vn",cls.audio],check=True)
        cls.image=out/"Tranh.png"
        im=QImage(320,180,QImage.Format_RGB32)
        im.fill(Qt.cyan)
        assert im.save(str(cls.image))
        cls.subs=[]
        for n in (1,2):
            p=out/f"Phụ đề {n}.srt"
            p.write_text(f"1\n00:00:00,010 --> 00:00:00,820\nXin chào {n}\n","utf8")
            cls.subs.append(p)
        cls.virtual=out/"Bến cảng.rnv"
        rnv.create(cls.virtual,list(map(str,cls.films[:2])))
        save_merges(cls.root,[[str(cls.virtual),*map(str,cls.films[:2])]])

    @classmethod
    def tearDownClass(cls):
        QThreadPool.globalInstance().waitForDone()
        app.processEvents()
        cls.env.stop()
        cls.tmp.cleanup()

    def dialog(self,kinds=(0,1,2),**kw):
        d=MediaPicker(None,release,kinds,**kw)
        d.setAttribute(Qt.WA_DontShowOnScreen)
        d.show()
        self.addCleanup(d.deleteLater)
        self.addCleanup(d.close)
        wait(lambda:not d.loading)
        self.assertFalse(d.errors,d.errors)
        return d

    def test_video(self):
        d=self.dialog()
        self.assertEqual(d.series.topLevelItemCount(),2)
        self.assertFalse(d.confirm.isEnabled())
        self.assertEqual(d.current["path"],self.virtual)
        wait(lambda:not d.views[0][3].pixmap().isNull())
        shot(d,"Kho-video")
        d.bulk.click()
        self.assertEqual(list(d.checked),self.films[:2])
        d.filter("loose")
        self.assertEqual(d.current["path"],self.films[-1])
        self.assertEqual(len(d.checked),2)
        t=d.views[0][0]
        pos=t.visualItemRect(t.currentItem()).center()
        QTest.mouseClick(t.viewport(),Qt.LeftButton,Qt.NoModifier,QPoint(10,pos.y()))
        self.assertEqual(len(d.checked),3)
        d.filter("merged")
        d.search[0].setText("Tập 02")
        self.assertEqual(d.current["path"],self.films[1])
        d.confirm.click()
        self.assertEqual(d.paths,list(map(str,self.films)))

    def test_tabs(self):
        d=self.dialog()
        d.bulk.click()
        for k in [1,2]:
            d.tabs.setCurrentIndex(k)
            wait(lambda:not d.loading)
            d.views[k][0].currentItem().setCheckState(0,Qt.Checked)
            shot(d,"Kho-"+str(k))
        self.assertEqual(list(d.checked),self.films[:2]+[self.audio,self.image])
        d.tabs.setCurrentIndex(0)
        d.confirm.click()
        self.assertEqual(len(d.paths),4)

    def test_single(self):
        d=self.dialog(3,single=True)
        t=d.views[3][0]
        for i in [0,1]:
            t.topLevelItem(i).setCheckState(0,Qt.Checked)
        self.assertEqual(len(d.checked),1)
        self.assertEqual(t.topLevelItem(0).checkState(0),Qt.Unchecked)
        self.assertIn("Xin chào",d.views[3][6].toPlainText())
        shot(d,"Kho-SRT")
        d=self.dialog(2)
        d.confirm.click()
        self.assertEqual(d.paths,[str(self.image)])

    def test_auto(self):
        d=self.dialog(0,auto=True,selected=[str(self.films[1])])
        d.filter("merged")
        self.assertEqual(len(d.targets()),1)
        d.bulk.click()
        d.filter("original")
        wait(lambda:not d.views[0][3].pixmap().isNull())
        shot(d,"Kho-auto")
        self.assertEqual(list(d.checked),[self.films[1],self.virtual])
        d.reject()
        self.assertFalse(d.paths)

    def drive(self,launch,select):
        from PySide6.QtWidgets import QDialog,QToolButton
        errors=[]
        def step():
            d=app.activeModalWidget()
            try:
                if isinstance(d,MediaPicker):
                    if d.loading:
                        QTimer.singleShot(20,step)
                        return
                    select(d)
                    self.assertTrue(d.confirm.isEnabled())
                    d.confirm.click()
                elif isinstance(d,QDialog):
                    shot(d,"Nguon-"+str(int("SRT" in d.windowTitle())))
                    next(b for b in d.findChildren(QToolButton) if b.text()=="Từ kho").click()
                    QTimer.singleShot(40,step)
                else:raise AssertionError(str(d))
            except Exception as exc:
                errors.append(exc)
                if d:d.reject()
        QTimer.singleShot(20,step)
        launch()
        if errors:raise errors[0]

    def test_editor(self):
        from studio_editor import Editor
        from timeline_project import TimelineProject
        p=TimelineProject("KH03")
        w=Editor(self.root/"test.rncclone",p)
        self.addCleanup(w.deleteLater)
        self.addCleanup(lambda:w.executor.shutdown(wait=True))
        self.addCleanup(lambda:w.thumbnail_pool.shutdown(wait=True))
        w.position=200
        def all_subs(d):
            for i in range(2):d.views[3][0].topLevelItem(i).setCheckState(0,Qt.Checked)
        self.drive(w.import_subtitles,all_subs)
        self.assertEqual(len(p.clips),2)
        self.assertEqual(len(w.undo_history),1)
        self.assertEqual([c.start for c in p.clips],[210,210])
        self.drive(w.import_media,lambda d:d.bulk.click())
        self.assertTrue({str(p.resolve()) for p in self.films[:2]}.issubset(p.media),p.media)
        self.assertEqual(len(w.undo_history),2)
        w.dirty=False

    def test_fast(self):
        from fast_edit import FastEdit
        from test_automation_page import Host
        w=FastEdit(Host())
        self.addCleanup(w.deleteLater)
        self.addCleanup(w.scan_pool.waitForDone)
        w.path=self.root/"sample.sdfast"
        w.setCurrentIndex(1)
        self.drive(w.shelf,lambda d:d.bulk.click())
        self.assertEqual([r["source"] for r in w.records],list(map(str,self.films[:2])))
        # Drain deferred media load and timeline thumbnails before deleting the page.
        from PySide6.QtCore import QUrl
        wait(lambda:w.player.duration()>0 and not w.scan_pool.activeThreadCount())
        w.player.stop()
        w.player.setSource(QUrl())
        app.processEvents()
        wait(lambda:not QThreadPool.globalInstance().activeThreadCount())
        w.autosave.stop()

    def test_speech(self):
        import base64
        from test_tts_page import SpeechPage,QueueButton,Shell
        from test_stt_page import RecognitionPage
        sent=[]
        w=SpeechPage(Shell(),sent.append,QueueButton)
        self.addCleanup(w.deleteLater)
        self.drive(w.from_library,lambda d:d.views[3][0].topLevelItem(0).setCheckState(0,Qt.Checked))
        payload=json.loads(base64.b64decode(sent[-1].split()[-1]))
        self.assertEqual(payload["action"],"import")
        self.assertIn(Path(payload["path"]),self.subs)
        from speech_jobs import SpeechJobs
        q=Mock()
        SpeechJobs.speak(None,q,payload)
        self.assertTrue(q.emit.call_args.kwargs["srt"])
        self.assertIn("Xin chào",q.emit.call_args.kwargs["text"])
        w=RecognitionPage(Shell(),sent.append,QueueButton)
        self.addCleanup(w.deleteLater)
        def audio(d):
            d.tabs.setCurrentIndex(1)
            wait(lambda:not d.loading)
            d.views[1][0].topLevelItem(0).setCheckState(0,Qt.Checked)
        self.drive(w.choose_library,audio)
        self.assertEqual(w.source,str(self.audio))
        from PySide6.QtCore import QUrl
        w.player.setSource(QUrl())

    def test_node(self):
        from test_automation_page import AutomationPage,Host,graph
        w=AutomationPage(Host(),self.root/"Auto")
        self.addCleanup(w.deleteLater)
        self.addCleanup(w.shutdown)
        w.edit(graph("Test","library convert"))
        n=w.g["nodes"][1]
        w.inspect(n)
        def find(cls,pred):
            return next(b for b in (w.props.itemAt(i).widget() for i in range(w.props.count())) if isinstance(b,cls) and pred(b))
        b=find(QPushButton,lambda b:b.text()=="Chọn từ kho…")
        self.drive(b.click,lambda d:d.bulk.click())
        self.assertEqual(n["value"].splitlines(),list(map(str,[self.virtual,*self.films[:2]])))
        mode=find(QComboBox,lambda b:b.findData("filter")!=-1)
        mode.setCurrentIndex(1)
        mode.activated.emit(1)
        self.assertEqual(n["options"]["selection_mode"],"filter")
        combo=find(QComboBox,lambda b:b.itemText(0)=="Tất cả bộ")
        wait(lambda:combo.count()>1)
        self.assertTrue(w.check())

    def test_missing_selection(self):
        from auto_graph import graph,ordered
        g=graph("Missing","library convert")
        g["nodes"][1]["value"]=str(self.root/"missing.mp4")
        with self.assertRaises(ValueError):ordered(g)
        d=self.dialog(0,auto=True,selected=[self.root/"missing.mp4"])
        self.assertFalse(d.checked)
        self.assertFalse(d.confirm.isEnabled())

    def test_auto_sort_and_limit(self):
        from picker_catalog import auto_paths
        from auto_worker import expand
        from auto_graph import graph,ordered
        rows=scan(self.root,0)
        for row in rows:row["time"]=row["ep"]
        self.assertEqual(auto_paths(rows,dict(category="original",query="Hongguo",limit=1)),[str(self.films[0])])
        with self.assertRaises(ValueError):auto_paths(rows,dict(category="wrong"))
        with self.assertRaises(ValueError):auto_paths(rows,dict(limit=10001))
        g=graph("Test","library convert")
        n=g["nodes"][1]
        n["value"]=str(self.audio)
        with self.assertRaises(ValueError):ordered(g)
        n["value"]="\n".join(map(str,[self.films[1],self.films[0],self.films[1]]))
        self.assertEqual([r["_src"] for r in expand(n,[{}])],list(map(str,self.films[1::-1])))

    def test_worker(self):
        from auto_graph import graph
        for mode in ("filter","selected"):
            g=graph("Test","library convert")
            node=g["nodes"][1]
            node.update(value=str(self.virtual),options=dict(selection_mode=mode,category="original",query="Tập 02",limit=1))
            output=self.root/mode
            job=dict(graph=g,output=str(output),retry=0,keep=False,skip=False)
            run=subprocess.run([sys.executable,"-B","-X","utf8",release.parents[1]/"editor/auto_worker.py"],
                        input=json.dumps(job).encode(),capture_output=True,timeout=80,env={k:v for k,v in os.environ.items() if k!="PYTHONPATH"})
            self.assertEqual(run.returncode,0,run.stdout[-440:]+run.stderr[-300:])
            path=next(output.glob("*-convert-*/*.mp4"))
            duration=float(subprocess.check_output([release/"HongguoBridge/ffprobe.exe","-v","error","-show_entries","format=duration","-of","csv=p=0",path]))
            self.assertAlmostEqual(duration,1 if mode=="filter" else 2,delta=.15)
            print(mode,path.name,duration)

if __name__=="__main__":unittest.main()
