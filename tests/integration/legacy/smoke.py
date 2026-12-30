import urllib.request as http, urllib.error, json, uuid
url='http://127.0.0.1:18643'
def post(path,**data):
    req=http.Request(url+'/api/'+path,json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':url})
    return json.load(http.urlopen(req))
def reject(fn):
    try:fn()
    except urllib.error.HTTPError as e:
        assert e.code==400
        return
    raise AssertionError('unexpected acceptance')
def find(i):
    return post('search',q='#'+str(i))['items'][0]
items=[find(i) for i in [1,2]]
assert all(x['name'].startswith('تجربة') for x in items)
ref=str(uuid.uuid4())
rows=[dict(id=x['id'],rev=x['rev'],qty=2,cost=85,reviewed=True) for x in items]
def prepare():
    return post('prepare',kind='توريد',number=ref,supplier='Demo',lines=rows)
rows[0]['reviewed']=False
reject(prepare)
rows[0]['reviewed']=True
t=prepare()['ticket']
assert find(1)['qty']==items[0]['qty']
batch=post('commit',ticket=t)
reject(lambda:post('commit',ticket=t))
for row,x in zip(rows,items):
    current=find(x['id'])
    assert current['qty']==x['qty']+2 and current['price']==x['price']
    row['rev']=current['rev']
second=prepare()['ticket']
reject(lambda:post('commit',ticket=second))
post('revert',group=batch['group'])
assert all(find(x['id'])['qty']==x['qty'] for x in items)
assert len(post('chat',text='بعت واحدة من #1 واتنين من #2')['batch'])==2
print('PASS: review, atomic receiving, duplicate guard, undo, compound commands')
