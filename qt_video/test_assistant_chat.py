import base64
import unittest
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from assistant_chat import Chat

class ChatTests(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        self.shell=QWidget()
        self.shell.icon=lambda *_:QIcon()
        self.commands=[]
        self.d=Chat(self.shell,self.commands.append)
        self.d.setAttribute(Qt.WA_DontShowOnScreen)
        self.d.update_chat(dict(open=True,model="",automatic=True))
        self.app.processEvents()

    def tearDown(self):
        self.d.shutdown()
        self.shell.deleteLater()
        self.app.processEvents()

    def test_input(self):
        d=self.d
        self.assertTrue(d.auto.isHidden())
        d.prompt.setPlainText("Mở Kho video")
        QTest.keyClick(d.prompt,Qt.Key_End)
        QTest.keyClick(d.prompt,Qt.Key_Return,Qt.ShiftModifier)
        self.assertEqual(d.prompt.toPlainText(),"Mở Kho video\n")
        QTest.keyClick(d.prompt,Qt.Key_Return)
        self.assertEqual(base64.b64decode(self.commands[0].split()[2]).decode(),"Mở Kho video")
        self.assertTrue(d.busy)
        self.assertFalse(d.clear.isEnabled())
        d.stop.click()
        self.assertEqual(self.commands[-1],"chat stop")
        d.update_chat(dict(busy=False,message="Đã dừng",log="Dừng"))
        self.assertTrue(d.clear.isEnabled())
        self.assertIn("Dừng",d.logs.toPlainText())

    def test_video_commands(self):
        from studio_workspace import Workspace
        from types import SimpleNamespace
        from PySide6.QtWidgets import QGridLayout,QLabel
        v=QWidget()
        v.setAttribute(Qt.WA_DontShowOnScreen)
        v.grid=QGridLayout(v)
        v.catalog_pending=False
        v.page_label=QLabel("Trang 1")
        v.source="Huolong"
        v.queue_button=SimpleNamespace(count=3)
        v.queue_dialog=None
        v.sources={"WeTV":True}
        picked=[]
        v.show_episodes=picked.append
        v.select_source=picked.append
        v.apply_search=picked.append
        page=SimpleNamespace(video=v,chat=self.d,stack=SimpleNamespace(currentWidget=lambda:v))
        for i in range(3):
            card=QWidget()
            card.series={"title":str(i)}
            v.grid.addWidget(card,0,i)
        v.show()
        self.app.processEvents()
        def execute(action,q=""):
            Workspace.video_command(page,action,q)
        execute("status")
        self.assertIn("3 / 5",self.d.messages.itemAt(1).widget().findChildren(QLabel)[-1].text())
        execute("cards")
        execute("episodes","4")
        self.assertFalse(picked)
        execute("episodes","2")
        self.assertEqual(picked,[{"title":"1"}])
        v.catalog_pending=True
        execute("episodes","1")
        self.assertEqual(len(picked),1)
        execute("WeTV")
        execute("search","hoa")
        self.assertEqual(picked[1:],["WeTV","hoa"])
        v.close()

    def test_chat_scroll(self):
        for i in range(12):
            self.d.bubble("Xem trạng thái ứng dụng "+str(i),i%2==0)
        QTest.qWait(90)
        bar=self.d.scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(),0)
        self.assertEqual(bar.value(),bar.maximum())

    def test_confirmation(self):
        d=self.d
        d.update_chat(dict(model="LM Studio",automatic=False))
        self.assertFalse(d.auto.isHidden())
        self.assertFalse(d.auto.isChecked())
        d.update_chat(dict(busy=True,confirm="Mở Kho video"))
        self.assertFalse(d.actions.isHidden())
        d.actions.layout().itemAt(0).widget().click()
        self.assertEqual(self.commands,["chat cancel"])
        d.update_chat(dict(busy=False))
        d.minimize()
        self.assertFalse(d.launcher.isHidden())
        d.reveal()
        self.assertTrue(d.launcher.isHidden())
        d.toggle_log()
        self.assertTrue(d.drawer.isVisible())
        d.update_chat(dict(clear=True))
        self.assertEqual(d.messages.count(),0)

if __name__=="__main__":unittest.main()
