import base64
import json
import unittest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from tts_page import SpeechPage
from studio_workspace import Workspace
from video_page import QueueButton, ACTION_DIR


class Shell:
    icons=ACTION_DIR
    icon=Workspace.icon


class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        self.commands=[]
        self.w=w=SpeechPage(Shell(),self.commands.append,QueueButton)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(1730,943)
        w.show()
        voices={"vieneu":[["a","Adam"],["b","Thảo"]],"edge":[["e","My"]],
                "google":[["google:vi","Tiếng Việt"]],"capcut-web":[["c","Mai"]]}
        w.receive(dict(catalog=voices,selected={},speed=100,models=[["vieneu","VieNeu"]],
                       model="vieneu",languages=[["en","English"]],language="en",
                       engine="local",capcut="capcut-web",edgeLoaded=False,accepted=False,folder="tmp",
                       filename="sd",format="WAV"))
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def last(self):
        return json.loads(base64.b64decode(self.commands[-1].split()[1]))

    def test_tuning_roundtrip(self):
        from PySide6.QtWidgets import QCheckBox, QSlider, QPushButton
        w = self.w
        self.assertFalse(w.options()["normalize"])
        w.tune()
        d = w.tuning_dialog
        self.assertEqual(len(d.findChildren(QSlider)), 7)
        d.findChild(QCheckBox).click()
        d.findChild(QSlider).setValue(110)
        d.accept()
        self.assertTrue(w.options()["normalize"])
        self.assertEqual(w.options()["tuning"][0], 110)
        w.tune()
        d = w.tuning_dialog
        next(b for b in d.findChildren(QPushButton) if b.text()=="Về mặc định").click()
        d.accept()
        self.assertFalse(w.options()["normalize"])
        self.assertEqual(w.options()["tuning"], [100,100,0,0,0,0,0])

    def test_milestones(self):
        from tts_page import export_milestone
        messages = ["Đang tải", "Đang kết nối", "Đang tạo giọng", "Đã tạo xong đoạn 2/3",
                    "Đã tổng hợp xong", "Đang áp dụng cao độ giọng", "Đang cân chỉnh", "Đang chuyển đổi"]
        self.assertEqual(list(map(export_milestone,messages)), [5,12,22,58,78,83,89,94])

    def test_preserve(self):
        w=self.w
        w.editor.setPlainText("Xin chào.")
        w.voices.setCurrentIndex(1)
        w.choose()
        self.assertEqual(self.last()["source"],"vieneu")
        self.assertEqual(self.last()["voice"],"b")
        for i,voice in enumerate(["e","c","google:vi","b"]):
            w.tabs[i].click()
            self.assertEqual(w.options()["voice"],voice)
        self.assertEqual(w.editor.toPlainText(),"Xin chào.")

    def test_srt(self):
        w=self.w
        w.receive(dict(text="1\n00:00:00,000 --> 00:00:02,000\nMột",srt=True))
        w.plain()
        self.assertEqual(self.last()["action"],"plain")
        w.receive(dict(text="Một",srt=False))
        self.assertFalse(w.srt)
        self.assertEqual(w.editor.toPlainText(),"Một")

    def test_queue(self):
        w=self.w
        w.open_queue()
        self.assertFalse(w.run.isEnabled())
        job=dict(id="test",name="sd.wav",detail="Adam · 42 ký tự\nsd.wav\nXin chào",
                 output="sd.wav",log="",message="Sẵn sàng xử lý",state="Đang chờ")
        def show(state):
            job["state"]=state
            w.receive(dict(jobs=[job],busy=state=="Đang xử lý",count=int(state!="Hoàn tất")))
            self.app.processEvents()
            return w.cards["test"]
        frame,state,activity,bar,result,start,remove=show("Đang chờ")
        start.click()
        self.assertEqual(self.last(),dict(action="one",id="test"))
        show("Đang xử lý")
        self.assertFalse(remove.isEnabled())
        self.assertEqual(bar.maximum(),0)
        self.assertTrue(w.stop.isEnabled())
        for status in ["Đã dừng","Lỗi"]:
            show(status)
            self.assertTrue(start.isEnabled())
        show("Hoàn tất")
        self.assertFalse(w.run.isEnabled())
        self.assertTrue(result.isVisible())
        self.assertTrue(start.isHidden())
        self.assertEqual(w.badge.count,0)
        self.assertEqual(bar.value(),100)
        remove.click()
        self.assertEqual(self.last(),dict(action="remove",id="test"))
        w.receive(dict(jobs=[],busy=False,count=0))
        self.assertFalse(w.cards)
        w.queue_box.reject()

    def test_snapshot(self):
        w=self.w
        w.editor.setPlainText("Văn bản một")
        preset=[110,80,2,3,-2,20,30]
        w.tuning=preset.copy()
        w.normalize=True
        w.open_export()
        w.fmt.setCurrentText("MP3")
        w.enqueue.click()
        w.editor.setPlainText("Văn bản hai")
        w.tuning[:]=[90,75,-2,-3,2,10,40]
        w.normalize=False
        self.assertEqual(self.last()["text"],"Văn bản một")
        self.assertEqual(self.last()["tuning"],preset)
        self.assertTrue(self.last()["normalize"])
        self.assertEqual(self.last()["format"],"MP3")
        w.receive(dict(finished=False,message="Lỗi"))
        self.assertTrue(w.enqueue.isEnabled())
        w.export_box.reject()
