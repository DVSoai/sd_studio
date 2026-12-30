import base64
import json
import unittest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from stt_page import RecognitionPage
from studio_workspace import Workspace
from video_page import QueueButton, ACTION_DIR


class Shell:
    icons=ACTION_DIR
    icon=Workspace.icon


class RecognitionTests(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        self.commands=[]
        self.w=w=RecognitionPage(Shell(),self.commands.append,QueueButton)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(1730,943)
        w.show()
        w.receive(dict(languages=[["","Tự nhận dạng"],["vi","Tiếng Việt"]],language="",mode="online",
                       online=[["google","Google Dịch"],["gemini-web","Gemini Web"]],local=[["m2m100","M2M100"]],
                       model="small",models=dict(small=True,base=True),folder="tmp"))
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def last(self):
        return json.loads(base64.b64decode(self.commands[-1].split()[1]))

    def test_sources(self):
        w=self.w
        self.assertFalse(w.provider.isEnabled())
        w.target.setCurrentIndex(1)
        self.assertTrue(w.provider.isEnabled())
        w.provider.setCurrentIndex(1)
        w.remember()
        w.set_mode("local")
        self.assertEqual(w.provider.currentData(),"m2m100")
        w.set_mode("online")
        self.assertEqual(w.provider.currentData(),"gemini-web")
        self.assertFalse(w.models["medium"].isEnabled())
        w.receive(dict(models=dict(base=True,medium=True)))
        self.assertEqual(w.model,"base")

    def test_stt223_controls(self):
        w=self.w
        self.assertEqual(w.provider.accessibleName(),"Nguồn dịch riêng của STT")
        self.assertEqual(w.badge.accessibleName(),"Mở hàng đợi STT")
        self.assertTrue(w.result.placeholderText().startswith("Bản chép lời"))
        self.assertIn("Kho",w.pick.toolTip())
        self.assertFalse(w.pick.icon().isNull())
        self.assertFalse(w.add.icon().isNull())
        self.assertFalse(w.start.icon().isNull())
        w.receive(dict(message="Đang rà soát toàn bộ bản dịch · 51–100/140"))
        self.assertEqual(w.status.width(),228)
        w.receive(dict(message="Đang dịch · 101–140/140"))
        self.assertIn("101–140",w.status.text())

    def test_manual_extension(self):
        w=self.w
        w.source=__file__
        w.export(True)
        w.output.setText("sample.TXT")
        self.assertTrue(w.formats["txt"].isChecked())
        w.submit_button.click()
        self.assertEqual(self.last()["extension"],"txt")

    def test_export(self):
        w=self.w
        w.source=__file__
        w.export(True)
        w.formats["srt"].click()
        w.submit_button.click()
        self.assertTrue(self.commands[-1].startswith("recognize "))
        job=self.last()
        self.assertEqual(job["action"],"add")
        self.assertEqual(job["target"],"")
        self.assertTrue(job["output"].endswith(".srt"))
        w.receive(dict(error="test"))
        self.assertTrue(w.submit_button.isEnabled())
        w.export_box.reject()

    def test_result(self):
        w=self.w
        w.source=__file__
        w.receive(dict(prepare=True,partial="Good morning."))
        self.assertTrue(w.result.isReadOnly())
        w.receive(dict(text="Good morning. → Chào buổi sáng.",finished=True))
        self.assertFalse(w.result.isReadOnly())
        self.assertTrue(w.copy.isEnabled())
        w.receive(dict(jobs=[],busy=False,count=5))
        self.assertFalse(w.add.isEnabled())
        w.receive(dict(jobs=[],busy=False,count=0))
        self.assertTrue(w.add.isEnabled())

    def test_queue_controls(self):
        w=self.w
        w.open_queue()
        job=dict(id="x",name="test.wav",detail="Small · auto",output="test.srt",
                 log="",message="Sẵn sàng xử lý",state="Đang chờ")
        w.receive(dict(jobs=[job],busy=False,count=1))
        self.app.processEvents()
        w.cards["x"][5].click()
        self.assertEqual(self.last(),dict(action="one",id="x"))
        job["state"]="Đang xử lý"
        w.receive(dict(jobs=[job],busy=True,count=1))
        w.stop.click()
        self.assertEqual(self.last()["action"],"stop")
        self.assertFalse(w.cards["x"][6].isEnabled())
        w.queue_box.reject()
