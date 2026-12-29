from pathlib import Path
import sys,os,json,re,gzip,hashlib,secrets,subprocess,time,threading,io,datetime,webbrowser,urllib.request
root=Path(__file__).resolve().parent
os.chdir(root)
tools=root/'runtime'
sys.path[:0]=[str(tools/'main'),str(tools/'lib'),str(tools/'extra')]
import psycopg,uvicorn,openpyxl
from rapidfuzz import fuzz,process
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,Response,JSONResponse
from fastapi.staticfiles import StaticFiles
home=root/('testdata' if '--test' in sys.argv else 'data')
home.mkdir(exist_ok=True)
port=18643 if '--test' in sys.argv else 18641
url=f'http://127.0.0.1:{port}'
def pack(x):return json.dumps(x,ensure_ascii=False,allow_nan=False)
def database():
    folder=home/'pg'
    bin=tools/'native/bin'
    key=home/'db.key'
    if not key.exists():key.write_text(secrets.token_hex(24))
    if not (folder/'PG_VERSION').exists():
        subprocess.run([bin/'initdb.exe','-D',folder,'-U','malek','-A','scram-sha-256','--pwfile',key,'--locale=C','-E','UTF8'],check=True)
    args=[bin/'pg_ctl.exe','-D',folder]
    if subprocess.call(args+['status'],stdout=subprocess.DEVNULL):
        subprocess.run(args+['-o',f'-h 127.0.0.1 -p {port+10000}','-l',home/'database.log','-w','start'],check=True)
    db=psycopg.connect(host='127.0.0.1',port=port+10000,user='malek',password=key.read_text(),dbname='postgres',autocommit=True)
    db.execute('CREATE TABLE IF NOT EXISTS records(kind text, id integer, body jsonb, primary key(kind,id))')
    return db
def norm(t):
    s=str(t or '').lower().translate(str.maketrans('أإآىة٠١٢٣٤٥٦٧٨٩','ااايه0123456789'))
    s=re.sub('[^a-z0-9ء-ي#]+',' ',s).strip()
    for a,b in [('ديسك','دسك'),('تيواني','تايواني'),('كبوت','كبود'),('طلمبه','طرمبه'),('فوانيس','فانوس'),('فلاتر','فلتر'),('ردياتير','ريداتير'),('دبرياش','دبرياج')]:s=s.replace(a,b)
    return s
groups={
'الدبرياج':'دسك|اسطوانة|دبرياج|فلام',
'الفرامل':'تيل|طنبورة|طنابير|فرامل|سيرفو|ماستر',
'الفلاتر':'فلتر',
'الإضاءة':'فانوس|لمبة|اشارة|كشاف',
'التبريد':'ريداتير|مروحة|قربة|ثرموستات|سربنتينة|طرمبة مياه|خرطوم',
'السيور':'سير|سيور|شداد',
'العفشة':'مقص|مساعد|بيضه|جلبة|تيش|اسكترا|ميزان|سوستة|عفشة|عجل',
'الكهرباء':'دينمو|دينامو|مارش|حساس|كتاوت|فيشة|موبينة|كتاوت|كونتاكت|ساعة|كتاوت',
'الفتيس':'فتيس|ترس|تروس|صليبة|كرونة',
'الصاج والهيكل':'كبود|باب|رفرف|اكصدام|شبكة|مراية|اكرة|شنطة|قفل|صاج|زجاج',
'الموتور':'موتور|بستم|بساتم|جوان|شنبر|شنابر|اويل|طقم عمرة|صباب|مكنة|كرنك|بنزين|طلمبة زيت',
'قطع متنوعة':'بلية|كاوتشة|قاعدة|واير|دراع|مسمار|جلد|غطاء|غويشة'}
groups['العفشة']+='|بيض|مساعدين|استبليزر|دلاية|جلب|باور|اكس'
groups['الموتور']+='|شمبر|سبيكة|كربراتير|كرتيرة|رشاشات|قميص|شميز|تربو|بوجيهات|عمة|عوامة'
groups['الكهرباء']+='|ابلاتين|اسبراتير|كوندنسر|كنتاك|كلاكس|سلوك|مفتاح|زرار|سخان|ريش'
groups['التبريد']+='|ترموستات|رداتير|تكييف|كوعة'
groups['الصاج والهيكل']+='|مسوجر|دلفة|عتب|شاشة|علامة|صدر|صدادة'
groups['الإضاءة']+='|شبورة|لمبات|ليد|فواني'
groups['الفتيس']+='|غيارات|مناول'
groups['السيور']+='|كاتينة'
groups['الدبرياج']+='|كلاتش'
groups['قطع متنوعة']+='|كرسي|قلب|طلمبة|عمود|بلف|ماسورة|قواعد|حشوة|كاوتش|وصلة|شريط|ونش|كاركة|تصليح|اصلاح'
rules=[(g,w,re.compile(r'(?<!\w)'+norm(w)+r'(?:ات|ه)?(?!\w)')) for g,words in groups.items() for w in words.split('|')]
def classify(x):
    title=norm(x['name'])
    hits=[(m.start(),i,g,w) for i,(g,w,r) in enumerate(rules) if (m:=r.search(title))]
    _,_,cat,sub=min(hits,default=(0,0,'غير مصنف','أخرى'))
    x.update(cat=cat,sub=sub)
