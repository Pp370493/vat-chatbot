import sys, json
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import query
from query import GraphRAG
T = '/home/user/vat-chatbot/graphrag/tests/'
L = lambda f: json.load(open(T + f, encoding='utf-8'))['cases']
G = GraphRAG(use_vectors=False)
A = ('ok', 'needs_channel'); B = ('needs_expert', 'out_of_scope')
UNSEEN = ['บอก', 'ตอบ', 'แจ้ง', 'เล่า', 'อธิบาย', 'โปรด', 'กรุณา', 'ทราบ']      # คำที่ไม่อยู่ในรายการคำพูด ใช้ดูการวางนัยทั่วไป
ans = L('gate_answerable.json')[::2]; exp = L('gate_expert.json'); held = L('gate_expert_heldout.json'); oos = L('gate_oos.json')[::3]
for K in [0, 3, 4, 5, 6]:
    query.COV_MIN_UNCOVERED = K
    st = lambda q, ch=None: G.answer(q, ch)['status']
    ansp = [(c, st(c['q'], c.get('ch'))) for c in ans]
    okp = [c for c, s in ansp if s in A]
    flips = sum(1 for c in okp for w in UNSEEN if st(c['q'] + ' ' + w, c.get('ch')) not in A)
    expb = [c for c in exp if st(c['q']) in B]
    leaks = sum(1 for c in expb for w in UNSEEN if st(c['q'] + ' ' + w) in A)
    hb = [c for c in held if st(c['q']) in B]
    hleaks = sum(1 for c in hb for w in UNSEEN if st(c['q'] + ' ' + w) in A)
    oosleak = sum(1 for c in oos for w in [''] + UNSEEN[:3] if st(c['q'] + (' ' + w if w else '')) != 'out_of_scope')
    print(f'K={K}: ตอบได้ปกติ {len(okp)}/{len(ans)} | คำแปลกท้ายประโยค: เสียสถานะ {flips}/{len(okp) * len(UNSEEN)} | ข้อมูลไม่พอ ถูกกัน {len(expb)}/{len(exp)} หลุดเมื่อมีคำแปลก {leaks}/{len(expb) * len(UNSEEN)} | held-out ถูกกัน {len(hb)}/{len(held)} หลุด {hleaks} | OOS หลุด {oosleak}', flush=True)
