# -*- coding: utf-8 -*-
"""ตรวจไฟล์ข้อเท็จจริง (facts/*.jsonl) กับข้อความต้นทางใน data/units.jsonl
กติกา: unit_id ต้องมีและเป็นฉบับปัจจุบัน, quote ต้องเป็นข้อความย่อยของข้อความต้นทางตรงตัว
(ปรับเฉพาะช่องว่าง เลขไทย และสระอำ) ใช้ '…' คั่นเมื่ออ้างหลายช่วงที่เรียงตามลำดับ, id ไม่ซ้ำ, ฟิลด์ครบ
รัน: python graphrag/verify_facts.py   (จากรากของ repo)  คืนรหัส 1 ถ้าพบข้อผิดพลาด"""
import glob, json, os, re, sys, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TD = str.maketrans('๐๑๒๓๔๕๖๗๘๙', '0123456789')
REQ = ('id', 'subject', 'relation', 'object', 'quote', 'unit_id', 'reviewed')
def norm(s):
    s = unicodedata.normalize('NFC', s).translate(TD).replace('ํา', 'ำ')
    return re.sub(r'[\s​\xa0]+', '', s)
def iter_unit_records(root=ROOT):
    """ทุกระเบียนหน่วย: data/units.jsonl (ชุด v8 ไม่แก้) ตามด้วยหน่วยเสริม data/supplement/units_supplement.jsonl (ข้อความที่ผู้ใช้ส่งภายหลัง)"""
    for rel in (('data', 'units.jsonl'), ('data', 'supplement', 'units_supplement.jsonl')):
        p = os.path.join(root, *rel)
        if not os.path.exists(p): continue
        for l in open(p, encoding='utf-8'):
            if l.strip(): yield json.loads(l)
def load_units(root=ROOT):
    return {u['id']: u for u in iter_unit_records(root) if u['level'] == 'L1'}
def quote_ok(quote, text):
    pos = 0; t = norm(text)
    for seg in [x for x in quote.split('…') if x.strip()]:
        n = norm(seg); i = t.find(n, pos)
        if i < 0: return False
        pos = i + len(n)
    return True
def verify(root=ROOT):
    U = load_units(root); errs = []; facts = []; seen = {}
    for p in sorted(glob.glob(os.path.join(root, 'graphrag', 'facts', '*.jsonl'))):
        for n, line in enumerate(open(p, encoding='utf-8'), 1):
            if not line.strip(): continue
            where = f'{os.path.basename(p)}:{n}'
            try: f = json.loads(line)
            except json.JSONDecodeError as e: errs.append(f'{where} JSON ไม่ถูกต้อง ({e.msg})'); continue
            miss = [k for k in REQ if k not in f]
            if miss: errs.append(f'{where} ขาดฟิลด์ {miss}'); continue
            if f['id'] in seen: errs.append(f'{where} id ซ้ำ {f["id"]} (เดิมที่ {seen[f["id"]]})')
            seen[f['id']] = where
            u = U.get(f['unit_id'])
            if not u: errs.append(f'{where} ({f["id"]}) unit_id {f["unit_id"]} ไม่มีในข้อมูล'); continue
            if not u.get('is_current'): errs.append(f'{where} ({f["id"]}) unit {f["unit_id"]} ไม่ใช่ฉบับปัจจุบัน')
            if not quote_ok(f['quote'], u.get('raw') or u.get('text') or ''): errs.append(f'{where} ({f["id"]}) quote ไม่ตรงข้อความต้นทางของ {f["unit_id"]}')
            for k in ('subject', 'relation', 'object'):
                if not str(f[k]).strip(): errs.append(f'{where} ({f["id"]}) {k} ว่าง')
            facts.append(f)
    return facts, errs
if __name__ == '__main__':
    facts, errs = verify()
    print(f'ข้อเท็จจริง {len(facts)} รายการ')
    if errs:
        print('พบข้อผิดพลาด', len(errs), 'ข้อ:'); [print(' -', e) for e in errs]; sys.exit(1)
    print('ผ่านทุกข้อ')
