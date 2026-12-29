"""Offline Egyptian dictation. Transcripts are drafts and never submitted here."""
import io, wave, subprocess, tempfile, threading, re
from pathlib import Path
from fastapi import HTTPException
import numpy as np

guard=threading.Lock()
import json,time,functools
@functools.lru_cache(maxsize=1)
def vad_model():
    import onnxruntime as rt
    opts=rt.SessionOptions()
    opts.intra_op_num_threads=1
    opts.inter_op_num_threads=1
    return rt.InferenceSession(str(Path(__file__).parent/'runtime/ai/vad.onnx'),opts,providers=['CPUExecutionProvider'])

def speech_bounds(samples):
    state=np.zeros((2,1,128),dtype=np.float32)
    context=np.zeros(64,dtype=np.float32)
    scores=[]
    net=vad_model()
    for chunk in np.pad(samples,(0,(-len(samples))%512)).reshape(-1,512):
        window=np.concatenate((context,chunk))
        prob,state=net.run(None,{'input':window[None,:],'state':state,'sr':np.array(16000,dtype=np.int64)})
        scores.append(float(prob[0,0]))
        context=chunk[-64:]
    voiced=np.where(np.array(scores)>.36)[0]
    if len(voiced)<2:return None
    return max(0,int(voiced[0])*512-4800),min(len(samples),int(voiced[-1])*512+8000)

def dictionary(home):
    try:return json.loads((home/'pronunciation.json').read_text('utf8'))
    except (OSError,ValueError):return {}

def learn(home,b):
    wrong=' '.join(str(b.get('heard','')).split())
    correct=' '.join(str(b.get('correct','')).split())
    for phrase in [wrong,correct]:
        if phrase and (len(phrase)>56 or not re.fullmatch(r'[ء-ي ]+',phrase) or re.search(r'\b(?:بعت|خصم|نقص|زود|استلمت|اكد|أكد|موافق|تمام|الغاء|واحده?|واحدة|اتنين|اثنين|تلاته?|ثلاثه?|تأكيد|تاكيد|بيع|خد|الغ|إلغاء|موافقه|اربعه?|خمسه?|سته?|سبعه?|تمانيه?|تسعه?|عشره?|سعر|جنيه)\b',phrase.replace('ة','ه').replace('أ','ا').replace('إ','ا'))):
            raise HTTPException(400,'احفظ اسم القطعة بس، من غير أوامر ولا كميات أو أسعار')
    if not wrong:raise HTTPException(400,'اكتب الاسم اللي الملك سمعه')
    with guard:
        mapping=dictionary(home)
        if correct:mapping[wrong]=correct
        else:mapping.pop(wrong,None)
        if len(mapping)>300:raise HTTPException(400,'القاموس وصل ٣٠٠ اسم')
        tmp=home/'pronunciation.tmp'
        tmp.write_text(json.dumps(mapping,ensure_ascii=False),'utf8')
        tmp.replace(home/'pronunciation.json')
    return mapping

def corrected(text,home):
    mapping=dictionary(home)
    if not mapping:return text
    return re.sub(r'(?<!\w)(?:'+'|'.join(re.escape(k) for k in sorted(mapping,key=len,reverse=True))+r')(?!\w)',lambda match:mapping[match[0]],text)

def denoise(samples):
    # Conservative spectral subtraction for steady background noise.
    n=512
    hop=n//4
    win=np.hanning(n)
    pad=np.pad(samples,(n,n))
    frames=np.lib.stride_tricks.sliding_window_view(pad,n)[::hop]
    spec=np.fft.rfft(frames*win)
    floor=np.percentile(abs(spec[4:-4]),15,axis=0)
    gain=np.maximum(.15,1-2.2*floor/(abs(spec)+1e-9))
    cleaned=np.fft.irfft(spec*gain)*win
    out=np.zeros_like(pad)
    for i,row in enumerate(cleaned):out[i*hop:i*hop+n]+=row
    return out[n:-n]/1.497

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
    if .0008<quiet<peak*.15:samples=denoise(samples)
    samples=samples[max(0,active[0]*320-4800):active[-1]*320+8000]
    gain=min(20,.85/max(.001,np.percentile(abs(samples),99.98)))
    try:
        bounds=speech_bounds((samples*gain).clip(-1,1))
        if bounds:samples=samples[slice(*bounds)]
        elif quiet>.018:raise HTTPException(400,'الدوشة أعلى من الكلام. قرّب الميكروفون.')
    except HTTPException:raise
    except Exception:pass
    samples=np.pad(np.clip(samples*gain,-1,1),(4000,8000))
    return (samples*32767).astype('<i2').tobytes()
