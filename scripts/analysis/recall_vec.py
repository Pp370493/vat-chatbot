import sys, json
sys.path.insert(0, '/home/user/vat-chatbot/graphrag'); sys.path.insert(0, '/tmp/claude-0/-home-user/50b145ec-8d6c-5baf-a286-1e13248ed4c3/scratchpad')
from query import GraphRAG
from synonyms import expand_query
import q60
T = '/home/user/vat-chatbot/graphrag/tests/'
L = lambda f: json.load(open(T + f, encoding='utf-8'))['cases']
cases = []
for d in q60.C2 + q60.C3: cases.append(('dev60', d['q'], d.get('keys', [])))
for f, n in (('heldout_cases.json', 'held30'), ('paraphrase_cases.json', 'P40'), ('paraphrase_heldout.json', 'PH20'), ('paraphrase_heldout2.json', 'PH2')):
    for c in L(f):
        if c['cat'] in ('2', '3', '2/3') and c.get('keys'): cases.append((n, c['q'], c['keys']))
res = {}
for vec in (False, True):
    G = GraphRAG(use_vectors=vec)
    for n, q, keys in cases:
        r = G._ask(expand_query(q), 100000)   # ลำดับข้อเท็จจริงทั้งหมดที่ค้นได้ (ไม่ผ่านเกณฑ์/ด่านใด ๆ)
        order = [f['id'] for f in r['facts']]
        for k in keys:
            alts = k if isinstance(k, list) else [k]
            rank = min([order.index(a) + 1 for a in alts if a in order] or [10 ** 6])
            res.setdefault((n, vec), []).append(rank)
def stat(rs):
    N = len(rs); f = lambda k: sum(1 for r in rs if r <= k) / N
    mrr = sum(1 / r for r in rs if r < 10 ** 6) / N
    return N, f(1), f(3), f(5), f(12), mrr
print('ชุด | ตัวเลือก | จำนวนคีย์ | อยู่อันดับ 1 | ใน 3 | ใน 5 | ใน 12 | MRR')
for n in ['dev60', 'held30', 'P40', 'PH20', 'PH2', 'ALL']:
    for vec in (False, True):
        rs = sum([v for (m, w), v in res.items() if (n == 'ALL' or m == n) and w == vec], [])
        N, a, b, c, d, m = stat(rs)
        print(f"{n} | {'e5' if vec else 'Dice'} | {N} | {a:.2f} | {b:.2f} | {c:.2f} | {d:.2f} | {m:.3f}")