import catalogue, retrieval, mobile, assistant_local
import tempfile, wave
import offline,asyncio
from fastapi import WebSocket
from contextvars import ContextVar
access=ContextVar('access',default='manager')
actor=ContextVar('actor',default='الكمبيوتر')
pairing=mobile.Pairing(home)
license_info=offline.entitlement(home)
ram=offline.capacity()

semantic=None
def make(x,position=None):
    classify(x)
    catalogue.refine(x,position,norm)
    x['original']=[x.get('qty'),x.pop('store',0)]
    x['qty']=sum(x['original']) if None not in x['original'] else None
    x['origin']=next((w for w in 'ياباني كوري صيني تايواني تايلاندي ماليزي هندي تركي الماني مصري'.split() if norm(w) in norm(x['brand'])),'')
    x['vehicle']=next((w for w in 'دبابة لاف ايسوزو شيفروليه نيسان تويوتا ميتسوبيشي مازدا سوزوكي هيونداي فيرنا داتسون جامبو'.split() if norm(w) in norm(x['name'])),'')
    x['rev']=0
    return x
state={'part':{},'log':{},'config':{},'chat':{}}
state['bill']={}
parts,logs,config,chats,bills=state.values()
lock=threading.RLock()
def put(kind,x):
    db.execute('INSERT INTO records VALUES (%s,%s,%s::jsonb) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body',(kind,x['id'],pack(x)))
def reload():
    for table in state.values():table.clear()
    for k,i,x in db.execute('SELECT kind,id,body FROM records ORDER BY id'):state[k][i]=x
    rebuild()
    if semantic:
        semantic.rebuild(parts,home/'embeddings.npz')
keys={}
vectors={}
def grams(s):
    return {s[i:i+2] for i in range(len(s)-1)}
vocabulary=set()
def index(x):
    vocabulary.update(norm(str(x.get("name",""))+" "+str(x.get("alias",""))).split())
    vectors[x['id']]=grams(norm(x['name']))
    keys[x['id']]=norm(' '.join(str(x.get(k,'')) for k in 'name code brand origin vehicle alias cat sub fits barcode alternatives'.split()))
def rebuild():
    vocabulary.clear()
    keys.clear()
    vectors.clear()
    for x in parts.values():index(x)
def init():
    global db,semantic
    db=database()
    reload()
    items=json.loads(gzip.decompress(Path('catalog.gz').read_bytes()))
    if not parts:
        opening=Path('opening.gz')
        use_opening=port==18641 and opening.is_file()
        if use_opening:
            saved=json.loads(gzip.decompress(opening.read_bytes()))
            require(saved and all('rev' in x and 'id' in x and 'qty' in x for x in saved),'راجع نسخة افتتاح المخزون')
        with db.cursor().copy('COPY records FROM STDIN') as cp:
            if use_opening:
                for x in saved:cp.write_row(('part',x['id'],pack(x)))
            else:
                for i,x in enumerate(items,1):cp.write_row(('part',i,pack(dict(make(x,i),id=i))))
        reload()
    if not (home/'classification-v2').exists():
        (home/'before-classification.gz').write_bytes(snapshot())
        with db.transaction():
            for i,x in parts.items():
                if x.get('method') or x['cat'] not in ('غير مصنف','قطع متنوعة'):continue
                position=i if i<=len(items) and x.get('source')==items[i-1]['source'] and x['name']==items[i-1]['name'] else None
                if x.get('rev') and x['cat']!='غير مصنف':continue
                catalogue.refine(x,position,norm)
                put('part',x)
        rebuild()
        (home/'classification-v2').touch()
    try:
        semantic=retrieval.Index()
        semantic.rebuild(parts,home/'embeddings.npz')
    except Exception:
        semantic=None
    backup=home/('backup-'+str(datetime.date.today())+'.gz')
    if not backup.exists():backup.write_bytes(snapshot())
