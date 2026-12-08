import sys, json
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import query
from query import GraphRAG
T = '/home/user/vat-chatbot/graphrag/tests/'
L = lambda f: json.load(open(T + f, encoding='utf-8'))['cases']
G = GraphRAG(use_vectors=False)
rec = []
orig = G._coverage
def wrap(*a, **k):
    v = orig(*a, **k); rec.append(v); return v
G._coverage = wrap
A = ('ok', 'needs_channel'); B = ('needs_expert', 'out_of_scope')
UNSEEN = ['บอก', 'ตอบ', 'แจ้ง', 'เล่า', 'อธิบาย', 'โปรด', 'กรุณา', 'ทราบ']
def run(q, ch=None):
    rec.clear(); p = G.answer(q, ch); return p['status'], (rec[0] if rec else None)
out = {'ans_plain': [], 'ans_unseen_flip': [], 'exp_plain_blocked': [], 'exp_plain_miss': [], 'held': []}
for c in L('gate_answerable.json'):
    s, v = run(c['q'], c.get('ch'))
    if s in A:
        out['ans_plain'].append(v)
        for w in UNSEEN[:4]:
            s2, v2 = run(c['q'] + ' ' + w, c.get('ch'))
            if s2 not in A: out['ans_unseen_flip'].append((round(v, 2) if v is not None else None, round(v2, 2) if v2 is not None else None))
for c in L('gate_expert.json') + L('gate_expert_heldout.json'):
    s, v = run(c['q'])
    (out['exp_plain_blocked'] if s in B else out['exp_plain_miss']).append(None if v is None else round(v, 2))
import collections
f = lambda xs: sorted(round(x, 2) for x in xs if x is not None)
print('answerable plain coverage (sorted, lowest 12):', f(out['ans_plain'])[:12])
print('answerable flips with unseen word (plain cov -> new cov):', out['ans_unseen_flip'])
print('expert blocked (coverage values, None = blocked by action/other):', sorted(out['exp_plain_blocked'], key=lambda x: (x is None, x)))
print('expert missed (coverage values):', sorted(out['exp_plain_miss'], key=lambda x: (x is None, x)))
