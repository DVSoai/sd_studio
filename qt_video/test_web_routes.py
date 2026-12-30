import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from profile_store import Profile
from web_sessions import folder, reply, GEM, CHAT
from translation_engine import translate, comic, dubbing, parse


class Routing(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.profile = Profile(self.root,self.root)
        self.profile.saved["ai-"+CHAT+"-profiles"] = json.dumps(dict(names={"1":"a","2":"b","3":"c"},paused=[2],lanes=[1]))
        for i in (1,2,3):
            (folder(self.profile,CHAT,i)/"Default").mkdir(parents=True)

    def test_partial_quota(self):
        seen = []
        def run(path,key,n,prompts,tabs,release):
            seen.append((n,prompts))
            if n==1:
                return [("ok","A"),("quota","")]
            if n==3:
                return [("expired","")]
            return [("ok","B")]
        with patch("web_sessions.run_lane",run):
            self.assertEqual(reply(self.profile,CHAT,["a","b"],self.root),["A","B"])
            self.assertEqual(seen,[(1,["a","b"]),(3,["b"]),(0,["b"])])
            seen.clear()
            self.assertEqual(reply(ProfileWith(self.profile),CHAT,["b"],self.root),["B"])
            self.assertEqual(seen,[(0,["b"])])  # expired and exhausted accounts are cooling down

    def test_rotation(self):
        with patch("web_sessions.run_lane",return_value=[("ok","yes")]) as lane:
            for i in (1,3,1):
                reply(self.profile,CHAT,["x"],self.root)
                self.assertEqual(lane.call_args.args[2],i)

    def test_challenge(self):
        with patch("web_sessions.run_lane",return_value=[("challenge","")]) as lane:
            with self.assertRaisesRegex(ValueError,"xác minh"):
                reply(self.profile,CHAT,["x"],self.root)
            self.assertEqual(lane.call_count,1)

    def test_paths(self):
        self.assertEqual(folder(self.profile,GEM,1).name,GEM)
        self.assertEqual(folder(self.profile,CHAT,2).name,CHAT+"-2")
        self.assertEqual(folder(self.profile,CHAT,0).name,CHAT+"-guest-1")
        with self.assertRaises(ValueError):
            folder(self.profile,"../test",2)

    def test_fallback(self):
        job=dict(rows=["a","b"],target="vi",routes=[dict(id=CHAT),dict(id="google")],apiSize=2,webSize=1)
        with patch("translation_engine.reply",return_value=['{"translations":["A"]}','{"translations":[]}']),patch("translation_engine.google",return_value=["C","D"]):
            result=translate(self.profile,job,self.root)
            self.assertEqual(result["lines"],["C","D"])
            self.assertEqual(len(result["messages"]),1)
        with self.assertRaises(ValueError):
            parse('{"translations":["x"]}',2)
        self.assertEqual(parse('JSON\n{"translations":["x"]}',1),["x"])

    def test_glossary(self):
        job=dict(rows=["Max went to Maxine","你好小王"],source="vi",target="vi",glossary="Max => Nam\n小王 => Vương")
        self.assertEqual(comic(self.profile,job,self.root)["lines"],["Nam went to Maxine","你好Vương"])

    def test_dubbing(self):
        job=dict(rows=["♪ A","B"],target="vi",source="en",mode="online",cast=True,available={CHAT:dict(id=CHAT)})
        self.profile.saved["voiceover-story-review"]="1"
        with patch("translation_engine.reply",side_effect=[['{"translations":["C"]}'],['{"translations":["D"]}']]) as mock:
            self.assertEqual(dubbing(self.profile,job,self.root)["lines"],["♪ A","D"])
            self.assertIn("[NAM]",mock.call_args_list[0].args[2][0])


def ProfileWith(profile):
    copy = Profile(profile.ini.parent.parent,profile.ini.parent.parent)
    copy.saved.update(profile.saved)
    return copy