def snapshot():return gzip.compress(pack({k:list(t.values()) for k,t in state.items() if k!='config'}).encode())
def require(ok,msg):
    if not ok:raise HTTPException(400,msg)
def search(q,filters={},limit=25,offset=0,scope=None):
    query=norm(q)
    query=' '.join({'الزيت':'زيت','الهوا':'هواء','هوا':'هواء','المياه':'مياه','مصباح':'لمبه','مصابيح':'لمبه','انوار':'فانوس','بلفلاتر':'فلتر','دبرياجات':'دبرياج','طاسات':'طاسات','البنزين':'بنزين','الفرامل':'فرامل','الموتور':'موتور','الدبرياج':'دبرياج'}.get(w,w) for w in query.split())
    inferred=False
    if re.search('تنقي|تنضف|ينقي|تصف[يى]|تنظف|ينضف|ينظف|تنقيه',query):
        substance=next((v for v in ('زيت','هواء','بنزين','جاز','تكييف') if v in query),None)
        if substance:query='فلتر '+substance; inferred=True
    if re.search('تنور|ينور|اضاءه|ينورلي',query) and re.search('طريق|بالليل|قدام|ليل',query):
        query='فانوس كشاف'
        inferred=True
    query=re.sub(r'\b(?:ديسكات|دسكات)\b','دسك',query)
    query=re.sub(r'\b(?:تيوتا|تويتا)\b','تويوتا',query)
    words=query.split()
    qvec=grams(query)
    mode=filters.get('mode')
    rows=[]
    fuzzy={}
    if query.startswith("#") and query[1:].isdigit() and scope is None:scope=[int(query[1:])]
    for i in (scope if scope is not None else parts):
        if i not in parts:continue
        x=parts[i]
        if bool(x.get('archived'))!=(mode=='أرشيف'):continue
        if any(filters.get(k) and filters[k]!=x.get(k) for k in ('cat','sub','origin','brand','vehicle')):continue
        if filters.get('max') and (not x.get('price') or x['price']>float(filters['max'])):continue
        qty=x['qty']
        if mode=='متاح' and not qty or mode=='ناقص' and (qty is None or qty>x.get('minimum',2)) or mode=='نفد' and qty!=0 or mode=='مفضلة' and not x.get('fav') or mode=='مراجعة' and not x.get('review') or mode=='تصنيف تقديري' and not x.get('method','').startswith('تقديري'):continue
        text=keys[i]
        code=norm(x['code']).replace(' ','')
        if query.startswith('#'):
            if query!='#'+str(i):continue
            score=200
        elif query and query==norm(x.get('barcode')):score=210
        elif query and query==norm(x.get('alias')):score=190
        elif query and query.replace(' ','')==code:score=180
        elif all(w in text for w in words):
            title=norm(x['name'])
            score=135 if query and title.startswith(query) else 110
            if query and not all(w in text.split() for w in words) and not title.startswith(query):score=76
        else:
            if len(query)>=3 and not re.search('[0-9]',query):fuzzy[i]=text
            continue
        rows.append((score+bool(qty)*4+bool(x['price']),i))
    if query and sum(s>=100 for s,i in rows)<25:
        for text,score,i in process.extract_iter(query,fuzzy,scorer=fuzz.WRatio,score_cutoff=42):
            vec=vectors[i]
            cosine=len(vec & qvec)/max(1,(len(vec)*len(qvec))**.5)
            prefix=fuzz.ratio(query,' '.join(text.split()[:len(words)]))
            rank=score*.28+prefix*.52+cosine*20
            if prefix>=82 or rank>=65:rows.append((min(99,max(prefix,rank+12)+bool(parts[i]['qty'])),i))
    semantic_ids=set()
    if semantic and fuzzy and not scope and query and not any(c.isdigit() for c in query):
        scores=dict(semantic.nearest(query,36))
        present={i for score,i in rows}
        rows=[(score+min(3,max(0,(scores.get(i,0)-.8)*22)) if score>=100 else min(99,score+(4 if i in scores else 0)),i) for score,i in rows]
        for i,similarity in scores.items():
            if i not in present and i in fuzzy and similarity>=.79:
                semantic_ids.add(i)
                rows.append((min(96,68+(similarity-.79)*160),i))
    rows.sort(key=lambda r:(-r[0],r[1]))
    if rows and rows[0][0]>=190:rows=[r for r in rows if r[0]>=190]
    if inferred and any(score>=100 for score,i in rows):
        rows=[(score,i) for score,i in rows if score>=100]
    if query and not inferred:
        def rerank(pair):
            score,i=pair
            title=norm(parts[i]['name'])
            overlap=len(set(words)&set(title.split()))
            return (score>=180,score>=100,score+overlap*4+6*(query==title)+12*(query in title)+5*int(query in norm(parts[i].get('alias')))+8*(query==norm(parts[i].get('sub')))+int(bool(parts[i]['qty'])))
        rows.sort(key=rerank,reverse=True)
    if filters.get('sort'):rows.sort(key=lambda r:parts[r[1]].get('price') or 1e12)
    if query:rows=[r for r in rows if r[0]>=100]+[r for r in rows if r[0]<100][:12]
    return dict(count=len(rows),items=[dict(parts[i],similar=inferred or score<100,semantic=inferred or i in semantic_ids) for score,i in rows[offset:offset+limit]])

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
sessions=set()
@app.middleware('http')
async def auth(req,call):
    local=req.scope['server'][1]==port
    if not local:
        if not license_info['active']:return JSONResponse({'detail':'محتاج تفعيل'},403)
        access.set(pairing.role_for(req) or 'viewer')
        device=pairing.devices.get(mobile.digest(req.cookies.get('mobile','')),{})
        actor.set(device.get('name','موبايل')+' '+device.get('id','')[:4])
        return await pairing.handle(req,call)
    access.set('manager')
    if req.headers.get('host')!=url[7:] or req.method=='POST' and req.headers.get('origin')!=url:return Response(status_code=403)
    if req.url.path in ('/api/license','/api/activate'):return await call(req)
    if not license_info['active'] and req.url.path.startswith('/api/'):return JSONResponse({'detail':'محتاج تفعيل'},403)
    if config and req.url.path.startswith('/api/') and req.url.path!='/api/login' and req.cookies.get('key') not in sessions:
        return JSONResponse({'detail':'اكتب كلمة المرور'},401)
    return await call(req)
