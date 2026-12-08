# -*- coding: utf-8 -*-
"""เส้นชนิด "ลำดับเหตุผล" ระหว่างข้อเท็จจริง ใช้ไล่ประเด็นข้ามมาตรา เช่น
  ขายปุ๋ย (ม.81 (1)(ค))  --เป็นกรณีของ-->  สิทธิแจ้งอธิบดี (ม.81/3)  --กำหนดวิธีและเวลา-->  ยื่นคำขอภายใน 30 วัน (ประกาศ 57 ข้อ 3 / 159 ข้อ 4 / ม.85/1)
สร้างอัตโนมัติจากการอ้างอิงในตัวบท (atom refs ที่ลงถึงข้อย่อย + unit_links) ไม่ใช่การให้เหตุผลทั่วไป; ทุกเส้น reviewed=false"""
import re
from verify_facts import norm

TIME_ENTS = {'กำหนดเวลายื่นคำขอจดทะเบียน', 'คำขอจดทะเบียน (ภ.พ.01)'}

def channel_of_unit(uid):
    if uid.startswith('VAT57'): return '57'
    if uid.startswith('VAT159'): return '159'
    if uid.startswith('VAT234'): return '234'
    return 'RC'

def _anchors(f, atoms_by_unit):
    nq = norm(f['quote']); segs = [norm(x) for x in f['quote'].split('…') if norm(x)]
    return [a for a in atoms_by_unit.get(f['unit_id'], []) if norm(a['text']) in nq or any(sg in norm(a['text']) for sg in segs)]

def l0_cite(l0):
    """RC/81/1/ค -> 'มาตรา 81 (1) (ค)'; RC/81_3/1 -> 'มาตรา 81/3 (1)'"""
    m = re.match(r'RC/([\d_]+)((?:/[^/]+)*)$', l0)
    if not m: return ''
    parts = [x for x in m.group(2).split('/') if x and not re.fullmatch(r'p\d+', x)]
    return 'มาตรา ' + m.group(1).replace('_', '/') + ''.join(' (' + x + ')' for x in parts)

ORD = {1: 'หนึ่ง', 2: 'สอง', 3: 'สาม', 4: 'สี่', 5: 'ห้า', 6: 'หก', 7: 'เจ็ด', 8: 'แปด', 9: 'เก้า'}
def fact_paragraphs(facts, atoms):
    """ข้อเท็จจริงของประมวลที่ quote อยู่ในวรรคเดียว -> 'วรรคหนึ่ง' ฯลฯ (จาก L0 ของ atom ที่ตรง quote)"""
    by_unit = {}
    for a in atoms: by_unit.setdefault(a['unit_id'], []).append(a)
    out = {}
    for f in facts:
        if not f['unit_id'].startswith('RC_') or f.get('group') == 'reference': continue
        ps = {re.match(r'RC/[^/]+/p(\d+)', a['l0']).group(1) for a in _anchors(f, by_unit) if re.match(r'RC/[^/]+/p(\d+)', a['l0'])}
        if len(ps) == 1 and int(next(iter(ps))) in ORD: out[f['id']] = 'วรรค' + ORD[int(next(iter(ps)))]
    return out

def build(facts, atoms, unit_links):
    """facts: ข้อเท็จจริงกลุ่มตอบ (entities รวมแล้ว); atoms: atom กลุ่มตอบ; คืนรายการเส้น {a,b,type,basis,reviewed}"""
    by_unit = {}
    for a in atoms: by_unit.setdefault(a['unit_id'], []).append(a)
    ans = [f for f in facts if f.get('group') != 'reference']
    anchors = {f['id']: _anchors(f, by_unit) for f in ans}
    ul = {}
    for e in unit_links: ul.setdefault(e['a'], set()).add(e['b']); ul.setdefault(e['b'], set()).add(e['a'])
    edges = []
    for B in ans:
        # case_of: ข้อเท็จจริง A (มี atom ที่เป็นข้อย่อยปลายทางของ atom ในหน่วยของ B) -> B
        targets = {t: r['ref'] for a in anchors[B['id']] for r in a.get('refs', []) for t in r.get('atom_targets', [])}   # เฉพาะ atom ที่อยู่ใน quote ของ B
        if not targets: continue
        for A in ans:
            if A['unit_id'] == B['unit_id']: continue
            hit = [t for t in {a['l0'] for a in anchors[A['id']]} if t in targets]
            if hit: edges.append({'a': A['id'], 'b': B['id'], 'type': 'เป็นกรณีของ', 'basis': 'atom อ้าง ' + targets[hit[0]] + ' → ' + hit[0], 'cite': l0_cite(hit[0]), 'item': hit[0], 'reviewed': False})
    # กำหนดวิธีและเวลา: B (ปลายของ case_of) -> C ที่เกี่ยวกับการยื่นคำขอ/เวลา และหน่วยเชื่อมกับหน่วยของ B
    for B in {e['b'] for e in edges if e['type'] == 'เป็นกรณีของ'}:
        fb = next(f for f in ans if f['id'] == B)
        for C in ans:
            if C['unit_id'] == fb['unit_id'] or not (TIME_ENTS & set(C['entities'])): continue
            if C['unit_id'] in ul.get(fb['unit_id'], ()) and 'กำหนดเวลายื่นคำขอจดทะเบียน' in C['entities']:
                edges.append({'a': B, 'b': C['id'], 'type': 'กำหนดวิธีและเวลา', 'basis': 'หน่วยเชื่อมกัน ' + fb['unit_id'] + ' ↔ ' + C['unit_id'], 'reviewed': False})
    return edges
