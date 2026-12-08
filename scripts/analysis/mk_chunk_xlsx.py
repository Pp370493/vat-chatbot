import sys, json, re, collections, statistics
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import verify_facts as V
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
d = json.load(open('chunk_audit.json', encoding='utf-8')); rows = d['rows']; wi = d['wi']; S = d['S']
U = {u['id']: u for u in V.iter_unit_records() if u['level'] == 'L1'}
kwl = lambda u: list(u['keywords'] if isinstance(u['keywords'], list) else json.loads(str(u['keywords']).replace("'", '"')))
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
    ws.freeze_panes = 'B2'
    if dd:
        v = DataValidation(type='list', formula1='"' + ','.join(dd[1]) + '"', allow_blank=True); ws.add_data_validation(v); v.add(f'{dd[0]}2:{dd[0]}{len(rs) + 1}')
# keyword นอกตัวบทต่อท่อน (ท่อนที่ถูกตัด)
grp = collections.defaultdict(list)
for r in rows: grp[re.sub(r'_[A-Z]$', '', r['id'])].append(r)
kwrows = []; dup_sections = []
for k, v in grp.items():
    if len(v) < 2: continue
    S_ = [set(kwl(U[r['id']])) for r in v]; inter = set.intersection(*S_); union = set.union(*S_); jac = len(inter) / len(union)
    dup_sections.append((k, len(v), jac))
    for r in v:
        ks = kwl(U[r['id']]); nraw = V.norm(U[r['id']]['raw']); out = [x for x in ks if V.norm(x) not in nraw]
        kwrows.append([r['id'], r['label'], r['cls'], len(ks), len(out), f'{len(out) / len(ks):.0%}' if ks else '', round(jac, 2), ', '.join(ks[:25]), ', '.join(out[:25]), '', ''])
sheet('3 keyword ข้ามท่อน', ['รหัสหน่วย', 'ชื่อ', 'ชนิดท่อน', 'keyword ทั้งหมด', 'ไม่อยู่ในข้อความของท่อนนี้', 'สัดส่วน', 'ความซ้ำของชุด keyword ระหว่างท่อนในข้อเดียวกัน (Jaccard)', 'keyword (25 คำแรก)', 'keyword ที่ไม่อยู่ในข้อความท่อนนี้', 'ผู้ตัดสิน', 'หมายเหตุ'], kwrows, [20, 26, 26, 10, 12, 8, 16, 60, 60, 16, 24], dd=('J', ['ผิดจริง (ควรแก้)', 'ยอมรับได้ (ใช้ร่วมทั้งมาตรา)', 'ไม่แน่ใจ']), yf=9)
rs = []
for r in sorted(rows, key=lambda r: (r['cls'] == 'ปกติ (ทั้งข้อ/มาตราเดียวจบ)', r['cls'], r['id'])):
    flags = []
    if r['cont']: flags.append('ท่อนต่อ ไม่ใช่ท่อนแรกของข้อ/มาตรา')
    if r['start'] != 'เริ่มที่ข้อ/มาตรา': flags.append(r['start'])
    if r['long']: flags.append('ยาวเกิน 1,500')
    rs.append([r['id'], r['label'], r['cls'], r['part'], r['ln'], r['subs'], r['start'], '; '.join(flags), r.get('kw', ''), r['lead'][:120]])
