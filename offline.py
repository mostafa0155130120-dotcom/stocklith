"""Local speech, engine management and signed entitlements. No outbound API."""
from pathlib import Path
import os,re,json,datetime,tempfile,threading,subprocess,hashlib,base64,winreg,ctypes
from fastapi import HTTPException
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
root=Path(__file__).resolve().parent
engine=root/'runtime/engine'
def capacity():
    stat=(ctypes.c_ulonglong*8)()
    stat[0]=64
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    return round(stat[1]/2**30)
def machine():
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Microsoft\Cryptography') as key:
        return hashlib.sha256(('Malek-v1:'+winreg.QueryValueEx(key,'MachineGuid')[0]).encode()).hexdigest()[:24].upper()
def entitlement(home,activation=None):
    pub=root/'issuer.pub'
    if not pub.exists():return dict(active=True,kind='محلي',machine=machine())
    record=home/'license.json'
    try:
        token=activation if activation is not None else json.loads(record.read_text('utf8'))
        payload=base64.b64decode(token['data'],validate=True)
        Ed25519PublicKey.from_public_bytes(pub.read_bytes()).verify(base64.b64decode(token['signature'],validate=True),payload)
        item=json.loads(payload)
        if item['machine']!=machine() or item['product']!='malek-v1':raise ValueError()
        if item['until'] and datetime.date.fromisoformat(item['until'])<datetime.date.today():raise ValueError()
        if activation is not None:
            tmp=record.with_suffix('.tmp')
            tmp.write_text(json.dumps(token),'utf8')
            tmp.replace(record)
        return dict(active=True,kind='دائم' if not item['until'] else 'لحد '+item['until'],machine=machine(),customer=item['customer'])
    except Exception:
        if activation is not None:raise HTTPException(400,'الرخصة غير صالحة للجهاز أو منتهية')
        return dict(active=False,machine=machine())
def launch(home,port):
    exe=engine/'ollama.exe'
    if not exe.exists():return
    env=dict(os.environ,OLLAMA_NO_CLOUD='1',OLLAMA_HOST=f'127.0.0.1:{port}',OLLAMA_MODELS=str(engine/'models'),OLLAMA_MAX_LOADED_MODELS='1',OLLAMA_NUM_PARALLEL='1',OLLAMA_KEEP_ALIVE='2m')
    with (home/'engine.log').open('ab') as log:
        return subprocess.Popen([exe,'serve'],cwd=engine,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
import functools
voice_lock=threading.Lock()
@functools.lru_cache(maxsize=12)
def speak(text,home):
    text=re.sub(r'#(\d+)',r' رقم \1 ',str(text)[:600])
    text=re.sub(r'(?<=\d),(?=\d{3}\b)','',text)
    text=re.sub(r'[^\w\s.،؟!%+-]', ' ',text.replace('×',' في ').replace('=',' يساوي ').replace('•','، '))
    text=text.replace('المَلِك','المَلِك').replace('يا حاج','يا حَاجّ').replace('بكام','بِكام').replace('فلتر','فِلتر').replace('دبرياج','دِبرياج').replace('تلات','تَلات').replace('مفيش','مَفيش')
    if not text.strip():raise HTTPException(400,'مفيش كلام يتقري')
    try:
        with voice_lock,tempfile.TemporaryDirectory(dir=home) as tmp:
            src=Path(tmp)/'input.txt'
            out=Path(tmp)/'reply.wav'
            src.write_text(text,'utf8')
            subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',root/'speak.ps1',src,out],capture_output=True,timeout=22,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
            return out.read_bytes()
    except (OSError,subprocess.SubprocessError):raise HTTPException(503,'فعّل صوت عربي محلي في إعدادات الكلام في ويندوز.')
def profile(home):
    path=home/'shop.json'
    return json.loads(path.read_text('utf8')) if path.exists() else dict(name='ملك الياباني',phone='',color='#08786e',logo='',activity='قطع غيار')
def set_profile(home,b):
    values={k:str(b.get(k,'')).strip()[:65] for k in ('name','phone','activity','color')}
    if not values['name'] or not re.fullmatch('#[0-9a-fA-F]{6}',values['color']):raise HTTPException(400,'راجع الاسم واللون')
    logo=b.get('logo','')
    if logo and (len(logo)>600000 or not re.fullmatch('data:image/(jpeg|png|webp);base64,[a-zA-Z0-9+/=]+',logo)):raise HTTPException(400,'اختار صورة أصغر')
    values['logo']=logo
    tmp=home/'shop.tmp'
    tmp.write_text(json.dumps(values),'utf8')
    tmp.replace(home/'shop.json')
    return values

