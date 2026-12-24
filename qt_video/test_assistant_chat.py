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
