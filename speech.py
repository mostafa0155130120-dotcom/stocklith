"""Offline Egyptian dictation. Transcripts are drafts and never submitted here."""
import io, wave, subprocess, tempfile, threading, re
from pathlib import Path
from fastapi import HTTPException
import numpy as np

guard=threading.Lock()
def prepare(raw):
    with wave.open(io.BytesIO(raw)) as w:
        pcm=w.readframes(w.getnframes())
        if len(pcm)!=w.getnframes()*2:raise HTTPException(400,'التسجيل ناقص، جرّب تاني.')
        samples=np.frombuffer(pcm,dtype='<i2').astype(np.float32)/32768
    if len(samples)<6400:raise HTTPException(400,'التسجيل قصير، اتكلم بعد ظهور مؤشر الصوت.')
    samples-=samples.mean()
    blocks=samples[:len(samples)//320*320].reshape(-1,320)
    levels=np.sqrt((blocks**2).mean(axis=1))
    peak=np.percentile(levels,98)
    quiet=np.percentile(levels,10)
    if peak<.002 or peak<quiet*1.4:raise HTTPException(400,'الصوت ضعيف أو فيه دوشة مستمرة. قرّب الميكروفون وجرب تاني.')
    active=np.where(levels>max(.001,peak*.09))[0]
    samples=samples[max(0,active[0]*320-4800):active[-1]*320+8000]
    gain=min(20,.85/max(.001,np.percentile(abs(samples),99.98)))
    samples=np.pad(np.clip(samples*gain,-1,1),(4000,8000))
    return (samples*32767).astype('<i2').tobytes()
def recognize(raw,ai,home):
    data=prepare(raw)
    large=(ai/'turbo.bin').exists()
    model=ai/('turbo.bin' if large else 'whisper.bin')
    if not guard.acquire(blocking=False):raise HTTPException(409,'في تسجيل بيتحوّل دلوقتي، جرّب بعد ثواني.')
    try:
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            path=Path(tmp)/'voice.wav'
            with wave.open(str(path),'wb') as f:
                f.setparams((1,2,16000,0,'NONE','none'))
                f.writeframes(data)
            # Whisper's encoder uses 50 frames/s. Keep margin around short commands.
            frames=min(1500,max(640,len(data)//640+160))
            subprocess.run([ai/'whisper-cli.exe','-m',model,'-f',path,'-l','ar','-t','6','-otxt','-nt','-np','-ac',str(frames),'-bs','2','-of',Path(tmp)/'words'],timeout=150,check=True,creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            raw_text=(Path(tmp)/'words.txt').read_text('utf8').strip()
    except (OSError,subprocess.SubprocessError):
        raise HTTPException(503,'تعذر تشغيل موديل الصوت المحلي. جرّب تسجيل أقصر.')
    finally:guard.release()
    text=re.sub(r'\s+',' ',raw_text).strip()
    if not text or re.fullmatch(r'[\[(].*[\])]|.*(?:شكرا على المشاهدة|اشتركوا في القناة).*',text):
        raise HTTPException(400,'مفيش كلام واضح في التسجيل. جرّب تاني.')
    text=re.sub(r'^و?عند\s+ي(?=[ء-ي])','عندي ',text)
    text=re.sub(r'\b(?:اين دي|عن دي|عن دى)\b','عندي',text)
    text=re.sub(r'\bبي?كام[يل]?\s*[؟?.]?$','بكام',text)
    text=re.sub(r'(فلتر|طلمبة|طرمبة|مقاس) (?:زيط[ةه]?|زيتا)(?=\s|$|[؟.])',r'\1 زيت',text)
    if re.search(r'\b(?:عندي|عندنا|سعر|فلتر|طلمبة|طرمبة|تيل|دسك|ديسك|فانوس|كود)\b',text):
        text=re.sub(r'\bبي?كاني\s*[؟?.]?$','بكام',text)
    return dict(text=text,transcript=raw_text,model='Whisper large-v3 turbo' if large else 'Whisper small')

