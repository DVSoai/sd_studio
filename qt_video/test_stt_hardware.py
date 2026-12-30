"""Offline regression checks for hardware selection, isolation and fallback."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
import review_transcribe as stt


class Hardware(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.model = self.root/"models/whisper-base"
        self.model.mkdir(parents=True)
        for item in ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin"):
            (self.model/item).write_bytes(b"test")
        env = patch.dict(os.environ, {"LOCALAPPDATA":temp.name,"RINACHI_WHISPER_VARIANT":"base",
                        "SD_STT_DEVICE":"auto", "SD_FAST_STT_THREADS":""})
        env.start()
        self.addCleanup(env.stop)
        for k in ("RINACHI_WHISPER_DIR","RINACHI_WHISPER_MODELS","SD_FAST_STT_RESUME"):
            os.environ.pop(k,None)

    def test_cpu_budget(self):
        self.assertEqual([stt.cpu_threads(k) for k in (1,4,5,8,16,20,32,64)],[1,4,4,7,15,18,30,62])
        with patch.dict(os.environ,SD_FAST_STT_THREADS="3"):
            self.assertEqual(stt.cpu_threads(8),3)

    def test_memory_gate_checked_even_after_cached_probe(self):
        with patch.object(stt,"cuda_memory",side_effect=[(1537,2048),(1536,2048),(1600,2048)]), \
             patch.object(stt,"check_cuda",return_value="float32") as check:
            self.assertEqual(stt.acceleration(self.root),"float32")
            self.assertIsNone(stt.acceleration(self.root))
            self.assertEqual(stt.acceleration(self.root),"float32")
            check.assert_called_once()

    def test_no_smi_or_broken_smi_still_probes(self):
        for exc in (FileNotFoundError(),subprocess.TimeoutExpired("nvidia-smi",3)):
            with patch.object(subprocess,"run",side_effect=exc),patch.object(stt,"check_cuda",return_value=None) as check:
                self.assertIsNone(stt.acceleration(self.root))
                check.assert_called_once()

    def test_probe_timeout_and_malformed_results(self):
        for item in (subprocess.TimeoutExpired("probe",45), Mock(returncode=0,stdout="null",stderr=""),
                     Mock(returncode=0,stdout='{"compute":"int8"}',stderr=""),Mock(returncode=99,stderr="cudnn")):
            with patch.object(subprocess,"run",side_effect=[item]):
                self.assertIsNone(stt.check_cuda(self.root,self.model))

    def test_cuda_failure_discards_partial_and_retries_exact_request(self):
        src=self.root/"source.mp4"
        dest=self.root/"result.srt"
        dest.write_text("checkpoint")
        def failure(cmd,**kwargs):
            trial=cmd[-3]
            self.assertNotEqual(trial,dest)
            self.assertEqual(trial.read_text(),"checkpoint")
            trial.write_text("bad")
            kwargs["stderr"].write(b"CUDA out of memory")
            return Mock(returncode=1)
        with patch.dict(os.environ,SD_FAST_STT_RESUME="1"),patch.object(stt,"acceleration",return_value="float32"), \
                patch.object(subprocess,"run",side_effect=failure),patch.object(stt,"_recognize") as cpu:
            stt.export_stt(self.root,src,dest,"vi")
            cpu.assert_called_once_with(self.root,src,dest,"vi",False,"cpu")
            self.assertEqual(dest.read_text(),"checkpoint")

    def test_protect_existing_and_reject_source_errors(self):
        dest=self.root/"result.srt"
        dest.write_text("old")
        with self.assertRaises(FileExistsError):
            stt.export_stt(self.root,"video",dest,"vi")
        def failure(cmd,**kwargs):
            kwargs["stderr"].write(b"No audio stream")
            return Mock(returncode=1)
        with patch.object(stt,"acceleration",return_value="float16"), patch.object(subprocess,"run",side_effect=failure), \
                self.assertRaisesRegex(RuntimeError,"No audio stream"):
            stt.export_stt(self.root,"video",self.root/"new.srt","vi")

    def test_forced_cpu(self):
        with patch.dict(os.environ,SD_STT_DEVICE="cpu"),patch.object(stt,"cuda_memory") as probe:
            self.assertIsNone(stt.acceleration(self.root))
            probe.assert_not_called()
