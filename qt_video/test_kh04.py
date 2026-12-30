"""Local playback tests. Run in a separate process with Qt Multimedia and FFmpeg."""
import os
import time
import unittest
import subprocess
import tempfile
import statistics
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt,QTimer,QPoint,QThreadPool
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtMultimedia import QAudioBufferOutput,QMediaPlayer
import rnv
import rnv_player as rp

app=QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)

def wait(check,timeout=10):
    end=time.monotonic()+timeout
    while not check():
        from PySide6.QtCore import QEventLoop
        loop=QEventLoop()
        QTimer.singleShot(8,loop.quit)
        loop.exec()
        if time.monotonic()>end:
            raise AssertionError(f"Timeout at line {check.__code__.co_firstlineno}")

def snap(p,name):
    dest=os.getenv("KH04_SHOTS")
    if dest:
        Path(dest).mkdir(exist_ok=True,parents=True)
        p.grab().save(str(Path(dest)/(name+".png")))

class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.base=Path(cls.tmp.name)
        cls.files=[]
        for i,color in enumerate(("red","blue","lime")):
            path=cls.base/f"Kiểm tra - Tập {i+1}.mp4"
            subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i",
                            f"color={color}:size=320x180:rate=25","-f","lavfi","-i",
                            f"sine=frequency={330+220*i}:sample_rate=48000,volume=0.04",
                            "-t","1.6","-c:v","libx264","-c:a","aac",str(path)],check=True)
            cls.files.append(str(path))
        cls.path=cls.base/"Kiểm tra - Ghép 3 tập.rnv"
        rnv.create(cls.path,cls.files)

    @classmethod
    def tearDownClass(cls):
        QThreadPool.globalInstance().waitForDone()
        app.processEvents()
        cls.tmp.cleanup()

    def open(self,path=None):
        p=rp.Player(path=path or self.path)
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.close)
        p.setAttribute(Qt.WA_DontShowOnScreen)
        p.volume.setValue(8)
        p.show()
        wait(lambda:p.active and p.active.ready and p.position>0)
        return p

    def test_visible_boundary(self):
        """Time painted frames. A standby decoder can emit PTS zero seconds early."""
        import player_controls
        from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
        rendered = [{} for _ in self.files]
        ended = {}
        owner = []

        class ObservedVideo(QGraphicsVideoItem):
            def paint(item, painter, option, widget=None):
                frame = item.videoSink().videoFrame()
                super().paint(painter, option, widget)
                if not owner or not frame.isValid() or frame.startTime() < 0:
                    return
                p = owner[0]
                if p.active and p.active.item is item and p.index >= 0:
                    rendered[p.index].setdefault(frame.startTime(), time.perf_counter())

        def on_status(player, channel, index, status):
            if (status == QMediaPlayer.EndOfMedia and channel.player is player
                    and channel.owner.active is channel):
                ended[index] = time.perf_counter()

        def trace(channel):
            player = QMediaPlayer(channel)
            i = channel.index
            player.mediaStatusChanged.connect(lambda status: on_status(player, channel, i, status))
            return player

        with patch.object(player_controls, "QGraphicsVideoItem", ObservedVideo), \
                patch.object(rp, "QMediaPlayer", side_effect=trace) as factory:
            for key in ("LoadedMedia", "BufferedMedia", "EndOfMedia"):
                setattr(factory, key, getattr(QMediaPlayer, key))
            p = self.open()
            owner.append(p)
            wait(lambda: not p.running and p.position == p.total)
            for i in range(len(self.files)-1):
                current, following = rendered[i:i+2]
                self.assertTrue(current and following, (i, len(current), len(following)))
                self.assertIn(i, ended)
                last = current[max(current)]
                first = following[min(following)]
                before = (ended[i] - last) * 1000
                after = (first - ended[i]) * 1000
                print(f"paint {i+1}->{i+2} ms: {before+after:.1f} "
                      f"(to EOF {before:.1f}, from EOF {after:.1f}), "
                      f"PTS us {max(current)}->{min(following)}", flush=True)
                self.assertGreater(max(current), 1400000)
                self.assertLessEqual(min(following), 80000)
                self.assertGreater(first, last)
                self.assertLess(first-last, .50)

    def test_av(self):
        frames=[[] for _ in self.files]
        buffers=[[] for _ in self.files]
        colors={}
        presentation=[[] for _ in self.files]
        frequencies=[[] for _ in self.files]
        start=time.monotonic()
        real=rp.QMediaPlayer
        def trace(channel):
            player=real(channel)
            output=QAudioBufferOutput(player)
            player.setAudioBufferOutput(output)
            # C++ signal spies avoid calling Python from Qt's realtime audio thread.
            from PySide6.QtTest import QSignalSpy
            pcm=QSignalSpy(output.audioBufferReceived)
            video=QSignalSpy(channel.item.videoSink().videoFrameChanged)
            i=channel.index
            cursor=[0,0]
            def collect():
                if channel.player is not player or channel is not channel.owner.active:
                    return
                elapsed=time.monotonic()-start
                for idx,(spy,dest) in enumerate(((pcm,buffers[i]),(video,frames[i]))):
                    while cursor[idx]<spy.count():
                        sample=spy.at(cursor[idx])[0]
                        cursor[idx]+=1
                        if not sample.isValid():
                            continue
                        dest.append((elapsed,sample.startTime()/1e6))
                        if idx:
                            presentation[i].append((player.position(),sample.startTime()/1000))
                        else:
                            # Read actual mono PCM to distinguish the three tones.
                            fmt=sample.format()
                            import struct
                            code={"Int16":"h","Int32":"i","Float":"f"}.get(fmt.sampleFormat().name)
                            if code and sample.frameCount()>256:
                                samples=struct.unpack("<"+str(sample.sampleCount())+code,bytes(sample.constData()))[::fmt.channelCount()]
                                crossing=sum(x<=0<y for x,y in zip(samples,samples[1:]))
                                frequencies[i].append(crossing*fmt.sampleRate()/len(samples))
                        if idx and i not in colors:
                            colors[i]=sample.toImage().pixelColor(20,20).getRgb()[:3]
            timer=QTimer(player,interval=7)
            timer.timeout.connect(collect)
            timer.start()
            return player
        with patch.object(rp,"QMediaPlayer",side_effect=trace) as mock:
            mock.LoadedMedia=real.LoadedMedia
            mock.BufferedMedia=real.BufferedMedia
            mock.EndOfMedia=real.EndOfMedia
            p=self.open()
            wait(lambda:p.staged and p.channels[1].ready)
            standby=p.staged
            self.assertEqual(p.index,0)
            self.assertTrue(p.channels[1].audio.isMuted())
            self.assertNotEqual(standby.playbackState(),real.PlayingState)
            wait(lambda:p.index==1)
            self.assertIs(p.player,standby)
            wait(lambda:p.position>2100)
            p.reveal()
            snap(p,"player")
            wait(lambda:not p.running and p.position==p.total)
            self.assertEqual(p.index,2)
            self.assertEqual(p.slider.value(),p.total)
            self.assertEqual([max(range(3),key=colors[i].__getitem__) for i in range(3)],[0,2,1])
            for i,(v,a) in enumerate(zip(frames,buffers)):
                self.assertGreater(len(v),20)
                self.assertGreater(len(a),30)
                # Difference between video and decoded PCM arrival clocks at matching PTS.
                drift=[abs((tv-pts)-(ta-ts))*1000 for tv,pts in v[2:-2]
                       for ta,ts in [min(a,key=lambda x:abs(x[1]-pts))]]
                print("episode",i+1,"frames",len(v),"audio",len(a),"median delta ms",round(statistics.median(drift),1),
                      "first PTS",v[0][1],a[0][1],"rgb",colors[i],flush=True)
                # PCM is emitted before the device buffer. Its delivery lead is
                # not speaker latency. Verify content, timestamps and media clock.
                self.assertAlmostEqual(v[0][1],a[0][1],delta=.04)
                self.assertAlmostEqual(v[-1][1]+.04,a[-1][1]+1024/48000,delta=.045)
                self.assertAlmostEqual(statistics.median(frequencies[i]),330+i*220,delta=47)
                clock_delta=[abs(position-stamp) for position,stamp in presentation[i][2:-2]]
                print("median media clock delta ms",statistics.median(clock_delta),"tone Hz",statistics.median(frequencies[i]),flush=True)
                self.assertLessEqual(statistics.median(clock_delta),80)
                if i:
                    delta=1000*(v[0][0]-frames[i-1][-1][0])
                    print("inter-frame at boundary ms",round(delta,1),flush=True)
                    self.assertLess(delta,500)
            p.pause_resume()
            wait(lambda:p.index==0 and 0<p.position<1200)
            self.assertTrue(p.running)

    def test_seek(self):
        p=self.open()
        p.pause_resume()
        p.rate.setCurrentIndex(3)
        p.volume.setValue(35)
        p.toggle_mute()
        for i in [1,2,0,2,1]:
            p.seek(p.starts[i]+480)
        wait(lambda:p.active.ready and p.pending is None)
        QTest.qWait(230)
        self.assertEqual(p.index,1)
        self.assertFalse(p.running)
        self.assertTrue(p.audio.isMuted())
        self.assertEqual(p.player.playbackRate(),1.25)
        self.assertAlmostEqual(p.audio.volume(),.35,places=2)
        self.assertAlmostEqual(p.position,2080,delta=90)
        self.assertTrue(p.active.item.videoSink().videoFrame().isValid())
        p.toggle_mute()
        self.assertFalse(p.audio.isMuted())
        self.assertTrue(all(c.audio.isMuted() for c in p.channels if c!=p.active))
        p.jump(-1)
        wait(lambda:p.active.ready)
        p.slider.setSliderDown(True)
        p.slider.setSliderPosition(3800)
        QTest.qWait(130)
        p.slider.setSliderDown(False)
        wait(lambda:p.index==2 and p.pending is None)
        self.assertFalse(p.running)
        p.pause_resume()
        wait(lambda:p.position>=4100)
        p.seek(0)
        wait(lambda:p.index==0 and p.active.ready)
        self.assertTrue(p.running)
        p.full()
        self.assertTrue(p.isFullScreen())
        self.assertTrue(p.exit_full.isVisible())
        p.full()
        self.assertFalse(p.isFullScreen())

    def test_single(self):
        p=self.open(self.files[0])
        self.assertEqual(len(p.channels),1)
        self.assertTrue(p.episode.isHidden())
        self.assertEqual(p.badge.text(),"MP4")
        self.assertFalse(p.next.isEnabled())
        QTest.mouseClick(p.stage.viewport(),Qt.LeftButton)
        wait(lambda:not p.running)
        QTest.mouseClick(p.slider,Qt.LeftButton,pos=QPoint(p.slider.width()*3//4,9))
        wait(lambda:abs(p.position-1200)<80)
        self.assertFalse(p.running)
        p.resize(680,420)
        QTest.qWait(130)
        snap(p,"compact")
        self.assertLess(p.fs.mapTo(p.panel,QPoint(33,0)).x(),p.panel.width())
        p.close()
        self.assertFalse(p.player)

    def test_early_preload(self):
        # A clip longer than the previous five-second preload threshold.
        file=self.base/"intro.mp4"
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i",
                        "color=orange:s=320x180:r=24","-t","12","-c:v","libx264",str(file)],check=True)
        path=self.base/"long.rnv"
        rnv.create(path,[str(file),self.files[0]])
        p=self.open(path)
        wait(lambda:p.channels[1].ready)
        self.assertLess(p.position,7000)
        print("next loaded at",p.position,"of 12000 ms",flush=True)
        p.seek(11600)
        wait(lambda:p.index==1 and p.position>12000)
        self.assertFalse(p.audio.isMuted())
        self.assertTrue(p.player.hasAudio())

    def test_missing_and_close(self):
        p=rp.Player(path=self.base/"missing.rnv")
        self.addCleanup(p.deleteLater)
        wait(lambda:not p.running)
        self.assertEqual(p.toggle.accessibleName(),"Thử lại")
        p.close()
        p=rp.Player(path=self.path)
        p.close()
        app.processEvents()
        self.assertTrue(p.closed)
        self.assertFalse(p.channels)

    def test_change_after_preload(self):
        import shutil
        clips=[]
        for i,source in enumerate(self.files):
            p=self.base/f"change-{i}.mp4"
            shutil.copyfile(source,p)
            clips.append(str(p))
        path=self.base/"changes.rnv"
        rnv.create(path,clips)
        p=self.open(path)
        p.pause_resume()
        wait(lambda:p.channels[1].ready)
        # The third file is indexed but is not yet bound to a decoder.
        original=Path(clips[2])
        original.rename(original.with_suffix(".bak"))
        p.jump(1)
        wait(lambda:any(c.error for c in p.channels))
        self.assertEqual(p.index,1)
        self.assertFalse(p.active.error)
        p.jump(1)
        wait(lambda:p.active.error)
        self.assertIn("tập 3",p.hint.text())
        self.assertFalse(p.running)
        original.with_suffix(".bak").rename(original)
        p.pause_resume()
        wait(lambda:p.running and p.index==2 and p.position>p.starts[2])
        self.assertFalse(p.active.error)

    def test_inactive_controls(self):
        p=self.open()
        p.hide_controls()
        self.assertTrue(p.panel.isHidden())
        p.reveal()
        self.assertTrue(p.panel.isVisible())
        p.slider.setSliderDown(True)
        p.hide_controls()
        self.assertTrue(p.panel.isVisible())
        p.slider.setSliderDown(False)
        p.player.pause()
        p.stage.click.stop()
        QTest.mouseDClick(p.stage.viewport(),Qt.LeftButton)
        self.assertTrue(p.isFullScreen())
        self.assertFalse(p.stage.click.isActive())
        QTest.keyClick(p,Qt.Key_Escape)
        self.assertFalse(p.isFullScreen())
        self.assertFalse(p.closed)

    def test_entry(self):
        from video_library import Library
        from media_picker import MediaPicker
        from fast_edit import FastEdit
        from types import SimpleNamespace
        with patch("rnv_player.play_video") as play:
            host=SimpleNamespace(current=lambda:[dict(path=self.path)])
            Library.play(host)
            play.assert_called_once_with(host,self.path)
            host=SimpleNamespace(current=dict(path=Path(self.files[0])),kind=0)
            MediaPicker.play(host)
            play.assert_called_with(host,Path(self.files[0]))
            host=SimpleNamespace(queue=SimpleNamespace(row=lambda item:0),records=[dict(result=self.files[0])])
            FastEdit.play_result(host,None)
            play.assert_called_with(host,self.files[0],modal=False)

if __name__=="__main__":unittest.main(verbosity=2)
