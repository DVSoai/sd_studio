"""Offline TT03 checks. No microphone or network access required."""
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtMultimedia import QAudioFormat, QAudioDevice
from PySide6.QtWidgets import QApplication, QDialog
from voice_recording import FMT, MonoCapture, RecordDialog
import voice_profiles as vp


def capture(kind=FMT.Int16, channels=1):
    fmt=QAudioFormat()
    fmt.setSampleRate(16000)
    fmt.setChannelCount(channels)
    fmt.setSampleFormat(kind)
    return MonoCapture(fmt)


class NoDevices(QObject):
    audioInputsChanged=Signal()

    def audioInputs(self):
        return []

    def defaultAudioInput(self):
        return QAudioDevice()


class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.path=self.root/"test.wav"
        self.devices=NoDevices()

    def dialog(self):
        d=RecordDialog(None,self.path,lambda key:QIcon(),self.devices)
        self.addCleanup(d.deleteLater)
        return d

    def test_preview_endpoint_requires_alignment_and_final_pause(self):
        import numpy as np
        from types import SimpleNamespace
        from studio_tts import preview_endpoint
        rate=24000
        x=np.full((1,rate*3),.25,dtype=np.float32)
        trace=SimpleNamespace(curr_frame_pos=75,completed_at=42)
        x[:,rate:rate+6000]=0  # mid-sentence pause
        self.assertEqual(preview_endpoint(x,rate,trace),x.shape[-1])
        x[:,rate*2:rate*2+6000]=0
        self.assertEqual(preview_endpoint(x,rate,None),x.shape[-1])
        self.assertEqual(preview_endpoint(x,rate,trace),round(2.14*rate))
        trace.curr_frame_pos=45
        self.assertEqual(preview_endpoint(x,rate,trace),x.shape[-1])

    def test_native_qt_error_codes(self):
        from PySide6.QtMultimedia import QAudio, QtAudio
        from voice_recording import audio_error
        from unittest.mock import Mock
        source=Mock()
        for group in (QAudio,QtAudio):
            source.error.return_value=group.Error.NoError
            self.assertFalse(audio_error(source))
            source.error.return_value=group.Error.OpenError
            self.assertTrue(audio_error(source))

    def test_record_switch_unplug_resume_and_limit(self):
        from PySide6.QtCore import QBuffer,QIODevice
        from PySide6.QtMultimedia import QtAudio
        from unittest.mock import Mock
        fmt=QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(FMT.Int16)
        def device(name):
            obj=Mock()
            obj.id.return_value=name.encode()
            obj.description.return_value=name
            obj.preferredFormat.return_value=fmt
            return obj
        a,b=device("one"),device("two")
        inputs=[a,b]
        self.devices.audioInputs=lambda:inputs
        self.devices.defaultAudioInput=lambda:b
        d=self.dialog()
        self.assertEqual(d.devices.currentText(),"two")
        def source(*args):
            stream=QBuffer(d)
            stream.setData(array("h",[1536]*32000).tobytes())
            stream.open(QIODevice.ReadOnly)
            obj=Mock()
            obj.start.return_value=stream
            obj.error.return_value=QtAudio.Error.NoError
            return obj
        with patch("voice_recording.QAudioSource",side_effect=source):
            d.record.click()
            self.assertFalse(d.devices.isEnabled())
            d.tick()
            self.assertFalse(d.use.isEnabled())
            d.record.click()
            self.assertEqual(d.capture.seconds,2)
            d.record.click()
            d.tick()
            self.assertTrue(d.use.isEnabled())
            self.assertEqual(d.capture.seconds,4)
            d.limit.timeout.emit()
            self.assertFalse(d.refresh.isActive())
            self.assertEqual(d.record.text(),"Ghi lại")
            d.devices.setCurrentIndex(0)
            self.assertFalse(d.use.isEnabled())
            self.assertIsNone(d.capture)
            d.record.click()
            inputs.remove(a)
            self.devices.audioInputsChanged.emit()
            self.assertIsNone(d.source)
            self.assertEqual(d.devices.currentText(),"two")
            self.assertFalse(d.use.isEnabled())
            self.assertFalse(self.path.exists())

    def test_no_input(self):
        d=self.dialog()
        self.assertFalse(d.record.isEnabled())
        self.assertIn("Không tìm thấy micro",d.status.text())
        self.assertFalse(d.use.isEnabled())

    def test_native_formats_and_stereo_downmix(self):
        for kind,code,values,result in (
                (FMT.UInt8,"B",[128,128,129,131],[0,512]),
                (FMT.Int16,"h",[-1,1,100,300],[0,200]),
                (FMT.Int32,"i",[0,0,65536,196608],[0,2]),
                (FMT.Float,"f",[.5,-.5,1.,.5],[0,24575])):
            c=capture(kind,2)
            raw=array(code,values).tobytes()
            for part in [raw[:1],raw[1:3],raw[3:]]:
                c.feed(part)
            self.assertEqual(list(c.samples),result)
            self.assertEqual(c.tail,b"")

    def test_timing_and_resume(self):
        d=self.dialog()
        c=d.capture=capture()
        c.feed(bytes(2*47999))
        d.display(7.)
        self.assertFalse(d.use.isEnabled())
        d.accept()
        self.assertFalse(self.path.exists())
        c.feed(bytes(2))
        d.display(7.)
        self.assertTrue(d.use.isEnabled())
        d.accept()
        self.assertEqual(d.result(),QDialog.Accepted)
        with wave.open(str(self.path)) as w:
            self.assertEqual(w.getparams()[:4],(1,2,16000,48000))

    def test_waveform_and_cancel(self):
        d=self.dialog()
        c=d.capture=capture()
        for i in range(120):
            c.feed(array("h",[-32768,16384]*800).tobytes())
        self.assertEqual(c.seconds,10)
        self.assertEqual(d.display(10.),100)
        self.assertEqual(len(d.waveform.levels),96)
        self.assertFalse(d.waveform.grab().isNull())
        d.reject()
        self.assertIsNone(d.capture)
        self.assertFalse(self.path.exists())

    def test_reject_unknown_format(self):
        with self.assertRaises(ValueError):MonoCapture(QAudioFormat())

    def test_clone_profile_snapshot(self):
        root=self.root/"voices"
        ref=root/"demo/reference.wav"
        ref.parent.mkdir(parents=True)
        c=capture()
        c.feed(bytes(96000))
        c.save(ref)
        with patch.object(vp,"ROOT",root):
            vp.write_profile(ref," Test ",ref)
            actual,metadata=vp.resolve_profile(ref)
            self.assertEqual(actual,ref)
            self.assertEqual(metadata["name"],"Test")
            with self.assertRaises(ValueError):vp.resolve_profile(self.root/"other/reference.wav")
            ref.with_name("profile.json").write_text("[]")
            with self.assertRaises(ValueError):vp.resolve_profile(ref)
            self.assertEqual(vp.profiles(),[])

    def test_profile_and_cache(self):
        from test_tts_page import Shell
        with patch.object(vp,"ROOT",self.root),patch.object(vp,"preference",return_value=""):
            v=vp.VoiceLibrary(Shell())
            self.addCleanup(v.deleteLater)
            ref=self.root/"profile/reference.wav"
            ref.parent.mkdir()
            c=capture()
            c.feed(bytes(96000))
            c.save(ref)
            vp.write_profile(ref,"Test",Path("source.wav"))
            v.reload()
            self.assertEqual(v.title.text(),"source.wav")
            self.assertFalse(v.save.isEnabled())
            v.name.setText("New")
            self.assertTrue(v.save.isEnabled())
            v.commit()
            v.search.setText("New")
            self.assertFalse(v.items.item(0).isHidden())
            self.assertEqual(v.current,ref)
            v.cache_key=(ref,ref.stat().st_mtime_ns,"vieneu","vi")
            v.cache_file=ref
            with patch.object(v,"play") as play:
                v.preview()
                play.assert_called_once_with(ref)
            v.reset()
            self.assertFalse(v.save.isEnabled())
            self.assertFalse(v.listen.isEnabled())