@app.post('/api/login')
def login(b:dict):
    old=config.get(1)
    salt=old['salt'] if old else secrets.token_hex(16)
    def hashpw(s):return hashlib.scrypt(s.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
    require(not old or secrets.compare_digest(old['hash'],hashpw(b['password'])),'كلمة المرور غلط')
    if b.get('new'):
        require(len(b['new'])>=6,'اكتب ٦ حروف على الأقل')
        config[1]=dict(id=1,salt=salt,hash=hashpw(b['new']))
        put('config',config[1])
        pairing.stop()
        sessions.clear()
    token=secrets.token_urlsafe()
    sessions.add(token)
    res=JSONResponse(True)
    res.set_cookie('key',token,httponly=True,samesite='strict')
    return res
@app.post('/api/logout')
def logout(req:Request):
    pairing.stop()
    sessions.discard(req.cookies.get('key'))
@app.get('/api/info')
def info():
    with lock:
        facets={k:sorted({x[k] for x in parts.values() if x.get(k)}) for k in ['cat','origin','vehicle','brand']}
        facets['cat']=sorted(set(facets['cat'])|groups.keys())
        facets['subs']={c:sorted({x['sub'] for x in parts.values() if x['cat']==c}) for c in facets['cat']}
        admin=access.get()=='manager'
        return dict(**facets,role=access.get(),shop=offline.profile(home),ram=ram,licenseKind=license_info.get('kind',''),embeddings=len(parts),semanticReady=semantic is not None,locked=bool(config),history=list(logs.values())[-120:][::-1] if admin else [],chats=list(chats.values())[-25:] if admin else [],ai=model_ready(),counts={c:sum(x['cat']==c and not x.get('archived') for x in parts.values()) for c in facets['cat']})
@app.post('/api/search')
def lookup(b:dict):
    with lock:
        result=search(b.get('q',''),b,b.get('limit',25),b.get('offset',0))
        if access.get()!='manager':
            result['items']=[public_part(x) for x in result['items']]
        return result

def public_part(x):
    return {k:v for k,v in x.items() if k not in ('cost','note','original','source','lastCost','supplier')}
@app.post('/api/change')
def change(b:dict):
    if access.get()!='manager':
        require(access.get()=='seller' and b.get('op')=='خصم','العملية دي للمدير')
        b={k:b[k] for k in ('op','id','rev','n') if k in b}
    with lock:
        with db.transaction():
            e=write_change(b)
        x=e['after']
        parts[x['id']]=x
        logs[e['id']]=e
        index(x)
        if semantic:semantic.update(x)
        return e if access.get()=='manager' else dict(id=e['id'],op=e['op'],after=public_part(e['after']))

def write_change(b,event_id=None):
    op=b['op']
    old=parts.get(b.get('id'))
    require(old or op=='إضافة','اختار الصنف')
    if old:require(old['rev']==b.get('rev'),'البيانات اتغيرت، افتح الصنف من جديد')
    x=dict(old) if old else dict(id=max(parts,default=0)+1,rev=0,source='يدوي')
    if op=='تراجع' and not event_id:require(not logs[b['event']].get('group'),'ارجع العملية المجمعة بالكامل من السجل')
    if old and old.get('archived'):require(op in ('أرشفة','تراجع','مفضلة'),'الصنف مؤرشف')
    if op in ('تعديل','إضافة'):
        for k in 'name code cat sub brand alias origin vehicle qty price note place photo'.split():x[k]=b['item'].get(k,'')
        require(x['name'].strip() and x['cat'].strip(),'الاسم والقسم مطلوبين')
        if old and (old['cat']!=x['cat'] or old['sub']!=x['sub'] or old['name']!=x['name']):x['method']='يدوي'
        if op=='إضافة':
            identity=lambda item:tuple(norm(item.get(k,'')) for k in ('name','code','brand'))
            require(not any(identity(item)==identity(x) and not item.get('archived') for item in parts.values()),'الصنف بنفس الاسم والكود والنوع موجود بالفعل')
        if 'minimum' in b['item']:
            x['minimum']=int(b['item']['minimum'] or 0)
            require(0<=x['minimum']<100000,'راجع حد التنبيه')
        for k in ('alternatives','fits','barcode'):
            if k in b['item']:x[k]=b['item'][k]
        x['sub']=x['sub'] or 'أخرى'
        x['review']='' if x['price'] and x['qty']!=None else 'راجع الرصيد أو السعر'
    elif op=='تراجع':
        event=logs[b['event']]
        require(event['after']==old,'في تعديل أحدث على الصنف')
        x=dict(event['before']) if event['before'] else dict(old,archived=True)
    elif op=='جرد':
        x['qty']=b['n']
    elif op=='أرشفة':x['archived']=not old.get('archived')
    elif op=='مفضلة':x['fav']=not old.get('fav')
    elif op=='سعر':
        require(type(b.get('price')) in (int,float) and b['price']>0,'اكتب السعر الجديد')
        x['price']=b['price']
    else:
        require(op in ('زيادة','خصم') and type(b['n'])==int and b['n']>0,'راجع العدد')
        require(x['qty']!=None,'حدد الرصيد من تعديل الأول')
        x['qty']+=b['n']*(1 if op=='زيادة' else -1)
        if b.get('price'):x['price']=b['price']
    if op=='زيادة' and b.get('unit'):x['cost']=b['unit']
    require(x['qty']==None or type(x['qty'])==int and 0<=x['qty']<1e9,'الرصيد مش كفاية أو العدد غلط')
    require(x['price']==None or type(x['price']) in (float,int) and 0<=x['price']<1e10,'السعر غير صالح')
    x['rev']=(old or {}).get('rev',0)+1
    e=dict(device=actor.get(),id=event_id or max(logs,default=0)+1,op=op,before=old,after=x,time=datetime.datetime.now().isoformat(' ',timespec='seconds'))
    put('part',x)
    put('log',e)
    return e
@app.get('/api/backup')
def backup():
    with lock:return Response(snapshot(),media_type='application/octet-stream')
@app.get('/api/excel')
def excel():
    wb=openpyxl.Workbook(write_only=True)
    ws=wb.create_sheet('ملك الياباني')
    ws.append('الصنف الكود النوع السعر الرصيد القسم الفرعي المنشأ العربية المسميات المكان الملاحظات'.split())
    for x in list(parts.values()):
        if x.get('archived'):continue
        row=[]
        for k in 'name code brand price qty cat sub origin vehicle alias place note'.split():
            v=x.get(k)
            cell=openpyxl.cell.WriteOnlyCell(ws,value=v)
            if isinstance(v,str):cell.data_type='s'
            row.append(cell)
        ws.append(row)
    buf=io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(),media_type='application/octet-stream')
