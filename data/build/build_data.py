# -*- coding: utf-8 -*-
"""ตรวจโครงสร้างข้อมูล VAT chatbot ตาม data/SCHEMA.md
รัน: python data\\build\\build_data.py   (จากโฟลเดอร์ราก repo)
ออกด้วยรหัส 0 ถ้าผ่านทุกข้อ, 1 ถ้ามีข้อผิดพลาด (แสดงทุกข้อที่พบ)"""
import hashlib, json, os, re, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(HERE)
REF_LINE = re.compile(r'ดู(ประกาศ|คำสั่ง|คำวินิจฉัย|กฎกระทรวง)|แก้ไขเพิ่มเติมโดย|ยกเลิกโดย|rd\.go\.th')
STATUTE_FIELDS = {'id': str, 'kind': str, 'law': str, 'section': str, 'title': str, 'text': str,
                  'notes': list, 'source': str, 'is_current': bool, 'focus': str, 'keywords': list}
QA_FIELDS = {'id': str, 'question': str, 'answer': str, 'refs': list, 'source': str, 'reviewed': bool}

def read_jsonl(path, errors):
    rows = []
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            if not line.strip(): continue
            try: rows.append((n, json.loads(line)))
            except json.JSONDecodeError as e: errors.append(f'{os.path.relpath(path, DATA)}:{n} JSON ไม่ถูกต้อง ({e.msg})')
    return rows

def check_fields(rows, spec, where, errors):
    for n, r in rows:
        for k, t in spec.items():
            if k not in r: errors.append(f'{where}:{n} ขาดฟิลด์ {k}')
            elif not isinstance(r[k], t): errors.append(f'{where}:{n} ฟิลด์ {k} ต้องเป็น {t.__name__}')

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''): h.update(chunk)
    return h.hexdigest()

def validate(data=DATA):
    errors = []
    statute = []
    for p in sorted(glob.glob(os.path.join(data, 'statute', '*.jsonl'))):
        statute += [(n, r, os.path.basename(p)) for n, r in read_jsonl(p, errors)]
    qa = []
    for p in sorted(glob.glob(os.path.join(data, 'qa', '*.jsonl'))):
        qa += [(n, r, os.path.basename(p)) for n, r in read_jsonl(p, errors)]
    check_fields([(n, r) for n, r, _ in statute], STATUTE_FIELDS, 'statute', errors)
    check_fields([(n, r) for n, r, _ in qa], QA_FIELDS, 'qa', errors)
    ids = {}
    for n, r, f in statute + qa:
        i = r.get('id')
        if i in ids: errors.append(f'id ซ้ำ: {i} ({ids[i]} และ {f}:{n})')
        else: ids[i] = f'{f}:{n}'
    statute_ids = {r.get('id') for _, r, _ in statute}
    for n, r, f in statute:
        if isinstance(r.get('text'), str) and REF_LINE.search(r['text']):
            errors.append(f'{f}:{n} ({r.get("id")}) text มีบรรทัดอ้างอิง ให้ย้ายไป notes')
        if r.get('kind') not in ('statute', 'announcement'): errors.append(f'{f}:{n} kind ต้องเป็น statute หรือ announcement')
        if r.get('focus') not in ('หลัก', 'อ้างอิง'): errors.append(f'{f}:{n} focus ต้องเป็น หลัก หรือ อ้างอิง')
    for n, r, f in statute:
        for key in ('amends',):
            for ref in r.get(key) or []:
                if ref not in statute_ids: errors.append(f'{f}:{n} ({r.get("id")}) {key} อ้าง {ref} ที่ไม่มีในข้อมูล')
        sb = r.get('superseded_by')
        if sb is not None:
            if sb not in statute_ids: errors.append(f'{f}:{n} ({r.get("id")}) superseded_by อ้าง {sb} ที่ไม่มีในข้อมูล')
            if r.get('is_current') is not False: errors.append(f'{f}:{n} ({r.get("id")}) มี superseded_by แต่ is_current ไม่ใช่ false')
    for n, r, f in qa:
        for ref in r.get('refs') or []:
            if ref not in statute_ids: errors.append(f'{f}:{n} ({r.get("id")}) refs อ้าง {ref} ที่ไม่มีในตัวบท')
    # manifest ต้องตรงกับไฟล์จริง
    mp = os.path.join(data, 'manifest.json')
    if not os.path.exists(mp):
        errors.append('ไม่มี manifest.json')
    else:
        with open(mp, encoding='utf-8') as f: m = json.load(f)
        for rel, meta in (m.get('files') or {}).items():
            fp = os.path.join(data, rel)
            if not os.path.exists(fp): errors.append(f'manifest ระบุ {rel} แต่ไม่พบไฟล์'); continue
            if sha256(fp) != meta.get('sha256'): errors.append(f'sha256 ของ {rel} ไม่ตรงกับ manifest')
            if 'records' in meta:
                with open(fp, encoding='utf-8') as f: cnt = sum(1 for line in f if line.strip())
                if cnt != meta['records']: errors.append(f'{rel} มี {cnt} record แต่ manifest ระบุ {meta["records"]}')
    return errors, len(statute), len(qa)

if __name__ == '__main__':
    errs, ns, nq = validate()
    print(f'ตัวบท {ns} record, คำถาม-คำตอบ {nq} record')
    if errs:
        print('พบข้อผิดพลาด', len(errs), 'ข้อ:')
        for e in errs: print(' -', e)
        sys.exit(1)
    print('ผ่านทุกข้อ')
