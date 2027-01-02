"""Web service regressions. These tests never access a personal profile."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from PySide6.QtGui import QImage
from profile_store import Profile
import web_pool
import web_sessions as web


class WebCases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(web_pool.shutdown)
        self.root=Path(tmp.name)
        self.profile=Profile(self.root,self.root)
        self.profile.saved.update({"voiceover-web-browsers":"2","voiceover-web-tabs":"4"})

    def test_upload_login_does_not_block_guest_text(self):
        f=self.root/"frame.jpg"
        image=QImage(180,128,QImage.Format_RGB32)
        image.fill(0xff00ff00)
        self.assertTrue(image.save(str(f)))
        with patch.object(web.WebWindow,"admit"), patch.object(web,"run_lane",
                side_effect=[[("image_login","")],[("image_login","")],[("ok","42")]]) as run:
            for _ in range(2):
                with self.assertRaisesRegex(ValueError,"đăng nhập.*ảnh"):
                    web.reply(self.profile,web.GEM,["color"],self.root,image_paths=[f])
            self.assertEqual(web.reply(self.profile,web.GEM,["17+25"],self.root),["42"])
            self.assertEqual(run.call_count,3)

    def test_background_chromium_is_scoped(self):
        exe=self.root/"Google"/"Chrome"/"Application"/"chrome.exe"
        exe.parent.mkdir(parents=True)
        exe.touch()
        with patch.dict(os.environ,{"ProgramFiles":str(self.root)}),patch.object(subprocess,"Popen") as pop:
            for hidden,mini in [(True,True),(True,False),(False,False)]:
                web.launch(self.root/"session","about:blank",hidden,minimized=mini)
                flags=pop.call_args.args[0]
                self.assertEqual("--start-minimized" in flags,mini)
                self.assertEqual("--headless=new" in flags,hidden and not mini)
                self.assertEqual("--remote-debugging-address=127.0.0.1" in flags,hidden)
                self.assertIn("--user-data-dir="+str(self.root/"session"),flags)

    def test_images(self):
        p=self.root/"image.png"
        img=QImage(10,6,QImage.Format_RGB32)
        img.fill(0xff0000)
        self.assertTrue(img.save(str(p)))
        with patch("web_sessions.run_lane",return_value=[("ok","red")]) as m:
            self.assertEqual(web.reply(self.profile,web.GEM,["color"],self.root,image_paths=[p]),["red"])
            self.assertEqual(m.call_args.args[3],[dict(prompt="color",image_paths=[str(p.resolve())])])
            for paths in ([p]*5,["test.txt"],[self.root/"missing.jpg"]):
                with self.assertRaises(ValueError):web.checked_images(paths)
            p.write_bytes(b"fake")
            with self.assertRaises(ValueError):web.checked_images([p])
            p.write_bytes(b"0"*(8*1024**2+1))
            with self.assertRaises(ValueError):web.checked_images([p])

    def test_parallel(self):
        def process(path,key,slot,prompts,tabs,release):
            return [("ok",p) for p in prompts]
        for n in (2,3,4):
            self.profile.saved["voiceover-web-browsers"]=str(n)
            with patch("web_sessions.run_lane",side_effect=process) as m:
                prompts=list(map(str,range(17)))
                self.assertEqual(web.reply(self.profile,web.GEM,prompts,self.root),prompts)
                self.assertEqual(len({c.args[0] for c in m.call_args_list}),2)
                self.assertEqual(sum(c.args[4] for c in m.call_args_list),len(prompts))
                self.assertLessEqual(m.call_args_list[0].args[4],4)
                for call in m.call_args_list:self.assertLessEqual(len(call.args[3]),call.args[4])

    def test_challenge_blocks_replay(self):
        with patch("web_sessions.run_lane",return_value=[("verify","")]) as m:
            for _ in range(2):
                with self.assertRaisesRegex(ValueError,"xác minh"):
                    web.reply(self.profile,web.CHAT,["hi"],self.root)
            m.assert_called_once()

    def test_health(self):
        state=web.state_file(self.profile,web.GEM)
        with patch("web_sessions.time.time",return_value=10000):
            web._health(state,0,"expired")
            self.assertEqual(state.value("until/0"),0)
            for slot,status,wait in [(0,"expired",15),(0,"login",30),(1,"expired",300),(1,"quota",300),(1,"verify",300),(0,"challenge",120)]:
                web._health(state,slot,status)
                self.assertEqual(state.value(f"until/{slot}"),10000+wait)
            for n in (0,1):
                web._health(state,n,"ok")
                web._health(state,n,"network")
                self.assertEqual(state.value(f"until/{n}"),0)
                web._health(state,n,"network")
                self.assertEqual(state.value(f"until/{n}"),10000+(90 if n else 15))

    def test_login_and_logout(self):
        a,b=[web.folder(self.profile,web.CHAT,n) for n in (1,2)]
        for path in (a,b):(path/"Default").mkdir(parents=True)
        with self.assertRaises(ValueError):web.clear_session(self.profile,web.CHAT,1,True)
        with web.exclusive(b.with_suffix(".lock")),self.assertRaises(ValueError):
            web.clear_session(self.profile,web.CHAT,2,True)
        web.clear_session(self.profile,web.CHAT,2,True)
        self.assertFalse(b.exists())
        self.assertTrue(a.exists())
        web.clear_session(self.profile,web.CHAT,1)
        self.assertFalse(a.exists())

    def test_lease(self):
        closed=[]
        def opened(stack,keep):
            self.assertTrue(keep)
            stack.callback(closed.append,"closed")
            return object()
        web_pool.enable()
        with web_pool.lease(self.root,opened) as first:pass
        with web_pool.lease(self.root,opened) as second:self.assertIs(first,second)
        with self.assertRaises(ValueError):
            with web_pool.lease(self.root,opened):raise ValueError()
        self.assertEqual(closed,["closed"])

    @unittest.skipUnless(os.name=="nt","Windows IPC")
    def test_pipe(self):
        import shutil
        with patch.dict(os.environ,LOCALAPPDATA=str(self.root)),patch("web_sessions.run_lane",return_value=[("ok","pong")]) as m:
            web_pool.start_desktop(self.root,self.root)
            try:
                self.assertNotIn(web_pool._ENV,web_pool.browser_env())
                code="import web_pool; print(web_pool.forward('gemini-web',['ping'])[0])"
                result=subprocess.run([shutil.which("python"),"-B","-c",code],timeout=15,capture_output=True)
                self.assertEqual(result.stdout.strip(),b"pong",result.stderr)
                m.assert_called_once()
            finally:web_pool.stop_desktop()


class DialogCases(unittest.TestCase):
    def test_tabs_edit(self):
        from test_general_settings import Tests
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QCheckBox,QPushButton,QScrollArea
        t=Tests()
        t.setUp()
        d=t.d
        self.addCleanup(d.deleteLater)
        d.web[web.GEM]=json.dumps(dict(accounts=[1,5],lanes=[1]))
        self.assertEqual(set(d.profile_data(web.GEM)["names"]),{"1","5"})
        seen=[]
        def exercise():
            dlg=t.app.activeModalWidget()
            try:
                def click(text):next(b for b in dlg.findChildren(QPushButton) if b.text()==text and b.isVisible()).click()
                click("+ Thêm tài khoản")
                click("Bỏ chọn tất cả")
                seen.append(d.profile_data(web.GEM))
                click("Chọn tất cả")
                t.app.processEvents()
                seen.append(max(a.horizontalScrollBar().maximum() for a in dlg.findChildren(QScrollArea) if a.isVisible()))
            finally:dlg.accept()
        QTimer.singleShot(100,exercise)
        d.profiles(web.GEM)
        self.assertEqual(set(seen[0]["names"]),{"1","2","5"})
        self.assertEqual(seen[0]["lanes"],[])
        self.assertEqual(seen[1],0)
        self.assertEqual(d.profile_data(web.GEM)["lanes"],[1,2])
        self.assertEqual(d.profile_data(web.CHAT)["names"],{"1":"Tài khoản #1"})
        d.hide()