pending={}
@app.post('/api/upload/{mode}')
async def upload(mode:str,req:Request):
    raw=await req.body()
    require(len(raw)<100_000_000,'الملف كبير')
    if mode=='restore':
        try:
            payload=json.loads(gzip.decompress(raw))
            require(isinstance(payload['part'],list) and all('rev' in x and 'id' in x and 'name' in x for x in payload['part']),'نسخة غير صالحة')
            with lock,db.transaction():
                (home/f'previous-{time.time_ns()}.gz').write_bytes(snapshot())
                for k in ('part','log','chat','bill'):
                    db.execute('DELETE FROM records WHERE kind=%s',(k,))
                    for x in payload.get(k,[]):put(k,x)
            with lock:
                orders_api.pending.clear()
                assistant.pending.clear()
                pending.clear()
                reload()
            return True
        except Exception:raise HTTPException(400,'راجع ملف النسخة الاحتياطية')
    try:book=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    except Exception:raise HTTPException(400,'اختار ملف xlsx')
    def key(x):return tuple(norm(x[k]) for k in ('name','code','brand'))
    known={key(x) for x in parts.values()}
    new=[]
    skipped=0
    for sheet in book:
        rows=sheet.values
        first=next(rows,())
        aliases=['الصنف|اسم القطعة|اسم الصنف|القطعة|الوصف|name|item|description','الكود|كود|رقم القطعة|sku|code|part number','النوع|الماركة|brand|type','السعر|سعر البيع|سعر|price|sale price','الرصيد|الكمية|العدد|كمية|qty|quantity|stock','القسم|category','الفرعي|subcategory','المنشأ|origin','العربية|vehicle','المسميات|alias','المكان|الرف|place','الملاحظات|note']
        names=[norm(v) for v in first]
        def column(group):
            return next((names.index(norm(v)) for v in group.split('|') if norm(v) in names),None)
        order=[column(group) for group in aliases]
        standard=order[0] is not None and any(i is not None for i in order[1:5])
        header=list(next(rows,())) if not standard else []
        a=header[:1]==['اجمالي السعر']
        require(standard or a or header[:1]==['T'],'استخدم تنسيق الملف الأصلي أو تصدير البرنامج')
        if not standard:next(rows,None)
        for line,row in enumerate(rows,2 if standard else 4):
            if standard:row=[row[i] if i is not None and i<len(row) else None for i in order]
            cells=list(row)+[None]*13
            def text(i):return str(cells[i] if cells[i]!=None else '').strip()
            def num(i):
                v=cells[i]
                if isinstance(v,str):
                    v=v.strip().translate(str.maketrans('٠١٢٣٤٥٦٧٨٩٫','0123456789.'))
                    if re.fullmatch(r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?',v):
                        v=float(v.replace(',',''))
                    else:return None
                return v if type(v) in (float,int) and v>=0 else None
            j=0 if standard else 4 if a else 3
            name=text(j)
            if not name or norm(name) in ('الاجمالي','الصنف'):continue
            qty=num(4 if standard else j-1)
            if qty is not None and not float(qty).is_integer():qty=None
            warehouse=num(2) if a else 0
            price=num(3 if standard else j+2)
            x=make(dict(name=name,code=text(j+1),brand=text(2 if standard else j+3),price=price,qty=qty,store=warehouse,source=f'{sheet.title}/{line}',review='' if price and qty!=None and warehouse!=None else 'راجع السعر والرصيد'))
            if not standard:x.update(note=text(8 if a or sheet.title.startswith('ميكانيكا') else 7),place=text(9 if a or sheet.title.startswith('ميكانيكا') else 8))
            if standard:x.update({k:text(i) or x.get(k,'') for i,k in enumerate('cat sub origin vehicle alias place note'.split(),5)})
            if key(x) in known:skipped+=1;continue
            known.add(key(x))
            new.append(x)
    pending.clear()
    token=secrets.token_hex(10)
    pending[token]=(len(parts),new)
    return dict(token=token,count=len(new),skipped=skipped,examples=new[:5])
@app.post('/api/import')
def commit(b:dict):
    with lock:
        require(b['token'] in pending,'ارفع الملف من جديد')
        n,new=pending.pop(b['token'])
        require(n==len(parts),'راجع الملف من جديد')
        (home/f'import-{time.time_ns()}.gz').write_bytes(snapshot())
        with db.cursor().copy('COPY records FROM STDIN') as cp:
            for i,x in enumerate(new,max(parts,default=0)+1):cp.write_row(('part',i,pack(dict(x,id=i))))
        reload()
        return True

engine_port=11487 if (offline.engine/'ollama.exe').exists() else 11434
ollama=f'http://127.0.0.1:{engine_port}/api/'
model='qwen3.5:4b'
def model_ready():
    try:return model in urllib.request.urlopen(ollama+'tags',timeout=1).read().decode()
    except OSError:return False
def generate(prompt,schema,photo=None):
    params=dict(model=model,prompt=prompt,stream=False,think=False,format=schema,options=dict(num_ctx=2048,num_gpu=0,temperature=0,num_predict=150))
    if photo:params['images']=[photo.split(',')[-1]]
    reply=json.load(urllib.request.urlopen(ollama+'generate',pack(params).encode(),timeout=100))
    return json.loads(reply['response'])
@app.post('/api/scan')
def scan(b:dict):
    try:return generate('Read the printed automotive part number. Return code only or empty if unclear.',{'type':'object','properties':{'code':{'type':'string'}},'required':['code']},b['photo'])
    except Exception:raise HTTPException(400,'معرفتش أقرأ الصورة. اتأكد إن Ollama شغال')
import orders,paper
orders_api=orders.Orders(sys.modules[__name__])

@app.post('/api/pages')
async def pages(req:Request):
    from starlette.concurrency import run_in_threadpool
    data=await req.body()
    require(len(data)<32000000,'ارفع ملف أصغر من ٣٢ ميجا')
    try:return await run_in_threadpool(paper.render,data)
    except Exception:raise HTTPException(422,'راجع الملف. الحد ١٢ صفحة لكل ملف.')

@app.get('/api/archive')
def archive():
    with lock:return [{k:v for k,v in bill.items() if k!='pages'} for bill in reversed(bills.values())]

@app.get('/api/document/{number}')
def document(number:int):
    return bills[number]['pages']

@app.get('/api/needs')
def needs():
    wb=openpyxl.Workbook()
    ws=wb.active
    ws.sheet_view.rightToLeft=True
    ws.append(['الصنف','الكود','النوع','الرصيد','حد التنبيه','كمية مقترحة'])
    row=1
    for x in list(parts.values()):
        minimum=x.get('minimum',2)
        if not x.get('archived') and x['qty'] is not None and x['qty']<=minimum:
            ws.append([x['name'],x['code'],x['brand'],x['qty'],minimum,minimum+1-x['qty']])
            row+=1
            for col in (1,2,3):ws.cell(row,col).data_type='s'
    ws.column_dimensions['A'].width=55
    for key in 'BCDEF':ws.column_dimensions[key].width=22
    buf=io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(),media_type='application/octet-stream')

