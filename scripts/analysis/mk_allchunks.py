import sys, json, re, collections
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import verify_facts as V
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
recs = list(V.iter_unit_records())
sup = {json.loads(l)['id'] for l in open('/home/user/vat-chatbot/data/supplement/units_supplement.jsonl', encoding='utf-8') if l.strip()}
g = json.load(open('/home/user/vat-chatbot/graphrag/graph.json', encoding='utf-8'))
nfact = collections.Counter(f['unit_id'] for f in g['facts'])
by = collections.defaultdict(list)
for u in recs: by[u['level']].append(u)
print({k: len(v) for k, v in by.items()}, collections.Counter(u['kind'] for u in recs))
print({k: str(v)[:50] for k, v in by['L0'][0].items()}); print({k: str(v)[:50] for k, v in by['L2'][0].items()}); print({k: str(v)[:50] for k, v in by['L3'][0].items()})
ca = {r['id']: r for r in json.load(open('chunk_audit.json', encoding='utf-8'))['rows']}
L0p = collections.defaultdict(list)
for u in by['L0']: L0p[u['parent']].append(u)
def start_type(raw):
    r = raw.lstrip()
    if re.match(r'^(ข้อ|มาตรา)\s*\d', r): return 'ข้อ/มาตรา'
    if re.match(r'^[\(（]\s*[\dก-ฮ]', r): return 'อนุข้อ/รายการ ( )'
    return 'กลางข้อ'
