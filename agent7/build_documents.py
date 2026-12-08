# -*- coding: utf-8 -*-
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import documents_spec as D
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
req = json.load(open(os.path.join(ROOT, 'data/ตัวชี้และตาราง/doc_requirements.json'), encoding='utf-8'))
AK = req['applicant_keys']; rows = {str(r['id']): r for r in req['rows']}
ANN = {'57': 'ประกาศฯ ฉบับที่ 57', '159': 'ประกาศฯ ฉบับที่ 159', '234': 'ประกาศฯ ฉบับที่ 234'}
def pdf_applies(d):
    return [k for k, v in rows[d['pdf_row']]['applies'].items() if v] if d['pdf_row'] else []
def statute_applies(d, ann):
    out = []
    for s in d['statute']:
        if s['announcement'] == ann: out += [a for a in s['applies'] if a not in out]
    return out
docs = []
for d in D.DOCS:
    docs.append(dict(id=d['id'], name=d['name'], comparison=d['comparison'], difference_note=d['note'],
        pdf_table=dict(row=d['pdf_row'], applies=pdf_applies(d), status_in_table=(rows[d['pdf_row']]['status'] if d['pdf_row'] else None)),
        statute=[dict(announcement=s['announcement'], cite=s['cite'], unit_id=s['unit_id'], applies=s['applies'], condition=s['condition'], quote=s['quote'], source=s.get('source', 'ตัวบท')) for s in d['statute']],
        reviewed=False, reviewer_removed_applicants=[k for i, k in D.REVIEWER_REMOVE if i == d['id']]))
actions = [dict(id=a['id'], name=a['name'], condition=a['condition'], statute=[dict(announcement=s['announcement'], cite=s['cite'], unit_id=s['unit_id'], applies=s['applies'], condition=s['condition'], quote=s['quote']) for s in a['statute']], reviewed=False) for a in D.ACTIONS]
out = dict(
    purpose='ข้อมูลเอกสารที่ผู้ประกอบการต้องแนบตอนยื่นคำขอจดทะเบียนภาษีมูลค่าเพิ่ม สำหรับ agent 7 แสดงทั้งตารางเอกสารแนบของกรมสรรพากร (VAT05_021068.pdf) และตัวบทในประกาศ 57/159/234 พร้อมความต่าง',
    applicant_types=[dict(key=k, name=v) for k, v in AK.items()],
    comparison_values=['ตรงกัน', 'ต่างกัน', 'มีเฉพาะในตัวบท'],
    documents=docs, actions=actions,
    global_notes=[
      'ผู้ใช้ยืนยันเมื่อ 20 พ.ย. 2569 ให้ใช้ตารางเอกสารแนบของกรมสรรพากรเป็นข้อมูลชั่วคราว: ' + str(req.get('decision', '')),
      'ประกาศ 159 ใช้ได้เฉพาะการยื่นผ่านอินเทอร์เน็ต ส่วนประกาศ 57 เป็นการยื่นทั่วไป (ผู้ใช้ระบุว่าประกาศทั้งสามเป็นฉบับรวมล่าสุด)',
      'ตารางแนบมีหมายเหตุให้นำเอกสารตัวจริงไปแสดงด้วย: ' + str(req.get('footnote', '')),
      'ตารางแนบไม่ครอบคลุม: ' + '; '.join(map(str, req.get('not_covered_by_pdf', []))),
      'agent ต้องแสดงทั้งตารางแนบและตัวบท เมื่อต่างกันให้บอกความต่าง ไม่ตัดสินแทนผู้ใช้'],
    reviewer_edits=dict(source='ไฟล์ที่ผู้ตรวจแก้ (ชีตตามประเภทผู้ยื่น)', added=[dict(doc=i, announcement=a, applicant=k) for i, a, k in D.REVIEWER_ADD], removed=[dict(doc=i, applicant=k) for i, k in D.REVIEWER_REMOVE], rejected_by_user=[dict(doc=i, announcement=a, applicant=k, reason='ผู้ใช้สั่งไม่รับ') for i, a, k in D.REVIEWER_REJECTED], note='รายการที่ผู้ตรวจเพิ่มมี source=ผู้ตรวจ ยังไม่มีข้อความอ้างตัวบท'),
    limitations=['การจัดรายการเอกสารและประเภทผู้ยื่นฝั่งตัวบทเป็นการตีความของผู้จัดทำจากข้อความที่ตรวจตรงตัวบทแล้ว ยังไม่ผ่านผู้เชี่ยวชาญ', 'ข้อความอ้างทุกรายการตรวจอัตโนมัติว่าปรากฏในหน่วยตัวบทต้นทาง'])