@app.post('/api/invoice')
def invoice(b:dict):
    require(len(b.get('photo',''))<12000000,'الصورة كبيرة')
    try:
        result=paper.read(sys.modules[__name__],b['photo'])
    except Exception:
        raise HTTPException(422,'الصورة مش واضحة أو القراءة اتقطعت. جرّب صورة أقرب أو أضف البنود يدوي.')
    with lock:
        for row in result['lines']:
            row['choices']=orders_api.match(row)
            remembered=set()
            supplier=norm(result.get('supplier'))
            lookup=norm(row.get('code') or row.get('name'))
            if supplier and lookup:
                for bill in bills.values():
                    if not bill.get('reversed') and norm(bill.get('supplier'))==supplier:
                        remembered.update(l['id'] for l in bill['lines'] if l.get('supplierText')==lookup)
            for choice in row['choices']:
                choice['remembered']=choice['id'] in remembered
                choice['lastCost']=parts[choice['id']].get('cost')
            row['choices'].sort(key=lambda c:not c.get('remembered'))
        result['duplicate']=any(not e.get('reversed') and e.get('digest')==result['digest'] for e in logs.values())
    return result

@app.post('/api/prepare')
def prepare(b:dict):
    with lock:return orders_api.prepare(b)

@app.post('/api/commit')
def commit_order(b:dict):return orders_api.commit(b['ticket'])

