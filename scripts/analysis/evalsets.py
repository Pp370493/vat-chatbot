import sys,json,collections;sys.path.insert(0,'/home/user/vat-chatbot/graphrag');sys.path.insert(0,'/tmp/claude-0/-home-user/50b145ec-8d6c-5baf-a286-1e13248ed4c3/scratchpad')
import importlib
from query import GraphRAG
G=GraphRAG(use_vectors=False)
def ids(p):
    s=set()
    for st in p['steps']:
        for f in st['facts']:
            s.add(f['id']); s|={a['id'] for a in f.get('also',[])}
    return s
def keyhit(k,got): return any(x in got for x in k) if isinstance(k,list) else k in got
def run(q,ch,keys,cat):
    p1=G.answer(q); p=p1; asked=False
    if p1['status']=='needs_channel' and ch: asked=True; p=G.answer(q,ch)
    got=ids(p); miss=[k for k in keys if not keyhit(k,got)]
    if cat=='1': ok=p1['status']=='out_of_scope'
    elif cat=='4': ok=p1['status']=='needs_expert'
    else: ok=(p['status']=='ok' and not miss)
    return dict(cat=cat,q=q,first=p1['status'],final=p['status'],mode=p['mode'],asked=asked,found=len(keys)-len(miss),total=len(keys),ok=ok)
def sets60():
    import q60; importlib.reload(q60)
    out=[]
    for cat,L in (('1',q60.C1),('2',q60.C2),('3',q60.C3),('4',q60.C4)):
        for d in L: out.append(run(d['q'],d.get('ch'),d.get('keys',[]),cat))
    return out
def setsR2():
    import q40r2,q40; out=[]
    for q in q40r2.CAT2: out.append(dict(run(q,None,[],'2'),set='R2-control',ok=None))
    for t,sp,q in q40r2.CAT4: out.append(dict(run(q,None,[],'4'),set='R2-cat4-'+sp))
    for st,q,_ in q40r2.CAT3: out.append(dict(run(q,None,[],'3'),set='R2-cat3',ok=None))
    for q in q40.Q['1 นอกขอบเขต']: out.append(dict(run(q,None,[],'1'),set='R2-cat1'))
    return out
def heldout():
    d=json.load(open('/home/user/vat-chatbot/graphrag/tests/heldout_cases.json',encoding='utf-8'))['cases']
    return [dict(run(c['q'],c['ch'],c['keys'],c['cat']),set='heldout') for c in d]
def summarize(rs,label):
    for c in '1234':
        r=[x for x in rs if x['cat']==c]
        if r: print(label,'หมวด',c,'ผ่าน',sum(1 for x in r if x['ok']),'/',len(r),'| statuses',dict(collections.Counter(x['final'] if x['cat'] in '23' else x['first'] for x in r)))
if __name__=='__main__':
    which=sys.argv[1]; out=sys.argv[2]
    rs={'dev60':sets60,'r2':setsR2,'held':heldout}[which]()
    json.dump(rs,open(out,'w',encoding='utf-8'),ensure_ascii=False)
    summarize(rs,which)
