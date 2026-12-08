import sys, json, random, collections
sys.path.insert(0,'/home/user/vat-chatbot/graphrag')
from query import GraphRAG
T='/home/user/vat-chatbot/graphrag/tests/'
L=lambda f:json.load(open(T+f,encoding='utf-8'))['cases']
rnd=random.Random(20261207)
def pick(items,n,key=None):
    items=list(items); rnd.shuffle(items)
    if key is None: return items[:n]
    by=collections.defaultdict(list)
    for x in items: by[key(x)].append(x)
    out=[]; ks=sorted(by,key=str)
    while len(out)<n and any(by.values()):
        for k in ks:
            if by[k] and len(out)<n: out.append(by[k].pop())
    return out
rows=[]
def add(src,grp,cs):
    for c in cs: rows.append(dict(src=src,grp=grp,q=c['q'],ch=c.get('ch',c.get('channel'))))
add('gate_answerable','ตอบได้ตามประกาศ/ประมวล',pick(L('gate_answerable.json'),40,lambda c:c.get('ch')))
ho=L('heldout_cases.json'); add('heldout_cases','ตอบได้ (ชุดแยก)',pick(ho,14))
pp=L('paraphrase_cases.json')+L('paraphrase_heldout.json')+L('paraphrase_heldout2.json')
add('paraphrase','ภาษาพูด/คำเรียกทั่วไป',pick([c for c in pp if c['cat']!='1'],30))
add('chain_cases','หลายขั้นตอน/ข้ามมาตรา',pick(L('chain_cases.json'),10))
add('gate_expert','ในสโคปแต่ข้อมูลอาจไม่พอ',pick(L('gate_expert.json'),15)); add('gate_expert_heldout','ในสโคปแต่ข้อมูลอาจไม่พอ',pick(L('gate_expert_heldout.json'),8))
add('gate_oos','นอกสโคป',pick(L('gate_oos.json'),20))
seen=set(); R=[]
for r in rows:
    if r['q'] in seen: continue
    seen.add(r['q']); R.append(r)
rnd.shuffle(R)
G=GraphRAG(use_vectors=False)
for i,r in enumerate(R,1):
    r['id']='G%03d'%i
    p=G.answer(r['q'],r['ch'])
    r['status']=p['status']; r['cites']=' | '.join(c['label'] for c in p.get('citations',[])); r['text']=p.get('text','')
json.dump(R,open('gold_rows.json','w',encoding='utf-8'),ensure_ascii=False)
print(len(R),collections.Counter(r['grp'] for r in R),collections.Counter(r['status'] for r in R))