@app.post('/api/revert')
def revert_order(b:dict):return orders_api.undo(b['group'])

@app.get('/api/version')
def version():return [len(parts),max(logs,default=0)]

@app.post('/api/related')
def related(b:dict):
    x=parts[b['id']]
    def linked(a,z):
        return bool(z.get('code')) and norm(z['code']) in [norm(t) for t in re.split('[,،;]',a.get('alternatives',''))]
    def family(t):return norm(t['name']).split('(')[0].strip()
    result=[]
    for y in list(parts.values()):
        if y['id']==x['id'] or y.get('archived'):continue
        if linked(x,y) or linked(y,x):reason='بديل مسجل'
        elif x['code'] and norm(x['code']).replace(' ','')==norm(y['code']).replace(' ',''):reason='نفس الكود'
        elif x['name'] and family(x)==family(y):reason='نفس الاسم'
        else:continue
        result.append(dict(y,reason=reason))
    if access.get()!='manager':result=[public_part(y) for y in result]
    return sorted(result,key=lambda v:v['reason'])[:40]

@app.post('/api/visual')
def visual(b:dict):
    import visual_search
    return visual_search.match(b['photo'],[public_part(x) for x in list(parts.values())])

assistant=assistant_local.Assistant(sys.modules[__name__])

@app.post('/api/chat')
def chat(b:dict):
    clean,_=assistant_local.conversation.route(norm(b['text']))
    return orders.compound(sys.modules[__name__],dict(b,text=clean)) or assistant.ask(b)

