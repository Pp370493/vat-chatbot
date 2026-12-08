# -*- coding: utf-8 -*-
"""นำผลที่ผู้ตรวจกรอกในไฟล์ Excel "กำหนดเอนทิตีด้วยมือ" กลับเข้า data/entity_overrides.json (ข้อเสนอแก้เอนทิตีข้อ 6)
รัน: python graphrag/import_overrides.py <ไฟล์.xlsx> [--dry-run]
แล้วสร้างกราฟใหม่: python graphrag/build_graph.py && python graphrag/build_standalone.py

ชีต "ข้อเท็จจริงที่ธงขึ้น" คอลัมน์ที่อ่าน: id, ข้อเสนอเพิ่ม, ข้อเสนอลบ, ผู้ตรวจ: อนุมัติ, ผู้ตรวจ: เพิ่ม, ผู้ตรวจ: ลบ, ผู้ตรวจ: ชื่อ
  อนุมัติ = "ใช่"  -> ใช้ข้อเสนอของผู้เขียนตามเดิม (approved=true)
  อนุมัติ = "แก้"  -> ใช้ค่าที่ผู้ตรวจกรอกในคอลัมน์ "ผู้ตรวจ: เพิ่ม/ลบ" แทน (approved=true)
  อนุมัติ = "ไม่ใช่" -> ไม่ใช้ (approved=false, rejected=true)
  ว่าง -> คงสถานะเดิม (รอตรวจ)
ชื่อเอนทิตีหลายชื่อคั่นด้วย ; หรือขึ้นบรรทัดใหม่ ชื่อต้องตรงกับ graphrag/entities.py ไม่งั้นไม่บันทึกและแจ้งข้อผิดพลาด"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from entities import ENTITIES
PATH = os.path.join(os.path.dirname(HERE), 'data', 'entity_overrides.json')
SHEET = 'ข้อเท็จจริงที่ธงขึ้น'

def split_names(v):
    return [x.strip() for x in re.split(r'[;\n]', str(v or '')) if x.strip()]

def load_rows(xlsx):
    import openpyxl
    ws = openpyxl.load_workbook(xlsx, data_only=True)[SHEET]
    rows = list(ws.iter_rows(values_only=True)); head = [str(h or '').strip() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:] if r and r[0]]

def merge(rows, data):
    byfact = {o['fact']: o for o in data['overrides']}; errs = []; changed = []
    for r in rows:
        fid = str(r.get('id') or '').strip(); dec = str(r.get('ผู้ตรวจ: อนุมัติ') or '').strip()
        if not fid or not dec: continue
        if dec not in ('ใช่', 'แก้', 'ไม่ใช่'): errs.append(f'{fid}: ช่องอนุมัติต้องเป็น ใช่/แก้/ไม่ใช่ (ได้ "{dec}")'); continue
        o = byfact.get(fid)
        if o is None:
            o = {'fact': fid, 'add': split_names(r.get('ข้อเสนอเพิ่ม')), 'remove': split_names(r.get('ข้อเสนอลบ')), 'reason': '', 'flag': '', 'proposed_by': 'ผู้ตรวจ', 'reviewer': '', 'approved': False}
            data['overrides'].append(o); byfact[fid] = o
        if dec == 'แก้': o['add'] = split_names(r.get('ผู้ตรวจ: เพิ่ม')); o['remove'] = split_names(r.get('ผู้ตรวจ: ลบ'))
        for e in o['add'] + o['remove']:
            if e not in ENTITIES: errs.append(f'{fid}: ไม่มีเอนทิตีชื่อ "{e}"')
        o['approved'] = dec in ('ใช่', 'แก้'); o['rejected'] = dec == 'ไม่ใช่'
        o['reviewer'] = str(r.get('ผู้ตรวจ: ชื่อ') or '').strip()
        if dec == 'ใช่' and not (o['add'] or o['remove']): errs.append(f'{fid}: อนุมัติ "ใช่" แต่ไม่มีข้อเสนอเพิ่ม/ลบ (ใช้ "แก้" แล้วกรอกเอง)')
        changed.append((fid, dec))
    return errs, changed

if __name__ == '__main__':
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    data = json.load(open(PATH, encoding='utf-8'))
    errs, changed = merge(load_rows(sys.argv[1]), data)
    if errs: raise SystemExit('ไม่บันทึก เพราะพบข้อผิดพลาด:\n' + '\n'.join(errs))
    for fid, dec in changed: print(fid, dec)
    if '--dry-run' in sys.argv: print('dry-run: ไม่บันทึก'); sys.exit(0)
    json.dump(data, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'บันทึก {len(changed)} รายการลง {PATH} — รัน build_graph.py และ build_standalone.py ต่อ')
