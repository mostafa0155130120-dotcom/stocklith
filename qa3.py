"""Destructive synthetic fixture suite, exclusively on --test port and blank or QA-only DB."""
import urllib.request as u,urllib.error,io,json,gzip,uuid,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/"runtime/main"))
import openpyxl
url='http://127.0.0.1:18643'
def req(path,data=None,status=200):
    r=u.Request(url+'/api/'+path,None if data is None else data if isinstance(data,bytes) else json.dumps(data).encode(),headers={'Origin':url,'Content-Type':'application/json'})
    try:
        with u.urlopen(r,timeout=170) as res:
            assert status==res.status,path
            buf=res.read()
            return buf if path.startswith(('report','backup','template')) else json.loads(buf)
    except urllib.error.HTTPError as e:
        assert e.code==status,(path,e.code,e.read()[:400])
def check():
    original=req('backup')
    state=json.loads(gzip.decompress(original))
    assert all(x['name'].startswith('تجربة') for x in state['part']),'Requires empty QA instance'
    if state['part']:
        token=req('upload/restore',gzip.compress(json.dumps(dict(part=[],log=[],chat=[],bill=[])).encode()))['token']
        req('import',dict(token=token,confirm=True))
    for name in ('voice','visual','speak','pronunciation','scan'):req(name,{},405)
    w=openpyxl.Workbook();w.remove(w.active)
    for j in range(2):
        sheet=w.create_sheet('S'+str(j))
        sheet.append(['بيانات اختبار']);sheet.merge_cells('A1:F1')
        sheet.append(['اسم الصنف','الكود','الماركة','الكمية','سعر البيع','العربية'])
        for i in range(j*6,j*6+6):sheet.append(['تجربة ديسك دبرياج '+str(i),'QA-'+str(i),'كوري سيكو 85' if i%2 else 'ياباني',7,475,'لاف'])
    stream=io.BytesIO();w.save(stream)
    preview=req('upload/excel',stream.getvalue())
    assert preview['count']==12 and len(preview['meta'])==2,preview
    confirm=lambda d:req('import',dict(token=d['token'],confirm=True))
    confirm(preview)
    assert req('search',dict(origin='كوري'))['count']==6
    assert req('search',dict(q='QA-1'))['items'][0]['code']=='QA-1'
    assert req('search',dict(q='ديسك كلاتش'))['count']>=12
    csv='name,code,qty,price\nتجربة ديسك دبرياج 0,QA-0,,490\nتجربة نقص,,bad,2'
    p=req('upload/excel',csv.encode())
    assert p['updates']==1 and p['errors'],p
    confirm(p)
    assert req('search',dict(q='QA-0'))['items'][0]['qty']==7
    def add(**item):return req('change',dict(op='إضافة',item=item))['after']
    x=add(name='تجربة فانوس',qty=0,family='A',origin='صيني')
    y=add(name='تجربة فانوس',qty=2,family='A',origin='ياباني')
    assert x['price']==None and req('search',dict(mode='ناقص'))['count']==0
    assert req('search',dict(mode='نفد'))['count']==1
    req('change',dict(op='إضافة',item=dict(name=x['name'],origin='صيني')),400)
    data=req('sync3',{})
    event=dict(uuid=str(uuid.uuid4()),op='خصم',id=y['id'],n=2,rev=y['rev'])
    args=dict(events=[event],shop=data['shop'],since=data['cursor'])
    for _ in range(2):assert req('sync3',args)['ack']==[event['uuid']]
    assert req('search',dict(mode='ناقص'))['count']==1
    event['uuid']=str(uuid.uuid4());assert req('sync3',args)['errors']
    for path in ('report','template','report?inventory=1&origin='+u.quote('كوري')):
        rows=list(openpyxl.load_workbook(io.BytesIO(req(path))).active.values)
        assert rows
        if 'origin' in path:assert len(rows)==7
    print('PASS multi-sheet, CSV, identity, null, export, alternative, origin, sync replay and stale stock',flush=True)
    state=req('backup')
    restored=req('upload/restore',state)
    assert restored['count']==14
    confirm(restored)
    assert json.loads(gzip.decompress(state))==json.loads(gzip.decompress(req('backup')))
    print('PASS restore',flush=True)
    for msg in ['بقولك إيه','طب استنى','كنت عايز أسألك','عامل إيه','عندي QA-1 بكام','خلّي سعر تجربة ديسك دبرياج 1 550 بدل 475']:
        t=time.monotonic();r=req('chat',dict(text=msg));print(msg,r.get('op'),r.get('ids',[])[:3],round(time.monotonic()-t,2),flush=True)
        assert not r.get('changed')
if __name__=='__main__':check()
