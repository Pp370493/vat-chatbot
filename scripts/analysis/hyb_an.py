import sys, json, pickle, numpy as np
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
from query import GraphRAG
D = pickle.load(open('hyb_rows.pkl', 'rb')); rows = D['rows']; fids = D['fids']
G = GraphRAG(use_vectors=True); facts = G.facts
Fq = G.emb.encode([f"{facts[i]['subject']} {facts[i]['relation']} {facts[i]['object']} {facts[i]['quote']}" for i in fids], 'doc')
mq = Fq.mean(0); Fqc = Fq - mq; Fqc /= np.linalg.norm(Fqc, axis=1, keepdims=True)
for r in rows:
    qc = r['qv'] - mq; qc /= np.linalg.norm(qc); r['e5q'] = dict(zip(fids, map(float, Fqc @ qc)))
def rank(score):  # dict fid->score -> order list
    return [k for k, _ in sorted(score.items(), key=lambda x: -x[1])]
def sc(r, mode, w):
    gD, gV = r['gD'], r['gV']; d, e, eq = r['dice'], r['e5'], r['e5q']
    if mode == 'dice': return {k: gD[k] + 2 * max(d[k], 0) for k in gD}
    if mode == 'e5': return {k: gV[k] + 2 * max(e[k], 0) for k in gV}
    if mode == 'e5q': return {k: gV[k] + 2 * max(eq[k], 0) for k in gV}
    if mode == 'hyb':   # g(dice starts) + 2 dice + w e5
        return {k: gD[k] + 2 * max(d[k], 0) + w * max(e[k], 0) for k in gD}
    if mode == 'hybV':  # g(e5 starts)
        return {k: gV[k] + 2 * max(d[k], 0) + w * max(e[k], 0) for k in gV}
    if mode == 'hybq':
        return {k: gD[k] + 2 * max(d[k], 0) + w * max(eq[k], 0) for k in gD}
    if mode == 'hybz':  # e5 z-score ต่อคำถาม (บวกเฉพาะส่วนเกินค่าเฉลี่ย)
        v = np.array(list(e.values())); m, s = v.mean(), v.std() or 1
        return {k: gD[k] + 2 * max(d[k], 0) + w * max((e[k] - m) / s, 0) / 3 for k in gD}
    if mode == 'rrf':
        a = rank({k: gD[k] + 2 * max(d[k], 0) for k in gD}); b = rank({k: gD[k] + 2 * max(e[k], 0) for k in gD})
        ra = {k: i + 1 for i, k in enumerate(a)}; rb = {k: i + 1 for i, k in enumerate(b)}
        return {k: 1 / (60 + ra[k]) + w / (60 + rb[k]) for k in gD}
def stat(sub, mode, w):
    rs = []
    for r in sub:
        order = rank(sc(r, mode, w))
        for k in r['keys']:
            alts = k if isinstance(k, list) else [k]
            rs.append(min([order.index(a) + 1 for a in alts if a in order] or [10 ** 6]))
    N = len(rs); f = lambda t: sum(x <= t for x in rs) / N
    return N, f(1), f(3), f(5), sum(1 / x for x in rs if x < 10 ** 6) / N
tune = [r for r in rows if r['n'] in ('dev60', 'P40')]; held = [r for r in rows if r['n'] not in ('dev60', 'P40')]
grid = [('dice', 0), ('e5', 0), ('e5q', 0)] + [('hyb', w) for w in (0.5, 1, 2, 4, 8)] + [('hybV', w) for w in (1, 2, 4)] + [('hybq', w) for w in (1, 2, 4)] + [('hybz', w) for w in (0.5, 1, 2)] + [('rrf', w) for w in (0.5, 1)]
out = []
print('โหมด | w | ชุดปรับ N,@1,@3,@5,MRR | ชุดวัดทั่วไป N,@1,@3,@5,MRR')
for m, w in grid:
    a = stat(tune, m, w); b = stat(held, m, w); out.append((m, w, a, b))
    print(m, w, '|', a[0], *[f'{x:.3f}' for x in a[1:]], '|', b[0], *[f'{x:.3f}' for x in b[1:]])
pickle.dump(out, open('hyb_grid.pkl', 'wb'))