def recognize(raw,ai,home):
    start=time.monotonic()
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
    text=re.sub(r'(فلتر|طلمبة|طرمبة|مقاس) (?:زيط[ةه]?|زيتا)(?=\s|$|[؟.])',r'\1 زيت',text)
    if re.search(r'\b(?:عندي|عندنا|سعر|فلتر|طلمبة|طرمبة|تيل|دسك|ديسك|فانوس|كود)\b',text):
        text=re.sub(r'\bبي?\s*كا(?:م[يل]?|ني)\s*[؟?.]?$','بكام',text)
    text=re.sub(r'\b(?:الدبرياش|الدبرياج|الدبريج)\b','الدبرياج',text)
    text=re.sub(r'\b(?:تايوانى|تيواني|تايوانى)\b','تايواني',text)
    text=re.sub(r'\bيا ?(?:مالك|مليك|المالك)\b','يا ملك',text)
    text=normalize_auto(text)
    return dict(text=corrected(text,home),transcript=raw_text,seconds=round(time.monotonic()-start,1),model='Whisper large-v3 turbo' if large else 'Whisper small')

def normalize_auto(text):
    text=re.sub(r'[\u0640\u064b-\u065f\u0670]','',text)
    text=re.sub(r'\bيا ملكو\b','يا ملك',text)
    text=re.sub(r'\b(?:ال)?فنو[سص]و?\b','فانوس',text)
    text=re.sub(r'\b(?:فلترو|فلتره)\s+(?=بنزين|هوا|هواء|زيت|تكييف)','فلتر ',text)
    text=re.sub(r'\b(?:طيواني|تيوانى|تيواني|تايوانى)\b','تايواني',text)
    text=re.sub(r'\bالسيني\b(?= (?:سعر|بكام|موجود|بكم))','الصيني',text)
    text=re.sub(r'\bقارن[ا] (?=بين)','قارن ',text)
    # Keep ambiguous quantities, codes, prices and free-standing names unchanged.
    text=re.sub(r'(?<=\bعامل )يه\s*يا\b','إيه يا',text)
    text=re.sub(r'\b(?:عايزو|عاوزه|عاوزهُ)\s+(?=(?:ال)?(?:تر|طر|فلتر|تيل|ديسك|فانوس))','عايز ',text)
    text=re.sub(r'\b(?:ترنبه|ترنبة|طرنبة|طرنبه|ترمبتا|طرمبت|ترمبة|طرمبه)\b(?= (?:الم|ميا|ميه|زيت|بنزين|باور))','طرمبة',text)
    text=re.sub(r'(?<=طرمبة )مياهي?\b','مياه',text)
    text=re.sub(r'\b(?:الديسكو|ديسكو|دسكو|ديسكوا)\s+(?=(?:ال)?د[و]?بر)','ديسك ',text)
    text=re.sub(r'\bدوبرياج\b','دبرياج',text)
    text=re.sub(r'(?<=دبرياج )يابني\b','ياباني',text)
    text=re.sub(r'\b(?:التيل|تيل) (?:ال)?فرامل[ةه]?\b','تيل فرامل',text)
    text=re.sub(r'\b(ال)?فنوس\b',r'\1فانوس',text)
    text=re.sub(r'(?<=فانوس )الخلفية\b','الخلفي',text)
    text=re.sub(r'(?<=فانوس )الأمامية\b','الأمامي',text)
    text=re.sub(r'\b(?:التاني|الثاني|الأول|التالت|التنيو) (?:يو)?بي? ?كام[يى]?[.؟]?$',
        lambda m:('التاني' if m[0].startswith(('التنيو','الثاني')) else m[0].split()[0])+' بكام',text)
    return text
