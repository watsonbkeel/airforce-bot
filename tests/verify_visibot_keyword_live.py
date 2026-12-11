"""Manual Pi replay: real Vosk and optional ASR, test-only output/device doubles.

Never loads GPIO/camera controls or plays an acoustic wake. No credentials or
ambient transcription is printed. Invoke explicitly; pytest does not run this.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time
import wave


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--env',type=Path,required=True)
    parser.add_argument('--cloud',action='store_true')
    parser.add_argument('--expect-inactive',action='store_true')
    parser.add_argument('audio',type=Path,nargs='+')
    args=parser.parse_args()
    args.root=args.root.resolve()
    sys.path.insert(0,str(args.root));os.chdir(args.root)
    from pi.visibot_voice import ChineseRecognizer,CommandPipeline,VisualVoice,DeviceASR,ACK,load_env
    from pi.visibot_capture import LiveLocalDecoder
    import vosk
    load_env(args.env);vosk.SetLogLevel(-1)
    model=vosk.Model(os.environ['VOSK_ZH_PATH'])
    class NoDevice:
        watching_task=False
        def poll_terminal(self):return False
        def resolve_intent(self,*a,**k):raise AssertionError('device action forbidden in replay')
        def task_text(self,*a,**k):raise AssertionError('device action forbidden in replay')
        def execute(self,*a,**k):raise AssertionError('device action forbidden in replay')
    class SilentSpeech:
        playing=False;guard_until=0.;epoch=0
        def __init__(self):self.messages=[]
        def say(self,text):self.messages.append(text)
        def clear_pending(self):self.epoch+=1
        def interrupt(self):pass
    for path in args.audio:
        speech=SilentSpeech();voice=VisualVoice(client=NoDevice(),speak=speech.say)
        asr=DeviceASR() if args.cloud else None
        cloud_calls=[]
        def transcribe(wav):
            cloud_calls.append(len(wav))
            if asr is None:raise AssertionError('unexpected ASR attempt on negative sample')
            return asr(wav)
        pipeline=CommandPipeline(voice,speech,transcribe=transcribe)
        decoder=ChineseRecognizer(model)
        local=LiveLocalDecoder(decoder,pipeline)
        with wave.open(str(path),'rb') as source:
            assert (source.getnchannels(),source.getsampwidth(),source.getframerate())==(1,2,16000)
            pcm=source.readframes(source.getnframes())
        # Pad only real source silence. Frames stay ordered and are never sent
        # to the device speaker, motion controller or TTS service.
        pcm=b'\0'*9600+pcm+b'\0'*38400
        started=time.monotonic()
        try:
            for offset in range(0,len(pcm),3200):
                frame=pcm[offset:offset+3200]
                if len(frame)!=3200:break
                local.offer(frame)
                deadline=time.monotonic()+3
                while not local.idle and time.monotonic()<deadline:time.sleep(.001)
                assert local.idle,'decoder did not drain bounded replay frame'
            deadline=time.monotonic()+35
            while pipeline.wake_probe is not None and time.monotonic()<deadline:time.sleep(.02)
            assert pipeline.wake_probe is None,'ASR wake probe did not settle'
            result={'file':path.name,'cloud_enabled':args.cloud,'cloud_calls':len(cloud_calls),
                'acknowledged':speech.messages==[ACK],'spoken_count':len(speech.messages),
                'session_open':voice.until>time.monotonic(),'wall_seconds':round(time.monotonic()-started,3),
                'decoder':local.metrics.snapshot(),'admission':pipeline.metrics.snapshot(),'device_actions':0}
            if args.cloud and not args.expect_inactive:
                assert result['acknowledged'] and result['session_open'] and len(cloud_calls)==1,result
            else:
                assert not speech.messages and voice.until==0,result
                if not args.cloud:assert not cloud_calls,result
            print(json.dumps(result,ensure_ascii=False),flush=True)
        finally:
            local.close();pipeline.close()
            if asr is not None:asr.close()


if __name__=='__main__':main()
