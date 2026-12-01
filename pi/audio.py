"""Voice activity and phonetic wake helpers for 防空营长 (16k PCM)."""
from __future__ import annotations
import array
import io
import math
import re
import subprocess
import wave
from collections import deque
from functools import lru_cache
from pypinyin import Style, pinyin


# 2026-10-23 real-device Vosk logs repeatedly produced 防控营长 at 0.85–0.98.
VISION_WAKE_WORDS=('防空营长','防控营长')
VISION_WAKE_SYLLABLES=(frozenset(('fang','fan')),frozenset(('kong',)),
                       frozenset(('ying','yin')),frozenset(('zhang','zhan','zang','zan')))




@lru_cache(maxsize=512)
def _is_vision_wake_prefix(word:str):
    """The user-approved 16 combinations, using real Han-character pinyin.

    Each of the four original characters must contribute one approved syllable.
    Heteronyms keep the canonical 长/zhang while ignoring tone. ASCII pinyin,
    extra syllables and substring searches never authorize a wake.
    """
    if word in VISION_WAKE_WORDS:return True
    if len(word)!=4 or not all('\u3400'<=char<='\u9fff' or '\uf900'<=char<='\ufaff'
                              or '\U00020000'<=char<='\U000323af' for char in word):return False
    for char,allowed in zip(word,VISION_WAKE_SYLLABLES):
        readings=pinyin(char,style=Style.NORMAL,heteronym=True,strict=True)
        if len(readings)!=1 or not allowed.intersection(readings[0]):return False
    return True


def split_vision_wake(text:str):
    """Visual wake at the start only, with an optional original interjection.

    Keep the original remainder and punctuation normalization; negation in a
    following command is left intact for the command safety checks.
    """
    s=re.sub(r'[\s，。！？,.!?、;；:：]','',text.lower())
    for prefix in ('','嗯','哎','喂','嘿'):
        if s.startswith(prefix) and _is_vision_wake_prefix(s[len(prefix):len(prefix)+4]):
            return True,s[len(prefix)+4:]
    return False,s






def wav_bytes(pcm:bytes):
    f=io.BytesIO()
    with wave.open(f,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(pcm)
    return f.getvalue()


def amplify(pcm:bytes,gain:float) -> bytes:
    if gain==1: return pcm
    a=array.array('h');a.frombytes(pcm)
    return array.array('h',(max(-32768,min(32767,int(v*gain))) for v in a)).tobytes()

class VoiceActivity:
    # 每块 0.1s：6 块静音=0.6s 判定"说完了"（原 10 块=1.0s，延迟诊断后收紧）。
    # 孩子句尾停顿通常 <0.5s；若实测误截断，调到 7-8。
    def __init__(self,threshold=450,silence_chunks=6,max_chunks=180,log=None):
        self.threshold=threshold;self.silence_chunks=silence_chunks;self.max_chunks=max_chunks
        self.log=log or (lambda *a,**k:None)
        self.reset()
    def reset(self):
        self.parts=[];self.before=deque(maxlen=3);self.silence=0;self.speech_start=None
    def feed(self,chunk:bytes):
        import time
        a=array.array('h');a.frombytes(chunk[:len(chunk)//2*2])
        rms=math.sqrt(sum(v*v for v in a)/max(1,len(a)))
        voice=rms>=self.threshold
        if not self.parts:
            if not voice: self.before.append(chunk);return None
            self.parts=list(self.before);self.before.clear()
            self.speech_start=time.monotonic()
            self.log('VAD: 检测到语音开始 rms=%.0f', rms)
        self.parts.append(chunk)
        self.silence=0 if voice else self.silence+1
        # 每 0.3s（3 块）打一次静音计数，避免刷屏
        if self.silence>0 and self.silence%3==0:
            dur=time.monotonic()-self.speech_start if self.speech_start else 0
            self.log('VAD: 累计静音 %d/6 块，已录 %.1fs', self.silence, dur)
        if self.silence>=self.silence_chunks or len(self.parts)>=self.max_chunks:
            dur=time.monotonic()-self.speech_start if self.speech_start else 0
            self.log('VAD: 判定说完 总时长=%.1fs 静音块=%d/%d', dur, self.silence, self.silence_chunks)
            pcm=b''.join(self.parts);self.reset();return wav_bytes(pcm)
        return None


def find_usb_mic() -> str:
    """Stable ALSA CARD names for USB audio devices."""
    result=subprocess.run(['arecord','-l'],capture_output=True,text=True,timeout=10)
    for line in result.stdout.splitlines():
        if 'USB' not in line and 'usb' not in line: continue
        match=re.search(r'card\s+\d+:\s*([^\s]+).*device\s+(\d+):',line)
        if match: return f'plughw:CARD={match.group(1)},DEV={match.group(2)}'
    raise RuntimeError('未找到USB麦克风；运行arecord -l，或设置CAPTURE_DEVICE')
