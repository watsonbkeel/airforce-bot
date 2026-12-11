"""Constrained wake decoding proposes cloud proof, never device authority."""
import json
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pi.visibot_voice import ACK, ChineseRecognizer, CommandPipeline
from tests.test_visibot_live_capture import Decoder, LOUD, make_worker, wait_for
from tests.test_visibot_speech_v12 import wav_bytes
from tests.test_visibot_voice_busy import setup


def pipeline_for(transcribe):
    client,speech,voice=setup(Mock())
    voice.until=0
    pipeline=CommandPipeline(voice,speech,transcribe=transcribe)
    return client,speech,voice,pipeline


def test_keyword_candidate_requires_cloud_proof_before_ack_or_session():
    entered=threading.Event();release=threading.Event()
    def transcribe(wav):
        entered.set();assert release.wait(3)
        return {'text':'防空营长'}
    client,speech,voice,pipeline=pipeline_for(transcribe)
    try:
        assert pipeline.submit(wav_bytes(1.5),'防空 营长',.99,wake_candidate=True)
        assert entered.wait(1)
        assert pipeline.epoch==0 and voice.until==0 and pipeline.pending_epoch is None
        speech.say.assert_not_called();client.resolve_intent.assert_not_called()
        release.set();pipeline.workers.shutdown(wait=True)
        speech.say.assert_called_once_with(ACK)
        assert voice.until>time.monotonic()
        client.task_text.assert_not_called()
    finally:release.set();pipeline.close();client.close()


@pytest.mark.parametrize('cloud',['不要喊防空营长','我在说防空营长','打开摄像头',RuntimeError('unavailable')])
def test_forced_keyword_false_positive_has_no_local_authority(cloud):
    def transcribe(wav):
        if isinstance(cloud,Exception):raise cloud
        return {'text':cloud}
    client,speech,voice,pipeline=pipeline_for(transcribe)
    try:
        assert pipeline.submit(wav_bytes(1.5),'防空 营长',.99,wake_candidate=True)
        pipeline.workers.shutdown(wait=True)
        assert pipeline.epoch==0 and voice.until==0
        speech.say.assert_not_called();client.resolve_intent.assert_not_called();client.task_text.assert_not_called()
    finally:pipeline.close();client.close()


@pytest.mark.parametrize('condition',['echo','playing','guard','no_prefix','low_confidence','too_short','too_long','new_session'])
def test_keyword_candidate_admission_rejects_noise_playback_and_stale_mode(condition):
    cloud=Mock(return_value={'text':'防空营长'})
    client,speech,voice,pipeline=pipeline_for(cloud)
    text='[unk] 防空 营长' if condition=='no_prefix' else '防空 营长'
    confidence=.7 if condition=='low_confidence' else .99
    duration=.2 if condition=='too_short' else 19 if condition=='too_long' else 1.5
    if condition=='playing':speech.playing=True
    if condition=='guard':speech.guard_until=time.monotonic()+5
    if condition=='new_session':voice.until=time.monotonic()+10
    original=voice.until
    try:
        assert not pipeline.submit(wav_bytes(duration),text,confidence,
                                   echo=condition=='echo',wake_candidate=True)
        assert voice.until==original and pipeline.epoch==0
        cloud.assert_not_called();speech.say.assert_not_called()
    finally:pipeline.close();client.close()


def test_rejected_keyword_probes_have_a_bounded_cooldown():
    cloud=Mock(return_value={'text':'普通背景声'})
    client,speech,voice,pipeline=pipeline_for(cloud)
    try:
        assert pipeline.submit(wav_bytes(1.5),'防空 营长',.99,wake_candidate=True)
        wait_for(lambda:pipeline.wake_probe is None)
        assert not pipeline.submit(wav_bytes(1.5),'防空 营长',.99,wake_candidate=True)
        cloud.assert_called_once();speech.say.assert_not_called()
    finally:pipeline.close();client.close()


@pytest.mark.parametrize('state',['inactive','session','refresh_invitation','watched_task','pending_command'])
def test_only_inactive_listening_uses_keyword_grammar(state):
    client,speech,voice,pipeline=pipeline_for(Mock())
    if state=='session':voice.until=time.monotonic()+20
    if state=='refresh_invitation':voice.refresh_until=time.monotonic()+120
    if state=='watched_task':client.watching_task=True
    if state=='pending_command':pipeline.pending_epoch=pipeline.epoch
    try:assert pipeline.wake_only_mode() is (state=='inactive')
    finally:pipeline.close();client.close()


def test_recognizer_switches_grammar_without_sharing_partial_audio(monkeypatch):
    decoders=[]
    class Vosk:
        def __init__(self,*args):self.grammar=args[2] if len(args)>2 else None;self.resets=0;decoders.append(self)
        def SetWords(self,value):pass
        def AcceptWaveform(self,pcm):return pcm==LOUD
        def Result(self):return json.dumps({'text':'防空 营长','result':[{'conf':.99}]})
        def FinalResult(self):return json.dumps({'text':''})
        def Reset(self):self.resets+=1
    monkeypatch.setitem(sys.modules,'vosk',SimpleNamespace(KaldiRecognizer=Vosk))
    decoder=ChineseRecognizer(object())
    decoder.set_wake_only(True)
    assert decoder.feed(LOUD) is True
    assert decoder.finish()==('防空 营长',.99)
    assert decoder.wake_candidate is True
    assert len(decoders)==2 and '[unk]' in decoders[1].grammar
    assert all('停止' not in d.grammar for d in decoders if d.grammar)
    before=decoders[0].resets
    decoder.set_wake_only(False)
    assert decoders[0].resets>before
    assert decoder.finish()==('',0)
    assert decoder.wake_candidate is False


def test_keyword_endpoint_does_not_wait_for_rms_silence_or_join_prior_background():
    class Keyword(Decoder):
        wake_only=False;wake_candidate=False
        def set_wake_only(self,enabled):self.wake_only=enabled
        def feed(self,pcm):
            super().feed(pcm)
            return len(self.frames)==2
        def finish(self):
            result=super().finish();self.wake_candidate=self.wake_only
            return result
    decoder=Keyword();worker,pipeline=make_worker(decoder)
    pipeline.wake_only_mode.return_value=True
    try:
        worker.offer(LOUD);worker.offer(LOUD)
        wait_for(lambda:pipeline.submit.call_count==1)
        assert pipeline.submit.call_args.kwargs=={'echo':False,'wake_candidate':True}
        for _ in range(2):worker.offer(LOUD)
        wait_for(lambda:pipeline.submit.call_count==2)
        assert decoder.finished==[LOUD*2,LOUD*2]
    finally:worker.close()