HF = PatternFill('solid', fgColor='305496'); Y = PatternFill('solid', fgColor='FFF2CC')
wb = Workbook(); wb.remove(wb.active)
def sheet(t, h, rs, w, dd=None, yf=None):
    ws = wb.create_sheet(t); ws.append(h)
    for c in ws[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = HF; c.alignment = Alignment(wrap_text=True, vertical='top')
    for r in rs: ws.append(r)
    for i, x in enumerate(w): ws.column_dimensions[chr(65 + i)].width = x
    for row in ws.iter_rows(min_row=2):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
        if yf is not None:
            for c in row[yf:]: c.fill = Y
    ws.freeze_panes = 'C2'; ws.auto_filter.ref = ws.dimensions
    if dd:
        v = DataValidation(type='list', formula1='"' + ','.join(dd[1]) + '"', allow_blank=True); ws.add_data_validation(v); v.add(f'{dd[0]}2:{dd[0]}{len(rs) + 1}')
rs = []
for u in sorted(by['L1'], key=lambda u: (u['doc'], u['id'])):
    raw = u['raw']; nr = V.norm(raw); kids = L0p.get(u['id'], [])
    cov = sum(len(V.norm(k['raw'])) for k in kids if V.norm(k['raw']) in nr) / len(nr) if nr else 0
    cur = str(u['is_current']) == 'True'; c = ca.get(u['id'])
    flags = []
    if c:
        if c['cont']: flags.append('ท่อนต่อ')
        if c['long']: flags.append('ยาว > 1,500')
        if c['start'] != 'เริ่มที่ข้อ/มาตรา': flags.append('เริ่มที่ ' + c['start'])
    elif start_type(raw) != 'ข้อ/มาตรา': flags.append('เริ่มที่ ' + start_type(raw))
    rs.append([u['id'], u['label'], u['doc'], 'ฉบับปัจจุบัน' if cur else 'ฉบับแก้ไข/ถูกแทน', 'ผู้ใช้เพิ่ม (supplement)' if u['id'] in sup else 'ชุดเดิม', len(raw), len(kids), f'{cov:.0%}' if kids else '-', nfact.get(u['id'], 0), start_type(raw), c['part'] if c else '', '; '.join(flags), raw, u['text'], '', ''])
sheet('1 chunk หลัก (L1) 138', ['รหัส', 'ชื่อ', 'เอกสาร', 'สถานะ', 'ที่มา', 'ความยาว raw (ตัวอักษร)', 'จำนวนหน่วยย่อย L0', 'L0 ครอบ raw (%)', 'ข้อเท็จจริงที่อ้างหน่วยนี้', 'เริ่มที่', 'ท่อนที่ (ถ้าถูกตัด)', 'ธงอัตโนมัติ', 'ข้อความเต็ม (raw) ที่เป็นตัวบทจริง', 'ข้อความที่ฝังหัวเรื่องกำกับ (text)', 'ผู้ตัดสินการแบ่ง', 'ข้อความ/ขอบเขตที่ควรเป็น'], rs, [22, 28, 10, 16, 18, 10, 9, 9, 10, 18, 9, 28, 100, 80, 24, 36], dd=('O', ['การแบ่งถูกต้อง', 'ตัดกลางข้อ/มาตรา', 'ยาวเกินไป ควรแบ่ง', 'รวมหลายประเด็น', 'สั้นเกินไป ควรรวม', 'ไม่แน่ใจ']), yf=14)
rs = [[u['id'], u['parent'], u['kind'], u['label'], 'ฉบับปัจจุบัน' if str(u['is_current']) == 'True' else 'ฉบับแก้ไข/ถูกแทน', len(u['raw']), u['raw'], '', ''] for u in sorted(by['L0'], key=lambda u: (u['doc'], u['parent'], u['id']))]
sheet('2 หน่วยย่อย (L0) 639', ['รหัส', 'อยู่ใน chunk หลัก', 'ชนิด (วรรค/ข้อย่อย/อนุข้อ)', 'ชื่อ', 'สถานะ', 'ความยาว', 'ข้อความเต็ม', 'ผู้ตัดสินการแบ่ง', 'หมายเหตุ'], rs, [26, 22, 14, 34, 16, 8, 110, 24, 28], dd=('H', ['การแบ่งถูกต้อง', 'ตัดผิดที่', 'ควรรวมกับหน่วยอื่น', 'ไม่แน่ใจ']), yf=7)
rs = [[u['id'], u['kind'], u['label'], len(json.loads(str(u['children']).replace("'", '"'))) if u.get('children') else 0, u['title'], str(u.get('children', ''))[:400]] for u in sorted(by['L2'], key=lambda u: u['id'])]
sheet('3 ระดับฉบับ-มาตรา (L2) 66', ['รหัส', 'ชนิด', 'ชื่อ', 'จำนวน chunk ลูก', 'ชื่อเต็ม', 'chunk ลูก'], rs, [16, 14, 30, 10, 80, 80])
rs = [[u['id'], u['label'], u.get('summary', ''), ', '.join(u['keywords'] if isinstance(u.get('keywords'), list) else []), len(u.get('children', [])), ', '.join(u.get('children', []))] for u in sorted(by['L3'], key=lambda u: u['id'])]
sheet('4 กลุ่มหัวข้อ (L3) 19', ['รหัส', 'ชื่อกลุ่ม', 'สรุป', 'keyword ของกลุ่ม', 'จำนวน chunk', 'chunk ในกลุ่ม'], rs, [8, 40, 80, 60, 10, 80])
ws = wb.create_sheet('0 อ่านก่อน', 0)
ln = ['ข้อมูลการแบ่งหน่วยตัวบท (chunking) ทั้งหมดของฐานข้อมูลปัจจุบัน — อ่านอย่างเดียว ไม่ได้แก้ฐาน',
 f'L1 chunk หลัก {len(by["L1"])} หน่วย (ฉบับปัจจุบัน {sum(1 for u in by["L1"] if str(u["is_current"]) == "True")}, ฉบับแก้ไข/ถูกแทน {sum(1 for u in by["L1"] if str(u["is_current"]) != "True")}; มาจากชุดเดิม {sum(1 for u in by["L1"] if u["id"] not in sup)} / ผู้ใช้ส่งเพิ่ม {sum(1 for u in by["L1"] if u["id"] in sup)})',
 f'L0 หน่วยย่อย {len(by["L0"])} หน่วย (วรรค/ข้อย่อย/อนุข้อ) · L2 ระดับฉบับ/มาตรา {len(by["L2"])} · L3 กลุ่มหัวข้อ {len(by["L3"])}',
 'โครงสร้าง: L0 (ย่อยสุด) → L1 chunk หลัก (หน่วยที่ข้อเท็จจริงอ้างและใช้ตอบ) → L2 (ฉบับ/มาตรา) → L3 (กลุ่มหัวข้อ)',
 'raw = ข้อความตัวบทจริงของ chunk; text = raw ที่ฝังหัวเรื่องกำกับ (ใช้เป็นข้อความตั้งต้นของการค้น/สกัด)',
 '"L0 ครอบ raw (%)" = สัดส่วนข้อความของ chunk ที่มีหน่วยย่อย L0 บรรจุอยู่ ที่ผมสุ่มดู (RC_S79_5, VAT165_ART_01) ส่วนที่ขาดคือประโยคนำของมาตรา/ข้อ (เช่น "มาตรา 79/5 ฐานภาษี… ให้เป็นไปตามหลักเกณฑ์ดังต่อไปนี้") ที่ไม่ได้เป็น L0 ของตัวเอง หรือข้อความนำของฉบับแก้ไข — ตรงกับที่ชั้นล่างทำให้บริบทของหัวข้อหาย ควรตัดสินในคอลัมน์ผู้ตัดสิน',
 'ธงอัตโนมัติเป็นกฎของผู้ช่วย (ท่อนต่อ / ยาว > 1,500 / ไม่ขึ้นต้นข้อหรือมาตรา) เป็นตัวคัดกรองเท่านั้น',
 'ช่องสีเหลืองให้คุณตัดสินการแบ่งในแต่ละ chunk (dropdown) ข้อความต้องไม่ถูกตัดกลางความหมาย; ยังไม่แก้ฐาน รอผลตัดสินก่อน', 'ผู้ช่วยไม่ได้เป็นผู้ออกแบบการแบ่งเดิมในรอบนี้ ข้อมูลมาจากชุดเดิมและข้อความที่คุณส่งเพิ่ม']
for l in ln: ws.append([l])
ws.column_dimensions['A'].width = 150; ws['A1'].font = Font(bold=True, size=13)
wb.save('/home/user/ข้อมูล_chunking_ทั้งหมด.xlsx'); print('\n'.join(ln[1:3]))
low = [r for r in wb['1 chunk หลัก (L1) 138'].iter_rows(min_row=2, values_only=True) if r[7] not in ('-',) and int(r[7].rstrip('%')) < 95]
print('L1 ที่ L0 ครอบ <95%:', len(low), [(r[0], r[7]) for r in low][:10])
