import sys, json, pickle, numpy as np
sys.path.insert(0, '/home/user/vat-chatbot/graphrag'); sys.path.insert(0, '.')
from query import GraphRAG, norm
from synonyms import expand_query
import q60
T = '/home/user/vat-chatbot/graphrag/tests/'
L = lambda f: json.load(open(T + f, encoding='utf-8'))['cases']
cases = []
for d in q60.C2 + q60.C3: cases.append(('dev60', d['q'], d.get('keys', [])))
for f, n in (('paraphrase_cases.json', 'P40'), ('heldout_cases.json', 'held30'), ('paraphrase_heldout.json', 'PH20'), ('paraphrase_heldout2.json', 'PH2')):
    for c in L(f):
        if c['cat'] in ('2', '3', '2/3') and c.get('keys'): cases.append((n, c['q'], c['keys']))
Gd = GraphRAG(use_vectors=False); Gv = GraphRAG(use_vectors=True)
assert Gv.emb is not None and len(Gv.fid) == 276
facts = Gv.facts; fids = Gv.fid
# เวกเตอร์ตัวบท (ในหน่วยความจำ)
Fq = Gv.emb.encode([f"{facts[i]['subject']} {facts[i]['relation']} {facts[i]['object']} {facts[i]['quote']}" for i in fids], 'doc')
Fq = Fq - Fq.mean(0); Fq /= np.linalg.norm(Fq, axis=1, keepdims=True)
def hopmap(G, q):
    starts = G.start_entities(q); hop = {s['entity']: 0 for s in starts}; fr = list(hop)
    for h in range(1, G.hops + 1):
        nx = []
        for e in fr:
            for nb in G.adj[e]:
                if nb not in hop: hop[nb] = h; nx.append(nb)
        fr = nx
    return hop
decay = {0: 1.0, 1: 0.45, 2: 0.2}
def gmap(hop):
    out = {}
    for fid, f in facts.items():
        if f.get('group') == 'reference': continue
        es = [e for e in f['entities'] if e in hop]
        if es: out[fid] = max(Gv.idf[e] * decay[hop[e]] for e in es)
    return out
rows = []
for n, q, keys in cases:
    qq = expand_query(q)
    qb = Gd._bg(norm(qq)); dice = {fid: Gd._dice(qb, Gd._bg(norm(f['subject'] + f['relation'] + f['object']))) for fid, f in facts.items()}
    qv = Gv.emb.encode([qq], 'query')[0]; qc = qv - Gv.mF; qc /= np.linalg.norm(qc)
    e5 = dict(zip(fids, map(float, Gv.F @ qc)))
    qm = qv - Gv.mF  # (ใช้ mF เดียวกับของเดิม สำหรับ Fq ใช้เวกเตอร์เฉลี่ยของตัวเอง)
    qcq = qv - np.mean(Gv.emb.encode([f"{facts[i]['subject']} {facts[i]['relation']} {facts[i]['object']} {facts[i]['quote']}" for i in fids[:1]], 'doc'), 0) * 0  # placeholder
    rows.append(dict(n=n, q=qq, keys=keys, dice=dice, e5=e5, gD=gmap(hopmap(Gd, qq)), gV=gmap(hopmap(Gv, qq)), qv=qv))
pickle.dump(dict(rows=rows, fids=fids), open('hyb_rows.pkl', 'wb'))
print(len(rows), 'queries', len(cases))
