"""Catalogue evidence and bounded conversational state. No writes via generated text."""
from collections import defaultdict,Counter
from contextvars import ContextVar
import re,time,secrets,threading,math
owner=ContextVar("owner",default="desktop")
thread=ContextVar("thread",default="main")
states={}
mutex=threading.RLock()
countries={
'ياباني':'يابان ياباني يبانى يباني japan japanese jpn',
'كوري':'كوري كوريا كورى korea korean kor',
'صيني':'صين صيني صينى china chinese chn prc',
'تايلاندي':'تايلند تايلاندي تايلندي تيلاندي تيلندي تايلاند thailand thai',
'تايواني':'تيوان تايوان تايواني تيواني تايونى تيوانى taiwan taiwanese twn',
'ألماني':'المانيا الماني المانى germany german',
'تركي':'تركيا تركي تركى turkey turkish turkiye',
'ماليزي':'ماليزيا ماليزي ماليزى malaysia malaysian',
'مصري':'مصري مصر مصرى egypt egyptian',
'هندي':'هند هندي هندي india indian',
'إيطالي':'ايطالي ايطاليا italian italy','فرنسي':'فرنسا فرنسي france french',
'أمريكي':'امريكي امريكا usa american','إندونيسي':'اندونيسيا اندونيسي indonesia',
'إسباني':'اسباني اسبانيا spain spanish','إنجليزي':'انجليزي انجلترا england uk english',
'برازيلي':'برازيل برازيلي brazil','روسي':'روسي روسيا russia'}
def normalize_raw(t):
    return re.sub('[^a-z0-9ء-ي#]+',' ',re.sub('[ـ\u064b-\u065f]','',str(t or '').lower().translate(str.maketrans('أإآىة٠١٢٣٤٥٦٧٨٩','ااايه0123456789')))).strip()
def normal(t):
    text=normalize_raw(t)
    text=re.sub(r'\b(?:هاي اس|هايس|هياس|هاى اس)\b','هايس',text)
    return re.sub(r'\bهاي لوكس\b','هايلوكس',text)
aliases={v:k for k,words in countries.items() for w in normal(words).split() for v in (w,'ال'+w,w+'ه','ال'+w+'ه')}
aliases.update({'و'+k:v for k,v in list(aliases.items()) if k.startswith('ال')})
def origin(x):
    txt=normal(str(x.get('origin') or '')+' '+str(x.get('brand') or ''))
    found={aliases[w] for w in re.findall('[a-z]+|[ء-ي]+',txt) if w in aliases}
    if len(found)==1:return found.pop()
    return 'متعارض' if found else 'غير محدد'

cars=set(normal('لانوس فيرنا كورولا تويوتا نيسان صني ياريس اوبترا افيو اكسنت النترا كيا هوندا دايو هيونداي مازدا شيفروليه سوزوكي اسبيرانزا مرسيدس هيونداي رينو بيجو كروز لاف دبابة ايسوزو داتسون ميتسوبيشي جامبو ماتريكس لانسر اوبل سكودا سيات جين  سيفيك تيجو شاهين فيات جيلي مرسيدس').split())
parts=set(normal('رفرف فانوس تيل فلتر دسك دبرياج طرمبة مياه زيت بنزين فرامل كشاف بوجيه ردياتير سير مقص باب مراية اكصدام كبوت بلي جوان كرسي مساعدين مساعد اسطوانة عوامة كوع وش سلندر علبة دركسيون بستم موتور كبالن كوبلن دبابة صوفة لمبة بطاحة طنبورة فتيس خرطوم جلدة جلبة دينامو مارش بامبر زجاج شنطة اكرة دلاية شبكة رومان بلف سلك حساس').split())-cars
cars.update('هايس هايلوكس فيجو يورفان ميكروباص مكروباص'.split())
parts.update('ماستر واير رشاشات اسطوانه'.split())
dirs={'يمين':'side','شمال':'side','امامي':'end','خلفي':'end'}
fix={'يميين':'يمين','ايمن':'يمين','الايمن':'يمين','يمينى':'يمين','يسار':'شمال','ايسر':'شمال','قدام':'امامي','امام':'امامي','قدامي':'امامي','ورا':'خلفي','وراء':'خلفي','خلف':'خلفي','تيوتا':'تويوتا','تويوطه':'تويوتا','تويتا':'تويوتا','توي وتا':'تويوتا','توتيوتا':'تويوتا','هيونداى':'هيونداي','فيرنه':'فيرنا','لانص':'لانوس','كلاتش':'دبرياج','كلتش':'دبرياج','دبرياش':'دبرياج','ديسك':'دسك','فوانيس':'فانوس','فلاتر':'فلتر','رفارف':'رفرف','طلمبه':'طرمبه','طلمبات':'طرمبه','طرمبات':'طرمبه','ميه':'مياه','هوا':'هواء','تيواني':'تايواني','تايلندي':'تايلاندي','بوجيهات':'بوجيه','مرايه':'مرايه','مرآة':'مرايه','اكصدامات':'اكصدام','بامبر':'اكصدام'}
def word(w):
    if w.startswith('وال') and w[3:] in dirs.keys() | cars | parts:w=w[1:]
    if w.startswith('ال') and w not in cars and w not in aliases and len(w)>4:w=w[2:]
    w=fix.get(w,w)
    if w.endswith('ه') and w[:-1] in dirs:w=w[:-1]
    return w
