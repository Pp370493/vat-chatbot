# -*- coding: utf-8 -*-
"""ตรวจข้อมูลเอกสารแนบ: ข้อความอ้างต้องมีในหน่วยตัวบท, id ไม่ซ้ำ, ประเภทผู้ยื่นถูกต้อง, ความต่างตรงกับตารางแนบ"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'graphrag')]
from verify_facts import quote_ok, load_units
import documents_spec as D
def verify():
    errs = []
    units = load_units()
    ids = [x['id'] for x in D.DOCS + D.ACTIONS]
    if len(ids) != len(set(ids)): errs.append('id ซ้ำ')
    req = json.load(open(os.path.join(ROOT, 'data/ตัวชี้และตาราง/doc_requirements.json'), encoding='utf-8'))
    rows = {str(r['id']): r for r in req['rows']}
    nq = 0
    for x in D.DOCS + D.ACTIONS:
        for s in x['statute']:
            if s.get('source') == 'ผู้ตรวจ': continue
            nq += 1
            u = units.get(s['unit_id'])
            if not u: errs.append(f"{x['id']}: ไม่พบหน่วย {s['unit_id']}"); continue
            txt = u if isinstance(u, str) else (u.get('text') or u.get('content') or '')
            if not quote_ok(s['quote'], txt): errs.append(f"{x['id']} {s['unit_id']}: ข้อความอ้างไม่ตรงตัวบท: {s['quote'][:50]}")
            bad = [a for a in s['applies'] if a not in D.ALL]
            if bad: errs.append(f"{x['id']}: ประเภทผู้ยื่นผิด {bad}")
    for d in D.DOCS:
        if d['pdf_row'] and d['pdf_row'] not in rows: errs.append(f"{d['id']}: ไม่พบแถว {d['pdf_row']} ในตารางแนบ")
    flagged = {str(r['id']) for r in req['rows'] if r.get('differs_from_statute_text') is True}
    mine = {d['pdf_row'] for d in D.DOCS if d['comparison'] == 'ต่างกัน'}
    if flagged != mine: errs.append(f'แถวต่างกันไม่ตรงตารางแนบ: ตาราง={sorted(flagged)} ของเรา={sorted(mine)}')
    covered = {d['pdf_row'] for d in D.DOCS if d['pdf_row']}
    for r in rows:
        if r not in covered: errs.append(f'แถวตารางแนบ {r} ไม่มีในรายการเอกสาร')
    return errs, nq
if __name__ == '__main__':
    e, n = verify(); print(f'ตรวจ {n} ข้อความอ้าง'); print('\n'.join(e) if e else 'ผ่านทุกข้อ'); sys.exit(1 if e else 0)