json.dump(out, open(os.path.join(HERE, 'required_documents.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---- Excel
wb = Workbook(); H = Font(bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F4E78')
YES = PatternFill('solid', fgColor='C6EFCE'); DIF = PatternFill('solid', fgColor='FFC7CE')
def sheet(ws, header, data, widths):
    ws.append(header)
    for c in ws[1]: c.font = H; c.fill = HF; c.alignment = Alignment(wrap_text=True, vertical='center')
    for r in data: ws.append(r)
    for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
    ws.freeze_panes = 'C2'
ws = wb.active; ws.title = 'เมทริกซ์'
keys = list(AK)
hdr = ['รหัส', 'เอกสาร', 'เทียบ'] + [f'ตารางแนบ: {AK[k]}' for k in keys] + [f'ตัวบท 159/57/234: {AK[k]}' for k in keys]
data = []
for d in D.DOCS:
    pa = pdf_applies(d); sa = set(a for s in d['statute'] for a in s['applies'])
    data.append([d['id'], d['name'], d['comparison']] + [('✓' if k in pa else ('-' if d['pdf_row'] else 'ไม่มีในตาราง')) for k in keys] + [('✓' if k in sa else '-') for k in keys])
sheet(ws, hdr, data, [7, 50, 14] + [14] * 10)
for row in ws.iter_rows(min_row=2):
    row[2].fill = DIF if row[2].value == 'ต่างกัน' else (YES if row[2].value == 'ตรงกัน' else PatternFill('solid', fgColor='FFEB9C'))
ws2 = wb.create_sheet('ความต่าง')
sheet(ws2, ['รหัส', 'เอกสาร', 'เทียบ', 'ตามตารางแนบ (ประเภทผู้ยื่น)', 'ตามตัวบท (ประเภทผู้ยื่น แยกประกาศ)', 'คำอธิบายความต่าง'],
      [[d['id'], d['name'], d['comparison'], ', '.join(AK[k] for k in pdf_applies(d)) or 'ไม่มีในตาราง',
        '\n'.join(f"{ANN[a]}: " + (', '.join(AK[k] for k in statute_applies(d, a))) for a in ('57', '159', '234') if statute_applies(d, a)), d['note']]
       for d in D.DOCS if d['comparison'] != 'ตรงกัน'], [7, 45, 14, 40, 55, 70])
ws3 = wb.create_sheet('เงื่อนไข')
sheet(ws3, ['รหัส', 'รายการ', 'ประกาศ', 'ข้อ', 'ประเภทผู้ยื่น', 'เงื่อนไข'],
      [[x['id'], x['name'], ANN[s['announcement']], s['cite'], ', '.join(AK[k] for k in s['applies']), s['condition'] or ''] for x in D.DOCS + D.ACTIONS for s in x['statute']], [7, 45, 20, 22, 40, 60])
ws4 = wb.create_sheet('ที่มา')
sheet(ws4, ['รหัส', 'รายการ', 'ประกาศ', 'ข้อ', 'หน่วยตัวบท', 'ข้อความอ้าง (ตรวจตรงตัวบทแล้ว)', 'ตรวจโดยผู้เชี่ยวชาญ'],
      [[x['id'], x['name'], ANN[s['announcement']], s['cite'], s['unit_id'] or '—', s['quote'] or '(ผู้ตรวจเพิ่ม ไม่มีข้อความอ้าง)', 'ยัง'] for x in D.DOCS + D.ACTIONS for s in x['statute']], [7, 40, 20, 22, 22, 80, 14])
wb.save(os.path.join(HERE, 'required_documents.xlsx'))
print('สร้างแล้ว: เอกสาร', len(docs), 'การดำเนินการ', len(actions))
