import ssl, http.cookiejar
from qa3 import *
def test():
    before=req('backup')
    assert all(x['name'].startswith('تجربة') for x in json.loads(gzip.decompress(before))['part'])
    base=req('search',dict(q='QA-1'))['items'][0]
    p=req('chat',dict(text='خلّي سعر تجربة ديسك دبرياج 1 550 بدل 475'))
    assert p['token'],p
    assert req('chat',dict(text='أكد',token=p['token']))['changed']
    assert not req('chat',dict(text='أكد',token=p['token'])).get('changed')
    print('price + replay passed')
    def row(i):return req('search',dict(q='QA-'+str(i)))['items'][0]
    def buy(kind,idx):
        rows=[dict(id=x['id'],rev=x['rev'],qty=1,reviewed=True,cost=180,price=600,supplierText='ديسك كلاتش') for x in map(row,idx)]
        return dict(kind=kind,number='A01',supplier='test',lines=rows)
    for kind in ['بيع','مرتجع','أسعار','جرد','توريد']:
        p=req('prepare',buy(kind,[2,3]))
        event=req('commit',dict(ticket=p['ticket']))
        req('commit',dict(ticket=p['ticket']),400)
        if kind=='توريد':
            assert row(2)['price']==475
            preview=buy(kind,[2,3])
            try:
                q=req('prepare',preview)
            except AssertionError as ex:
                assert '400' in str(ex)
            else:req('commit',dict(ticket=q['ticket']),400)
        req('revert',dict(group=event['group']))
        assert row(2)['qty']==7 and row(2)['price']==475
        print(kind,'OK')
    req('mobile',dict(start=False))
    try:
        for role in ('viewer','seller','manager'):
            a=req('mobile',dict(start=True,tls=True,role=role))
            cert=u.urlopen(url+'/api/trust-root').read()
            ctx=ssl.create_default_context(cadata=cert)
            agent=u.build_opener(u.HTTPSHandler(context=ctx),u.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            def phone(path,data,status=200):
                try:
                    r=agent.open(u.Request(a['origin']+'/api/'+path,json.dumps(data).encode(),headers={'Origin':a['origin'],'Content-Type':'application/json'}))
                    assert r.status==status
                    return json.load(r)
                except urllib.error.HTTPError as ex:assert ex.code==status,(ex.code,ex.read()[:100])
            phone('sync3',{},403)
            token=phone('pair',dict(code=a['code']))
            pending=req('pair-status')['requested']
            req('mobile',dict(decision=pending['id'],allow=True))
            phone('pair',dict(poll=token['poll']))
            snap=phone('sync3',{})
            assert snap['role']==role
            if role!='manager':phone('change',dict(op='سعر'),403)
            req('mobile',dict(revoke=req('pair-status')['devices'][0]['id']))
            phone('sync3',{},403)
            print('trusted local TLS + role + revoke:',role)
    finally:req('mobile',dict(start=False))
    stage=req('upload/restore',before)
    req('import',dict(token=stage['token'],confirm=True))
test()