def terms(t):return [word(w) for w in normal(t).split()]
def ckey(t):return re.sub(r'\s+','',str(t or '').strip().casefold().translate(str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')))
def recode(t):return normal(t).replace(' ','')
class Catalogue:
    def __init__(self):
        self.full=defaultdict(set);self.names=defaultdict(set);self.canonical=defaultdict(set);self.docs={};self.posts=defaultdict(set);self.codes=defaultdict(set);self.raw={};self.origins={};self.vehicles=Counter()
    def add(self,x):
        i=x['id']
        if i in self.raw:
            for w in self.docs[i]:self.posts[w].discard(i)
            self.codes[self.raw[i][0]].discard(i)
            self.names[self.raw[i][2]].discard(i)
            self.full[self.raw[i][3]].discard(i)
            self.canonical[recode(self.raw[i][0])].discard(i)
            self.vehicles.subtract(self.raw[i][1])
        code=ckey(x.get('code'))
        vehicles=terms(x.get('vehicle'))
        name=normal(x['name'])
        full=normal(x['name']+' '+str(x.get('code') or ''))
        self.full[full].add(i)
        self.raw[i]=(code,vehicles,name,full)
        self.names[name].add(i)
        if recode(code):self.canonical[recode(code)].add(i)
        self.vehicles.update(vehicles)
        self.origins[i]=origin(x)
        doc=set(terms(' '.join(str(x.get(k) or '') for k in ('name','alias','vehicle','model','years','brand','code','fits'))))
        for a,b in re.findall(r'(?<![\w-])((?:19|20)\d\d)\s*[-–—/]\s*((?:19|20)\d\d)(?![\w-])',str(x.get('years') or '')+' '+str(x.get('name') or '')):
            if 0<=int(b)-int(a)<50:doc.update(map(str,range(int(a),int(b)+1)))
        self.docs[i]=doc
        for w in doc:self.posts[w].add(i)
        if code:self.codes[code].add(i)
    def hascar(self,w):return w in cars or self.vehicles[w]>0 and w not in parts
    def parse(self,q):
        ent={};piece=[]
        for w in normal(q).split():
            if w in aliases:ent['origin']=aliases[w];continue
            w=word(w)
            if w in dirs:ent[dirs[w]]=w
            elif self.hascar(w):ent['car']=w
            elif re.fullmatch('(19|20)[0-9]{2}',w):ent['year']=w
            elif w in parts:piece.append(w)
            elif re.fullmatch('[a-z]+[0-9]+[a-z0-9]*|[0-9]+[a-z]+',w):ent['model']=w
        if piece:ent['part']=' '.join(dict.fromkeys(piece))
        return ent
    def valid(self,i,ent):
        if ent.get('origin') and self.origins[i]!=ent['origin']:return False
        doc=self.docs[i]
        for k in ('car','side','end','year','model','part'):
            if k in ent and not set(ent[k].split())<=doc:return False
        return True
catalog=Catalogue()

def search(s,q,filters,limit,offset,scope):
    s.require(isinstance(q,str) and len(q)<=500 and type(limit)==int and 0<limit<=1000000 and type(offset)==int and offset>=0,'راجع نص البحث أو الصفحة')
    ent=catalog.parse(q)
    code=(catalog.codes.get(ckey(q),set()) | catalog.names.get(normal(q),set()) | catalog.full.get(normal(q),set())) if q.strip() else None
    if q.strip() and not code:code=catalog.canonical.get(recode(q))
    if ' ' in q.strip() and not catalog.names.get(normal(q)):
        name,tail=q.strip().rsplit(None,1)
        code=(catalog.names.get(normal(name),set()) & catalog.canonical.get(recode(tail),set())) or code
    if code:
        scope=sorted(code if scope is None else code.intersection(scope))
        ent={}
    if filters.get('origin'):ent['origin']=filters['origin']
    if not q.strip() and not ent and not filters.get('quality'):
        return dict(s.ranked(q,filters,limit,offset,scope),suggestions=[])
    pool=scope
    if not code:
        for key in ('car','side','end','year','model','part'):
            for w in ent.get(key,'').split():
                ids=catalog.posts.get(w,set())
                pool=ids if pool is None else ids.intersection(pool)
    if pool is None:pool=s.parts
    valid=[]
    for i in pool:
        if i not in s.parts or not catalog.valid(i,ent):continue
        x=s.parts[i]
        if filters.get('minQty') and (x['qty'] or 0)<int(filters['minQty']):continue
        quality=filters.get('quality')
        if quality=='رصيد مجهول' and x['qty']!=None:continue
        if quality=='سعر ناقص' and x['price']:continue
        if quality=='كود مكرر' and len(catalog.codes.get(ckey(x['code']),()))<2:continue
        valid.append(i)
    stripped=' '.join(word(w) for w in normal(q).split() if w not in aliases)
    query='' if code else q if q.startswith('#') else stripped
    if not valid:return dict(count=0,items=[],suggestions=[])
    # Match canonical spellings, then re-rank with lexical and semantic evidence.
    r=s.ranked(query,filters,len(valid),0,valid)
    direct=[];near=[]
    tokens=set(stripped.split())
    for x in r['items']:
        if code or not x['similar'] or tokens<=catalog.docs[x['id']]:
            direct.append(dict(x,similar=False))
        elif len(near)<6:near.append(x)
    if code and len(direct)>1:
        for x in direct:x['duplicateCode']=len(catalog.canonical.get(recode(x['code']),()))>1
    if not direct and not near and query and s.semantic and not any(c.isdigit() for c in query):
        allowed=set(valid)
        for i,score in s.semantic.nearest(query,20):
            if score>.80 and i in allowed and not s.parts[i].get('archived') and not any(filters.get(k) for k in ('cat','sub','brand','vehicle','mode','max')):near.append(dict(s.parts[i],similar=True,semantic=True))
            if len(near)==5:break
    return dict(count=len(direct),items=direct[offset:offset+limit],suggestions=near if not offset else [])

filler=set(normal('ومنه متاح يركب اللي عايز انا عندي عندك عندنا معاك محتاج عايز عاوز عاوزة عايزه حضرتك يا ملك الملك طيب طب ممكن لو سمحت لوحده معلش بقولك ايه طيب فيه في عندكم موجود موجوده متوفر متوفره بكام سعر اسعار اسعارهم سعرهم سعره سعرها تمنه رصيد الرصيد انواع نوع انواعه منه منها من بتاع بتاعت دول بين عند حضرتك هل ولا لا كام كده هات هاتلي وريني شوفلي شوف ابحث دور على القطعه قطعة عربيه عربية موديل سنة الجديد عندكو لوحدها اي قولي قوللي بكامهم مقارنة قارن بينهم فرق الفرق ارخص واحد هم ايه واسعارهم وبكام كميه الكمية المتاح المتاحه طبعا و يا ريس باشا معلش عندنا').split())
def action_words(norm):
    return re.search(r'\b(بيع|بعت|نقص|خصم|زود|جرد|رجع|اشتريت|استلمت|اخصم|خد|عدل|خلي)\b',norm)
def route(s,b):
    msg=b.get('text')
    s.require(isinstance(msg,str) and 0<len(msg.strip())<=500,'اكتب الطلب')
    key=(owner.get(),thread.get())
    with mutex:
        now=time.monotonic()
        for k in list(states):
            if states[k]['at']<now-3600:states.pop(k)
        previous=states.get(key,{});prev=previous.get('filters',{})
    ctx=b.get('context',[])[:12]
    ctx=[i for i in ctx if type(i)==int and i in s.parts and not s.parts[i].get('archived')]
    if not ctx and b.get('continue'):ctx=previous.get('ids',[])
    a=s.assistant
    norm=normal(msg)
    clean,social=s.assistant_local.conversation.route(norm)
    clean=clean or norm
    ent=catalog.parse(clean)
    token=b.get('token')
    if token:
        pend=a.pending.get(token)
        if not pend or pend[1].get('_owner')!=key:return a.record(msg,'الطلب مش تابع للمحادثة دي أو انتهت صلاحيته.',op='توضيح',ids=ctx)
        if norm in ('ايوه','ايوا','اه','ماشي','تمام','اوك','ايوه اكد','اكد','اكد العمليه','موافق','نفذ','الغاء','الغي','لا') or re.match(r'^(لا )?(قصدي|خليها) ',norm):
            return s.v3.route(s,b)
        a.pending.pop(token,None)
    if norm in ('موضوع جديد','نبدا من جديد','انسي اللي فات'):
        states.pop(key,None)
        return a.record(msg,'تمام، نبدأ من جديد.',op='دردشة')
    if 'كود' in norm and re.search('مش معايا|مش عارف|من غير',norm):return a.record(msg,'اكتب اسم القطعة والعربية والاتجاه أو السنة لو تعرفها، مش لازم الكود.',op='مساعدة')
    if re.search('سعره زاد|سعرها زاد|امبارح|مبارح',norm):
        if len(ctx)!=1:return a.record(msg,'حدد قطعة واحدة عشان أراجع سجل سعرها.',op='توضيح',ids=ctx)
        x=s.parts[ctx[0]]
        changes=[e for e in s.logs.values() if e['after']['id']==x['id'] and e.get('before') and e['before']['price']!=e['after']['price']]
        last=changes[-1] if changes else None
        return a.record(msg,('آخر تغيير مسجل '+last['time'][:10]+' من '+str(last['before']['price'])+' إلى '+str(last['after']['price'])) if last else 'مفيش تغيير سعر مسجل للصنف ده.',[x],op='سجل السعر')
    if prev and re.search('بكام|منه كام|ارخص|انواع|اسعارهم|قطع',norm) and not ent:
        clean=norm;social=None
    if social and not ent:return a.record(msg,social,op='دردشة',ids=ctx)
    if re.search(r'\b(?:بقولك|استني|لحظه|ثانيه بس|انتظر|اسالك|هسالك|استنا|اتكلم معاك)\b',norm) and not ent and not any(w in catalog.posts for w in terms(norm) if len(w)>=4 and w not in filler):
        return a.record(msg,'معاك، خد وقتك.',op='دردشة',ids=ctx)
    hypot=re.search(r'\b(?:لو|فرضنا|افترض) (?:اني )?(بعت|خدت|اخدت|خصمت|نقصت|زودت|اشتريت)',norm)
    slots=[catalog.parse(w) for w in clean.split()]
    models={'هايس','هايلوكس','يورفان','فيجو','ميكروباص','مكروباص'}
    if any(d.get('car') in models for d in slots) and any(d.get('car') in cars-models for d in slots):
        for d in slots:
            if d.get('car') in models:ent['description']=d.pop('car')
            elif 'car' in d:ent['car']=d['car']
    origins=list(dict.fromkeys(d['origin'] for d in slots if 'origin' in d))
    if len(origins)>1 and not action_words(norm):
        filters={**(prev if not ent.get('part') else {}),**ent}
        query=' '.join(filters[k] for k in ('part','car','model','year','side','end','description') if k in filters)
        if not query:return a.record(msg,'حدد اسم القطعة للمقارنة الأول.',op='توضيح')
        with s.lock:groups=[s.search(query,dict(origin=o),limit=5) for o in origins[:4]]
        items=[x for group in groups for x in group['items']]
        return a.record(msg,' • '.join(o+' '+str(r['count'])+' تطابق' for o,r in zip(origins,groups)),items,op='مقارنة')
    if any(len({d[k] for d in slots if k in d})>1 for k in ('car','side','end','origin','year')):
        return a.record(msg,'في أكتر من اختيار. حدد عربية واتجاه ونوع واحد لكل بحث.',op='توضيح')
    action=re.search(r'\b(بيع|بعت|نقص|خصم|زود|جرد|رجع|اشتريت|استلمت|اخصم|خد)\b',norm)
    if action and not hypot and action[0] in ('بعت','بيع') and re.search(r'\s+و',norm):
        chunks=re.split(r'\s+و\s*',msg[action.end():].strip(' ؟?'))
        planned=[]
        for chunk in chunks:
            m=re.fullmatch(r'(\d+|واحد|واحده|اتنين|تلاته|اربعه|خمسه)\s+(?:من\s+)?(\S+)',chunk)
            if not m or not catalog.canonical.get(recode(m[2])):break
            n=int(m[1]) if m[1].isdigit() else {'واحد':1,'واحده':1,'اتنين':2,'تلاته':3,'اربعه':4,'خمسه':5}[m[1]]
            choices=s.search(m[2],limit=12)['items']
            planned.append(dict(code=m[2],qty=n,item=choices[0] if len(choices)==1 else None,choices=choices))
        if len(planned)==len(chunks)>1:return a.record(msg,'راجع الأنواع المكررة وإجمالي البيع قبل التأكيد.',batch=planned,kind='بيع',op='بيع')
        return a.record(msg,'اكتب العدد وكود كل بند على حدة. مفيش خصم.',op='توضيح')
    if hypot or action:
        codes=[w for w in msg.strip(' ؟?').split() if (not w.isdecimal() or len(w)>=5) and recode(w) in catalog.canonical and any(c.isdigit() for c in w)]
        numberWords={'واحد':'1','واحده':'1','اتنين':'2','اثنين':'2','تلاته':'3','ثلاثه':'3','اربعه':'4','خمسه':'5','سته':'6','سبعه':'7','تمانيه':'8','تسعه':'9','عشره':'10'}
        nums=[numberWords.get(w,w) for w in norm.split()]
        numbers=[w for w in nums if w.isdigit() and not re.fullmatch(r'(19|20)\d{2}',w) and not any(w in normal(c).split() for c in codes)]
        if ent.get('part') or codes:
            query=codes[0] if codes else ' '.join(ent.values())
            results=s.search(query,limit=12)
            ctx=[x['id'] for x in results['items']]
            if len(codes)>1:
                options=[s.search(c,limit=12)['items'] for c in codes]
                return a.record(msg,'راجع كل بند واختار النوع عند تكرار الكود. مفيش خصم.',[x for group in options for x in group],op='توضيح')
            if len(ctx)!=1:return a.record(msg,'حدد صنف واحد الأول. مفيش تغيير.',results['items'],ids=ctx,op='توضيح')
        if len(numbers)>1 or ((codes or 'year' in ent) and not numbers):
            return a.record(msg,'حدد العدد لوحده بعد اختيار الصنف. السنة والكود مش كمية.',ids=ctx,op='توضيح')
        if len(ctx)==1 and len(numbers)==1 and not re.search(r'جنيه|بسعر|بكام|سعر|\d[.,٫]\d',msg):
            x=s.parts[ctx[0]];n=int(numbers[0])
            plus=(hypot or action)[0].split()[-1] in ('زود','زودت','اشتريت','استلمت')
            if hypot:
                if x['qty']==None:return a.record(msg,'الرصيد مش مسجل.',[x],op='حساب')
                after=x['qty']+(n if plus else -n)
                return a.record(msg,(f"هيفضل {after}" if after>=0 else "الرصيد مش كفاية")+' • حساب بس، مفيش تغيير.',[x],op='حساب')
            if action[0] in ('بيع','بعت','خد'):
                return a.proposal(msg,x,'خصم',n,None,sale=True)
            if action[0] in ('اشتريت','استلمت'):
                return a.record(msg,'راجع المورد ورقم الفاتورة وتكلفة الشراء قبل الحفظ.',ids=ctx,op='توريد',batch=[dict(item=x,qty=n)],kind='توريد')
            if action[0] not in ('جرد','رجع') and (codes or 'year' in ent):
                return a.proposal(msg,x,'زيادة' if plus else 'خصم',n,None)
        if not hypot and ('year' in ent or codes):return a.record(msg,'راجع الكمية والسعر كل واحد لوحده.',ids=ctx,op='توضيح')
    if hypot:
        if len(ctx)!=1:return a.record(msg,'حدد صنف واحد عشان أحسب من غير تعديل.',ids=ctx,op='توضيح')
        return a.ask(dict(b,text=norm,context=ctx))
    write=re.search(r'\b(?:بيع|بعت|خصم|اخصم|نقص|نقصلي|زود|زودلي|زودنا|استلمت|ورد|خد|عدل|خلي|غير|رجع|اضف|ضيف|سميها|سجل|جرد|جردت|وصلني|اشتريت|ارفع|اضافه|تراجع|اكد|الغي|الغاء)\b',clean)
    if write or re.search('نواقص|اللي خلص|قربت تخلص',clean):
        if write and write[0] in ('جرد','جردت','رجع') and 'اخر' not in norm:
            if len(ctx)==1 and re.search(r'\d+',clean):
                x=s.parts[ctx[0]]
                n=int(re.findall(r'\d+',clean)[0])
                op='جرد' if write[0]!='رجع' else 'مرتجع'
                return a.record(msg,'راجع الصنف والعدد في شاشة '+op+' قبل الحفظ.',ids=ctx,op=op,batch=[dict(item=x,qty=n)],kind=op)
            return a.record(msg,'حدد القطعة والعدد بالأرقام الأول.',op='توضيح',ids=ctx)
        return s.v3.route(s,dict(b,context=ctx))
    if ctx and re.search(r'\b(?:التاني|الثاني|الاول|التالت|اتنين|تلاته)\b',norm) and not ent:return a.ask(dict(b,context=ctx))
    needed=re.search(r'\b(\d+) (?:قطع|قطعه|حبات)\b',norm)
    if needed and prev:clean='';ent={}
    code=next((w for w in msg.strip(' ؟?').split() if recode(w) in catalog.canonical and ((norm==normal(w) and not ent and (w.isascii() or any(c.isdigit() for c in w))) or 'كود' in norm.split() or (not w.isdecimal() and any(c.isdigit() for c in w) and len(w)>=4 and not ent.get('part')))),None)
    if code or '#' in msg:
        q=code or next((w for w in clean.split() if w.startswith('#')),'')
        ent={'code':q}
    else:
        leftover=[word(w) for w in clean.split() if w not in filler and w not in aliases and word(w) not in dirs and not catalog.hascar(word(w)) and word(w) not in parts and w not in ent.values()]
        follow=bool(prev and not ent.get('part') and (ent or not leftover))
        if follow:
            merged=dict(prev)
            if 'car' in ent and ent['car']!=prev.get('car'):
                for k in ('model','year','code','origin','description'):merged.pop(k,None)
            merged.update(ent);ent=merged
        if not ent and ctx and (not leftover or re.search(r'التاني|الاول|التالت|اتنين|تلاته',norm)):
            return a.ask(dict(b,context=ctx))
        if not ent and not any(w in catalog.posts for w in leftover):
            return s.v3.route(s,b)
        if not ent.get('part') and not follow and leftover:ent['description']=' '.join(leftover)
        if ent.get('part') and not follow:
            extra=[w for w in leftover if w in catalog.posts and w not in ('ايه','تاني','عربيه','الف','صباح','خير','سلام','عليكم','اهلا')]
            if extra:ent['description']=' '.join([ent.get('description',''),*extra]).strip()
        q=ent.get('code') or ' '.join(ent[k] for k in ('part','car','model','year','side','end','description') if k in ent)
    intent='أرخص' if 'ارخص' in norm else 'مقارنة' if re.search('قارن|فرق',norm) else 'بحث'
    with s.lock:
        r=s.search(q,dict(minQty=int(needed[1]) if needed else 0,origin=ent.get('origin',''),sort=intent=='أرخص',mode='متاح' if intent=='أرخص' or 'متاح' in norm else ''),limit=12)
    items=r['items']
    if intent=='أرخص':items=[x for x in items if x['price'] is not None and x['price']>0][:1]
    ids=[x['id'] for x in items]
    states[key]=dict(at=now,filters=ent,ids=ids,intent=intent)
    lines=[]
    for x in items[:5]:
        stock='الرصيد غير مسجل' if x['qty']==None else 'نفد' if x['qty']==0 else 'متاح '+str(x['qty'])
        lines.append(' • '.join(filter(None,[x['name'],x.get('brand'),s.assistant_local.money(x['price']),stock])))
    answer=('\n'.join(lines) if lines else 'مفيش تطابق مؤكد مع '+(q or ent.get('origin',''))+'، راجع العربية أو الكود.')
    return a.record(msg,answer,items,ids=ids,op=intent,entities=ent,lookup=dict(q=q,origin=ent.get('origin',''),minQty=int(needed[1]) if needed else 0,mode='متاح' if intent=='أرخص' or 'متاح' in norm else '',sort=intent=='أرخص'),count=r['count'],suggestions=r.get('suggestions',[]))
