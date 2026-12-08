# -*- coding: utf-8 -*-
"""ตารางเปรียบเทียบ ตารางแนบ (PDF) vs ตัวบท 57/159/234 สำหรับผู้ตรวจ (Excel ไฮไลต์ความต่าง)"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import documents_spec as D
from verify_documents import verify
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
errs, _ = verify()
if errs: sys.exit('verify ไม่ผ่าน:\n' + '\n'.join(errs))
req = json.load(open(os.path.join(ROOT, 'data/ตัวชี้และตาราง/doc_requirements.json'), encoding='utf-8'))
AK = req['applicant_keys']; rows = {str(r['id']): r for r in req['rows']}
ANNS = ['57', '159', '234']
fill = lambda c: PatternFill('solid', fgColor=c)
GREEN, RED, YEL, ORG, PUR, HEAD, GREY = fill('C6EFCE'), fill('FFC7CE'), fill('FFEB9C'), fill('F8CBAD'), fill('D9C3F0'), fill('1F4E78'), fill('EDEDED')
thin = Side(style='thin', color='BBBBBB'); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
def pdf_set(d): return {k for k, v in rows[d['pdf_row']]['applies'].items() if v} if d['pdf_row'] else set()
def st_set(d, ann=None): return set(a for s in d['statute'] if ann in (None, s['announcement']) for a in s['applies'])
def st_set_v(d, ann): return set(a for s in d['statute'] if s['announcement'] == ann and s.get('source') != 'ผู้ตรวจ' for a in s['applies'])
def who(keys):
    keys = [k for k in D.ALL if k in keys]
    return 'ทุกประเภทผู้ยื่น' if len(keys) == 5 else ', '.join(AK[k] for k in keys)
def pdf_text(d):
    if not d['pdf_row']: return 'ไม่มีในตารางแนบ'
    return who(pdf_set(d)) + ' (แนบทุกกรณี ไม่ระบุเงื่อนไข)'
def st_text(d):
    out = []
    for ann in ANNS:
        ss = [s for s in d['statute'] if s['announcement'] == ann and s.get('source') != 'ผู้ตรวจ']
        rv = [s for s in d['statute'] if s['announcement'] == ann and s.get('source') == 'ผู้ตรวจ']
        if ss:
            s = ss[0]; t = f"ฉบับ {ann} {s['cite']}: {who(st_set_v(d, ann))}"
            if s['condition']: t += f" — เฉพาะเมื่อ {s['condition']}"
            out.append(t)
        if rv: out.append(f"ฉบับ {ann} (ผู้ตรวจเพิ่ม ไม่มีข้อความอ้าง): {who({a for s in rv for a in s['applies']})}")
    return '\n'.join(out)
def style(ws, widths, hdr_row=1):
    for c in ws[hdr_row]: c.font = Font(bold=True, color='FFFFFF'); c.fill = HEAD; c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center'); c.border = BOX
    for r in ws.iter_rows(min_row=hdr_row + 1):
        for c in r: c.alignment = Alignment(wrap_text=True, vertical='top'); c.border = BOX
    for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=hdr_row + 1, column=3); ws.auto_filter.ref = ws.dimensions
    ws.page_setup.orientation = 'landscape'; ws.page_setup.paperSize = 9; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True
wb = Workbook()
# 1 สรุป
ws = wb.active; ws.title = 'สรุป'
ws.append(['รหัส', 'เอกสาร', 'ตารางแนบ (VAT05) บอกว่า', 'ตัวบทประกาศบอกว่า', 'ผล', 'ความต่างโดยย่อ', 'ผู้ตรวจ', 'หมายเหตุผู้ตรวจ'])
for d in D.DOCS: ws.append([d['id'], d['name'], pdf_text(d), st_text(d), d['comparison'], d['note'] or '—', None, None])
style(ws, [7, 38, 32, 62, 13, 55, 14, 30])
for r in ws.iter_rows(min_row=2):
    r[4].fill = {'ตรงกัน': GREEN, 'ต่างกัน': RED}.get(r[4].value, YEL); r[4].font = Font(bold=True); r[4].alignment = Alignment(horizontal='center', vertical='top')
dv = DataValidation(type='list', formula1='"เห็นด้วย,ไม่เห็นด้วย,ต้องถามผู้เชี่ยวชาญ"', allow_blank=True); ws.add_data_validation(dv); dv.add(f'G2:G{ws.max_row}')
# 2 ตามประเภทผู้ยื่น
w2 = wb.create_sheet('ตามประเภทผู้ยื่น')
w2.append(['ประเภทผู้ยื่น', 'เอกสาร', 'ตารางแนบ', 'ฉบับ 57', 'ฉบับ 159', 'ฉบับ 234', 'ผลเทียบ', 'เงื่อนไขตามตัวบท'])
nflag = 0
for k in D.ALL:
    for d in D.DOCS:
        p = k in pdf_set(d); s = k in st_set(d)
        if not p and not s and not d['pdf_row']: continue
        if not p and not s: continue
        if (d['id'], k) in D.REVIEWER_REMOVE: continue
        cond = '; '.join(sorted({s2['condition'] for s2 in d['statute'] if k in s2['applies'] and s2['condition']})) or ''
        res = 'ตรงกัน' if p == s else ('ตารางมี ตัวบทไม่มี' if p else 'ตัวบทมี ตารางไม่มี')
        w2.append([AK[k], f"{d['id']} {d['name']}", '✓' if p else ('-' if d['pdf_row'] else 'ไม่มีในตาราง')] + [('✓' if k in st_set_v(d, a) else ('✓ (ผู้ตรวจ)' if k in st_set(d, a) else '-')) for a in ANNS] + [res, cond])
        if res != 'ตรงกัน': nflag += 1
style(w2, [26, 48, 13, 9, 9, 9, 20, 55])
for r in w2.iter_rows(min_row=2):
    r[6].fill = GREEN if r[6].value == 'ตรงกัน' else (ORG if r[6].value.startswith('ตารางมี') else PUR)
    for c in r[2:6]: c.alignment = Alignment(horizontal='center', vertical='top')
# 3 เงื่อนไข
w3 = wb.create_sheet('เงื่อนไข')
w3.append(['รหัส', 'รายการ', 'ตารางแนบ', 'ฉบับ', 'ข้อ', 'ประเภทผู้ยื่น', 'เงื่อนไขตามตัวบท'])
for x in D.DOCS + D.ACTIONS:
    for s in x['statute']:
        if s['condition']: w3.append([x['id'], x['name'], 'แนบทุกกรณี' if x.get('pdf_row') else ('ไม่มีในตาราง' if 'pdf_row' in x else 'ไม่ใช่เอกสาร'), s['announcement'], s['cite'], who(s['applies']), s['condition']])
style(w3, [7, 45, 16, 7, 24, 34, 70])
# 4 ที่มา
w4 = wb.create_sheet('ที่มา')
w4.append(['รหัส', 'รายการ', 'ฉบับ', 'ข้อ', 'หน่วยตัวบท', 'ข้อความอ้าง (ตรวจตรงตัวบทอัตโนมัติ)'])
for x in D.DOCS + D.ACTIONS:
    for s in x['statute']: w4.append([x['id'], x['name'], s['announcement'], s['cite'], s['unit_id'] or '—', s['quote'] or '(ผู้ตรวจเพิ่ม ยังไม่มีข้อความอ้างตัวบท)'])
style(w4, [7, 40, 7, 24, 22, 90])
# 5 คำอธิบายสี
w5 = wb.create_sheet('คำอธิบายสี')
for t, f in [('เขียว = ตารางแนบกับตัวบทตรงกัน', GREEN), ('แดง = ต่างกัน (ตารางแนบติ๊กไม่ตรงตัวบท หรือเงื่อนไขต่าง)', RED), ('เหลือง = มีเฉพาะในตัวบท ไม่มีในตารางแนบ', YEL), ('ส้ม = ตารางแนบให้แนบ แต่ตัวบทไม่ระบุสำหรับประเภทนี้', ORG), ('ม่วง = ตัวบทให้แนบ แต่ตารางแนบไม่ติ๊ก/ไม่มี', PUR)]:
    w5.append([t]); w5.cell(row=w5.max_row, column=1).fill = f
w5.append(['ช่องที่เขียนว่า "✓ (ผู้ตรวจ)" = พี่ผู้ตรวจเพิ่มเอง ยังไม่มีข้อความอ้างตัวบทรองรับ; แถว D07 ของบริษัทและผู้อยู่นอกราชอาณาจักร ผู้ตรวจตัดออก; ไม่รับ "มอบอำนาจ ฉบับ 159" ตามที่ผู้ใช้สั่ง'])
w5.append([]); w5.append(['ข้อควรระวัง: คอลัมน์ "ตัวบทบอกว่า" เป็นการสรุปของผู้จัดทำจากข้อความอ้างที่ตรวจตรงตัวบทแล้ว ยังไม่ผ่านผู้เชี่ยวชาญ ตรวจเทียบกับชีต "ที่มา"'])
w5.column_dimensions['A'].width = 100
out = os.path.join(HERE, 'ตารางเปรียบเทียบ_ตรวจง่าย.xlsx'); wb.save(out)
n_diff = sum(1 for d in D.DOCS if d['comparison'] == 'ต่างกัน')
assert wb['สรุป'].max_row - 1 == len(D.DOCS)
assert sum(1 for r in wb['สรุป'].iter_rows(min_row=2, values_only=True) if r[4] == 'ต่างกัน') == n_diff
print('สรุป', len(D.DOCS), 'แถว ต่างกัน', n_diff, '| รายประเภท', w2.max_row - 1, 'แถว ไม่ตรง', nflag, '| เงื่อนไข', w3.max_row - 1)