sheet('2 รายหน่วย', ['รหัสหน่วย', 'ชื่อ', 'ชนิด', 'ท่อนที่', 'ความยาว (ตัวอักษร)', 'จำนวนอนุข้อ ( )', 'หัวหน่วยเริ่มที่', 'ธง', 'จำนวน keyword', 'หัวข้อของข้อที่หน่วยนี้ขาด (บรรทัดแรกของท่อนแรก)'], rs, [20, 28, 28, 8, 12, 10, 34, 40, 10, 70])
ws2 = [[w['fid'], w['label'], w['subject'], ', '.join(w['now']), w['lead'][:100], ', '.join(w['add']), w['group'], '', ''] for w in wi if w['add']]
sheet('4 what-if เติมหัวข้อ', ['ข้อเท็จจริง', 'หน่วย', 'ประธานเดิม', 'เอนทิตีตอนนี้', 'หัวข้อที่เติม (จากท่อนแรกของข้อเดียวกัน)', 'เอนทิตีที่จะได้เพิ่ม', 'กลุ่ม', 'ผู้ตัดสิน', 'หมายเหตุ'], ws2, [8, 24, 36, 40, 50, 40, 10, 22, 24], dd=('H', ['ควรเพิ่ม (เป็นบริบทที่ถูก)', 'ไม่ควรเพิ่ม (กว้างเกินไป)', 'ไม่แน่ใจ']), yf=7)
N = len(wi); chg = sum(1 for w in wi if w['add'])
sheet('5 ข้อเสนอแบ่งใหม่', ['หัวข้อ', 'รายละเอียด'], [['หลักการ', 'แบ่งตามโครงสร้างตัวบท: ข้อ/มาตรา → วรรค → อนุมาตรา (ไม่ตัดกลางประโยค/รายการที่ต้องอ่านต่อเนื่อง)'], ['ใส่หัวข้อบริบท', 'ทุกท่อนต่อมีบรรทัดนำของข้อ/มาตรานั้น (เช่น "ข้อ 5 ให้ผู้ประกอบการยื่นคำขอ… ต้องมีหลักฐาน…") เป็นฟิลด์บริบท แยกจาก raw เพื่อไม่ทำให้ quote เพี้ยน'], ['keyword ระดับท่อน', 'keyword ของแต่ละท่อนต้องมาจากข้อความของท่อนนั้นเอง ส่วนคำที่ใช้ร่วมทั้งมาตราให้เก็บเป็น keyword ระดับมาตรา แยกชั้น'], ['เพดานขนาด', 'ท่อนที่ยาว > 1,500 ตัวอักษร หรือมีหลายประเด็น แบ่งตามอนุข้อ'], ['การนำไปใช้', 'ทำเป็นชุดใหม่ใน data/supplement/ ไม่ทับชุดเดิม แล้วสกัดเอนทิตี/keyword ใหม่เทียบกับของเดิม ให้ผู้ใช้ตัดสิน (ยังไม่ทำ รอคุณอนุมัติ)']], [22, 120])
ws = wb.create_sheet('1 สรุป', 0)
tot_f = sum(v['facts'] for v in S.values())
ln = ['ตรวจ chunk กับ keyword/named entity — รายงานก่อน ยังไม่แก้ (อ่านอย่างเดียว ฐานไม่เปลี่ยน)',
 'ตัวตรวจเป็นกฎอัตโนมัติ ตัวอย่างมีน้อย ผลเป็นตัวคัดกรอง ผู้ใช้เป็นผู้ตัดสินสุดท้าย', '',
 f'หน่วย L1 ฉบับปัจจุบัน {len(rows)} หน่วย แบ่งเป็น: ' + ' · '.join(f"{k} {v['units']}" for k, v in S.items()), '',
 'ข้อค้นพบ 1 — chunk ตัดกลางข้อ/มาตราจริง', f"  หน่วยที่เป็นท่อนต่อ (เริ่มกลางข้อ) {S['ท่อนต่อ (เริ่มกลางข้อ/มาตรา)']['units']} หน่วย (ข้อ 5 ของ 57/159, ม.39, ม.77/1, ม.81) หน่วยยาว > 1,500 ตัวอักษร {S['ท่อนยาว > 1,500 ตัวอักษร']['units']} หน่วย",
 '  ท่อนต่อไม่มีบรรทัดนำของข้อ/มาตรา (ใน text มีหัวเรื่องย่อของท่อนนั้นเท่านั้น)', '',
 'ข้อค้นพบ 2 — กระทบ keyword ชั้นหน่วยชัดที่สุด (ตรงกับที่คุณว่า)',
 '  ม.39, ม.77/1, ม.81: ทุกท่อนใช้ชุด keyword ชุดเดียวกันทั้งมาตรา (Jaccard = 1.0) ทั้งที่ข้อความแต่ละท่อนต่างกัน จึงมี keyword ที่ไม่อยู่ในข้อความของท่อนนั้น (ดูแผ่น 3 เช่น RC_S81_C ได้ "ปุ๋ย")',
 '  สัดส่วน keyword นอกข้อความหน่วยเฉลี่ย: ท่อนต่อ 72% เทียบหน่วยปกติ 61% (หน่วยปกติสูงอยู่แล้วเพราะ keyword รวมคำที่ผู้ใช้พิมพ์/คำพ้องซึ่งไม่อยู่ในตัวบทโดยเจตนา)',
 '  ข้อ 5 ของ 57/159 ไม่ซ้ำกัน (ชุด keyword ต่างกันต่อท่อน) จึงไม่ผิดแบบนี้',
 '  ฟิลด์ keywords ของหน่วยไม่ถูกใช้ในโค้ดตอบ (query.py/build_graph.py) กระทบเฉพาะตารางสกัด keyword/NER และการอ่านโดยคน', '',
 'ข้อค้นพบ 3 — เอนทิตีของข้อเท็จจริง (ที่ใช้ตอบจริง): กระทบน้อยกว่าที่คิด และเป็นแบบ "ขาด" มากกว่า "ผิด"',
 f"  ข้อเท็จจริงใน ท่อนต่อ {S['ท่อนต่อ (เริ่มกลางข้อ/มาตรา)']['facts']} ข้อ จากทั้งหมด {tot_f}: ไม่มีเอนทิตีฝั่งประธาน {S['ท่อนต่อ (เริ่มกลางข้อ/มาตรา)']['no_subj_ent']:.0%} (หน่วยปกติ {S['ปกติ (ทั้งข้อ/มาตราเดียวจบ)']['no_subj_ent']:.0%}) เอนทิตีเฉลี่ย {S['ท่อนต่อ (เริ่มกลางข้อ/มาตรา)']['avg_ent']:.2f} ข้อ (ปกติ {S['ปกติ (ทั้งข้อ/มาตราเดียวจบ)']['avg_ent']:.2f})",
 f'  what-if เติมหัวข้อของข้อเข้าประธาน: {chg}/{N} ข้อจะได้เอนทิตีเพิ่ม ส่วนใหญ่คือ "การจดทะเบียนภาษีมูลค่าเพิ่ม", "คำขอจดทะเบียน (ภ.พ.01)" — คือข้อเหล่านี้ยังไม่ถูกเชื่อมกับเรื่องคำขอ (ขาดเส้นเชื่อม) ไม่ใช่เอนทิตีผิด และเป็นผลของ what-if ต้องให้คุณตัดสินว่าบริบทที่เติมถูกต้อง (แผ่น 4)',
 f"  ข้อเสนอแก้เอนทิตี 18 ข้อเดิมไม่กระจุกในท่อนต่อ (หน่วยปกติ {S['ปกติ (ทั้งข้อ/มาตราเดียวจบ)']['ovr']:.1%}, ท่อนยาว {S['ท่อนยาว > 1,500 ตัวอักษร']['ovr']:.1%}, ท่อนต่อ {S['ท่อนต่อ (เริ่มกลางข้อ/มาตรา)']['ovr']:.1%}) → เอนทิตีผิดเท่าที่พบส่วนใหญ่มาจาก alias กำกวม (เช่น \"เว็บไซต์\") ไม่ใช่ chunk",
 f"  ชั้น atom แบ่งตามหน่วยย่อย (L0) ไม่ขึ้นกับ chunk L1 ตรง ๆ: atom {d['atoms']} อัน มี {d['role_added']} อัน ({d['role_added'] / d['atoms']:.0%}) ที่ node มาจากบทบาทของหน่วยแม่ ไม่ได้มาจากข้อความของ atom เอง", '',
 'สรุปตรง ๆ: "chunk ผิดทำให้เอนทิตีผิดหมด" ยังไม่จริงสำหรับเอนทิตีของข้อเท็จจริง (ผิดน้อย; ที่พบเป็นการขาดเส้นเชื่อมในท่อนต่อ 10 หน่วย 44 ข้อ) แต่จริงสำหรับ keyword ชั้นหน่วยของ ม.39/77/1/81 (ใช้ชุดเดียวกันทั้งมาตรา) และท่อนที่ถูกตัดกลางข้อ จึงสมควรแก้ chunk/keyword ชั้นหน่วยก่อนสกัดใหม่',
 'ข้อจำกัด: ตัวอย่างเล็ก (44 ข้อใน 10 หน่วย) กฎตรวจเป็นของผู้ช่วย ไม่ได้ผ่านผู้เชี่ยวชาญ; ผมยังไม่ได้ตรวจความถูกต้องของ keyword ในทุกหน่วยทีละคำ; ผลที่คุณเห็นว่า "ผิดหมด" อาจหมายถึงตัวอย่างอื่นที่ผมยังไม่เห็น ขอตัวอย่างเพิ่มได้', '',
 'แผ่น 2 รายหน่วย · 3 keyword ข้ามท่อน · 4 what-if เติมหัวข้อ (ให้ตัดสิน) · 5 ข้อเสนอแบ่งใหม่']
for l in ln: ws.append([l])
ws.column_dimensions['A'].width = 170; ws['A1'].font = Font(bold=True, size=13)
for row in ws.iter_rows():
    for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
wb.save('/home/user/ตรวจ_chunk_กับเอนทิตี.xlsx'); print('\n'.join(ln[8:19])); print(dup_sections)
