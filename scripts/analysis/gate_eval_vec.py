import sys, json, time
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import query as _q, os as _o
_q.HYBRID_E5_WEIGHT=float(_o.environ.get('HW','0'))
from query import GraphRAG
T = '/home/user/vat-chatbot/graphrag/tests/'
FILL = ['เมื่อไหร่', 'ใช่ไหม', 'ครับ', 'ยังไง', 'นะ']
import os
G = GraphRAG(use_vectors=os.environ.get('VEC')=='1')
L = lambda f: json.load(open(T + f, encoding='utf-8'))['cases']
ANSD = ('ok', 'needs_channel'); BLK = ('needs_expert', 'out_of_scope')
def st(q, ch): return G.answer(q, ch)['status']
def run(name, cases, with_fill=True):
    rows = []
    for c in cases:
        q, ch = c['q'], c.get('ch'); plain = st(q, ch); fv = {}
        if with_fill:
            for f in FILL: fv[f] = st(q + ' ' + f, ch)
        rows.append(dict(q=q, ch=ch, plain=plain, fill=fv))
    return rows
out = {}
t0 = time.time()
out['oos'] = run('oos', L('gate_oos.json'))
out['ans'] = run('ans', L('gate_answerable.json'))
out['exp'] = run('exp', L('gate_expert.json'))
out['held'] = run('held', L('gate_expert_heldout.json'))
def summarize(o):
    s = {}
    r = o['oos']; s['OOS: ปกติหลุด (ไม่ใช่ out_of_scope)'] = sum(1 for x in r if x['plain'] != 'out_of_scope'); s['OOS: ต่อท้ายคำพูดแล้วหลุด'] = sum(1 for x in r for v in x['fill'].values() if v != 'out_of_scope'); s['OOS: ทั้งหมด'] = len(r)
    r = o['ans']; s['ตอบได้: ปกติตอบได้'] = sum(1 for x in r if x['plain'] in ANSD); s['ตอบได้: ทั้งหมด'] = len(r)
    s['ตอบได้: ต่อท้ายคำพูดแล้วเสียสถานะตอบได้ (ตอบได้→ไม่ได้)'] = sum(1 for x in r if x['plain'] in ANSD for v in x['fill'].values() if v not in ANSD)
    s['ตอบได้: ข้อที่ปกติตอบได้ (คูณคำพูด 5)'] = sum(5 for x in r if x['plain'] in ANSD)
    r = o['exp']; s['ส่งผู้เชี่ยวชาญ: ปกติถูกกัน (needs_expert)'] = sum(1 for x in r if x['plain'] == 'needs_expert'); s['ส่งผู้เชี่ยวชาญ: ปกติถูกกัน (needs_expert/OOS)'] = sum(1 for x in r if x['plain'] in BLK); s['ส่งผู้เชี่ยวชาญ: ทั้งหมด'] = len(r)
    s['ส่งผู้เชี่ยวชาญ: ต่อท้ายคำพูดแล้วหลุดไปตอบ'] = sum(1 for x in r if x['plain'] in BLK for v in x['fill'].values() if v in ANSD)
    r = o['held']; s['held-out ในสโคปแต่ข้อมูลไม่พอ: ถูกกัน (needs_expert/OOS)'] = sum(1 for x in r if x['plain'] in BLK); s['held-out: ทั้งหมด'] = len(r)
    s['held-out: ต่อท้ายคำพูดแล้วหลุดไปตอบ'] = sum(1 for x in r if x['plain'] in BLK for v in x['fill'].values() if v in ANSD)
    return s
out['summary'] = summarize(out)
json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False)
for k, v in out['summary'].items(): print(k, v)
print('วินาที', round(time.time() - t0))