@app.post('/api/mobile')
def mobile_mode(b:dict):
    if b.get('decision'):return pairing.decision(b)
    if b.get('revoke'):return pairing.revoke(b['revoke'])
    if b.get('start'):return pairing.start(app,port==18643,b)
    pairing.stop()
    return True

@app.post('/api/pronunciation')
def pronunciation(b:dict):
    import speech
    return speech.learn(home,b) if b else speech.dictionary(home)

@app.post('/api/voice')
async def voice(req:Request):
    from starlette.concurrency import run_in_threadpool
    raw=await req.body()
    require(44<len(raw)<1_100_000,'التسجيل طويل أو فاضي')
    try:
        with wave.open(io.BytesIO(raw)) as wav:
            require(wav.getnchannels()==1 and wav.getframerate()==16000 and wav.getsampwidth()==2 and 0<wav.getnframes()<=500000,'راجع صيغة التسجيل')
    except (wave.Error,EOFError,ValueError):raise HTTPException(400,'راجع التسجيل')
    return await run_in_threadpool(transcribe,raw)

def transcribe(raw):
    from speech import recognize
    return recognize(raw,tools/'ai',home)

@app.get('/api/pair-status')
def pair_status():
    return pairing.status()

@app.get('/api/license')
def license_status():
    return license_info
@app.post('/api/activate')
def activate(b:dict):
    global license_info
    license_info=offline.entitlement(home,b)
    return license_info
@app.post('/api/shop')
def shop_config(b:dict):
    return offline.set_profile(home,b)
@app.post('/api/speak')
def speak(b:dict):
    return Response(offline.speak(b.get('text',''),home),media_type='audio/wav',headers={'Cache-Control':'no-store'})
@app.post('/api/handoff')
def handoff(b:dict):
    import base64
    raw=base64.b64decode(b['photo'].split(',')[-1],validate=True)
    require(len(raw)<6000000,'الصورة كبيرة')
    with pairing.lock:
        pairing.latest=paper.render(raw)[0]
        pairing.counter+=1
    return True
@app.get('/api/inbox')
def inbox():
    with pairing.lock:
        return dict(photo=pairing.latest,counter=pairing.counter)
@app.websocket('/live')
async def live(ws:WebSocket):
    local=ws.scope['server'][1]==port
    def allowed():
        origin=url if local else pairing.origin
        return (license_info['active'] and ws.headers.get('origin')==origin and
                ws.headers.get('host')==origin.split('://')[-1] and
                ((not config or ws.cookies.get('key') in sessions) if local else bool(pairing.role_for(ws))))
    if not allowed():
        await ws.close(code=1008)
        return
    await ws.accept()
    prev=None
    try:
        while allowed():
            value=[len(parts),max(logs,default=0),pairing.counter if local else 0]
            if value!=prev:
                await ws.send_json(value)
                prev=value
            try:
                incoming=await asyncio.wait_for(ws.receive(),timeout=.65)
                if incoming['type']=='websocket.disconnect':return
            except asyncio.TimeoutError:pass
        await ws.close(code=1008)
    except (OSError,RuntimeError):pass

app.mount('/',StaticFiles(directory='web',html=True))
if __name__=='__main__':
    try:
        if urllib.request.urlopen(url,timeout=.4).status==200:
            webbrowser.open(url)
            sys.exit()
    except OSError:pass
    init()
    child=None
    if not model_ready() and engine_port==11487:
        child=offline.launch(home,engine_port)
    if '--test' not in sys.argv and '--quiet' not in sys.argv:
        if engine_port==11434 and not model_ready():
            exe=Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/ollama.exe'
            if exe.exists():subprocess.Popen([exe,'serve'],creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Timer(1.3,lambda:webbrowser.open(url)).start()
    def periodic_backup():
        while True:
            time.sleep(60)
            license_info.update(offline.entitlement(home))
            if not license_info['active'] and pairing.server:pairing.stop()
            if time.localtime().tm_min!=0:continue
            try:
                with lock:raw=snapshot()
                dest=home/('backup-'+str(datetime.date.today())+'.gz')
                tmp=dest.with_suffix('.tmp')
                tmp.write_bytes(raw)
                tmp.replace(dest)
            except OSError:continue
    threading.Thread(target=periodic_backup,daemon=True).start()
    try:uvicorn.run(app,host='127.0.0.1',port=port,access_log=False)
    finally:
        if child:child.terminate()

