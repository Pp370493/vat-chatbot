import sys, json, random, collections
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import verify_facts as V
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
d = json.load(open('audit_out.json', encoding='utf-8')); fl = d['flags']
g = json.load(open('/home/user/vat-chatbot/graphrag/graph.json', encoding='utf-8')); F = g['facts']; B = {f['id']: f for f in F}
allu = {u['id']: u for u in V.iter_unit_records() if u['level'] == 'L1'}
def fam(f):
    u = f['unit_id']
    return 'ประกาศ 57' if u.startswith('VAT57') else 'ประกาศ 159' if u.startswith('VAT159') else 'ประกาศ 234' if u.startswith('VAT234') else 'ประมวล' if u.startswith('RC') else 'ประกาศอื่น'
rnd = random.Random(20261207)
strata = collections.defaultdict(list)
for f in F: strata[(fam(f), f.get('group') or 'answer')].append(f['id'])
sample = []
for k, ids in sorted(strata.items()):
    n = max(1, round(60 * len(ids) / len(F))); rnd.shuffle(ids); sample += ids[:n]
sample = sample[:70]
sev = lambda fid: max([s for s, _, _ in fl.get(fid, [])] or [0])
HF = PatternFill('solid', fgColor='305496'); Y = PatternFill('solid', fgColor='FFF2CC'); R = PatternFill('solid', fgColor='F8CBAD')
wb = Workbook()
def sheet(title, header, rows, widths, verdict_cols=(), dd=None, y_from=None):
    ws = wb.create_sheet(title); ws.append(header)
    for c in ws[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = HF; c.alignment = Alignment(wrap_text=True, vertical='top')
    for r in rows: ws.append(r)
    for i, w in enumerate(widths): ws.column_dimensions[chr(65 + i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
        if y_from is not None:
            for c in row[y_from:]: c.fill = Y
    ws.freeze_panes = 'B2'
    if dd:
        for col, opts in dd:
            v = DataValidation(type='list', formula1='"' + ','.join(opts) + '"', allow_blank=True); ws.add_data_validation(v); v.add(f'{col}2:{col}{len(rows) + 1}')
    return ws
def factrow(fid, why):
    f = B[fid]; u = allu.get(f['unit_id'], {}); txt = (u.get('raw') or u.get('text') or '')
    fs = '\n'.join(f"[{'★' * s if s else 'ข้อมูล'}] {t}: {det}" for s, t, det in sorted(fl.get(fid, []), key=lambda x: -x[0]))
    return [fid, f.get('group') or 'answer', f['source_label'], f['subject'], f['relation'], f['object'], f['quote'], txt[:2500], why, fs, '', '', '']
H = ['รหัส', 'กลุ่ม', 'แหล่ง', 'ประธาน', 'ความสัมพันธ์', 'กรรม', 'quote ที่อ้าง', 'ข้อความหน่วยตัวบท (ตัดที่ 2,500 ตัวอักษร)', 'เหตุที่อยู่ในแผ่นนี้', 'ธงที่ตรวจพบ (★ = ระดับความน่าสงสัย)', 'ผู้ตัดสิน', 'ข้อความที่ควรเป็น (ถ้าแก้)', 'หมายเหตุ']
W = [8, 10, 22, 34, 28, 40, 50, 70, 20, 60, 14, 40, 26]; DD = [('K', ['ถูกต้อง', 'ต้องแก้', 'ควรตัดทิ้ง', 'ไม่แน่ใจ'])]
important = [fid for fid in fl if sev(fid) >= 2]; important.sort(key=lambda x: (-sev(x), x))
sheet('1 ธงสำคัญ', H, [factrow(x, 'ธงระดับ ' + '★' * sev(x)) for x in important], W, dd=DD, y_from=10)
sheet('2 ชุดสุ่มอ่านเต็ม', H, [factrow(x, 'สุ่มแบ่งชั้น') for x in sample], W, dd=DD, y_from=10)
minor = [fid for fid in fl if sev(fid) == 1 and fid not in important and fid not in sample]
sheet('3 ธงรอง', H, [factrow(x, 'ธงระดับ ★') for x in sorted(minor)], W, dd=DD, y_from=10)
# หน่วย
rows = []
for r in sorted(d['cov_rows'], key=lambda r: (r['cur'] != 'True', r['nf'], r['id'])):
    note = 'ไม่ใช่ฉบับปัจจุบัน (ฉบับแก้ไข/ถูกแทน) ไม่ต้องมีข้อเท็จจริงของตัวเอง' if r['cur'] != 'True' else ('มีข้อเท็จจริงทุกข้อ' if r['nf'] else 'ไม่มีข้อเท็จจริงเลย')
    rows.append([r['id'], r['label'], r['cur'], r['nf'], r['nfa'], r['n'], r['cov'], r['nruns'], note, '', ''])
sheet('4 ความครอบคลุมหน่วย', ['รหัสหน่วย', 'ชื่อ', 'ฉบับปัจจุบัน', 'ข้อเท็จจริงทั้งหมด', 'ข้อเท็จจริงกลุ่มตอบ', 'ความยาวตัวบท (ตัวอักษร)', 'สัดส่วนที่ quote ครอบ', 'ท่อนที่ยังไม่ครอบ', 'ข้อสังเกต', 'ผู้ตัดสิน', 'หมายเหตุ'], rows, [24, 36, 12, 12, 12, 14, 12, 12, 40, 14, 30], dd=[('J', ['ครบแล้ว', 'ขาดจริง', 'จงใจละ (นอกสโคป)', 'ไม่แน่ใจ'])], y_from=9)
BOIL = ['ประกาศ ณ วันที่', 'ให้ไว้ ณ วันที่', 'ใช้บังคับตั้งแต่', 'อธิบดีกรมสรรพากร\n', 'ให้ยกเลิกความ', 'ให้ใช้ความต่อไปนี้แทน', '【']
ur = [r for r in d['unc_rows'] if r['cur'] == 'True']; rows = []
for r in ur:
    b = any(x in r['text'][:120] for x in BOIL) or r['text'].strip().startswith('ข้อ ') and len(r['text']) < 60
    rows.append([r['id'], r['label'], r['ln'], r['text'][:1800], 'อาจเป็นหัวเรื่อง/ท้ายประกาศ' if b else 'เนื้อหา', '', ''])
rows.sort(key=lambda x: (x[4] != 'เนื้อหา', -x[2]))
sheet('5 ท่อนที่ยังไม่สกัด', ['รหัสหน่วย', 'ชื่อ', 'ความยาว (ตัวอักษร)', 'ข้อความที่ quote ใดไม่ครอบ', 'ประเภท (เดาจากรูปแบบ)', 'ผู้ตัดสิน', 'หมายเหตุ'], rows, [24, 30, 12, 100, 22, 16, 30], dd=[('F', ['ขาดจริง (ควรเพิ่มข้อเท็จจริง)', 'จงใจละ (นอกสโคป/ไม่จำเป็น)', 'หัวเรื่อง/ท้ายประกาศ', 'ไม่แน่ใจ'])], y_from=5)
sheet('6 เอนทิตี กราฟ กลุ่ม', ['ชนิด', 'วัตถุที่ตรวจ', 'ระดับ', 'รายละเอียด', 'ข้อมูลประกอบ', 'ผู้ตัดสิน', 'หมายเหตุ'], [[r['kind'], r['obj'], r['sev'], r['detail'], r['extra'], '', ''] for r in sorted(d['ent_rows'], key=lambda r: -r['sev'])], [30, 50, 8, 70, 28, 16, 30], dd=[('F', ['ต้องแก้', 'ยอมรับตามเดิม', 'ไม่แน่ใจ'])], y_from=5)
ov = [[o['fact'], ', '.join(o.get('add', [])), ', '.join(o.get('remove', [])), o.get('reason', ''), o.get('flag', ''), str(o.get('approved')), '', ''] for o in d['ovr']]
sheet('7 ข้อเสนอเอนทิตีรออนุมัติ', ['ข้อเท็จจริง', 'เพิ่มเอนทิตี', 'ลบเอนทิตี', 'เหตุผล', 'ธง', 'approved ตอนนี้', 'ผู้ตัดสิน', 'หมายเหตุ'], ov, [10, 30, 30, 70, 28, 12, 16, 30], dd=[('G', ['อนุมัติ', 'ไม่อนุมัติ', 'ไม่แน่ใจ'])], y_from=6)
cnt = collections.Counter((s, t) for v in fl.values() for s, t, _ in v)
S = wb['Sheet']; wb.remove(S); ws = wb.create_sheet('0 สรุป', 0)
lines = ['ตรวจฐานข้อมูลใหม่ (รอบตั้งต้นใหม่) — ตัวคัดกรองอัตโนมัติ + ให้ผู้ใช้ตัดสินสุดท้าย (ไม่แก้ฐานเอง)',
 f'ข้อเท็จจริง {len(F)} ข้อ (ตอบ {sum(1 for f in F if not f.get("group"))} / อ้างอิง {sum(1 for f in F if f.get("group") == "reference")}) · หน่วยตัวบท L1 {len(allu)} หน่วย (ฉบับปัจจุบัน {sum(1 for r in d["cov_rows"] if r["cur"] == "True")})',
 'ข้อจำกัดสำคัญ: ธงทั้งหมดมาจากกฎอัตโนมัติ (เทียบตัวเลข/คำปฏิเสธ/ความคล้าย/การครอบคลุมข้อความ) ไม่ได้ตัดสินความหมายทางกฎหมาย ธงอาจเกินจริงหรือพลาดได้ ข้อที่ไม่ถูกธงจึงไม่ได้แปลว่าถูกต้อง จึงมีแผ่นชุดสุ่มอ่านเต็ม',
 '', 'แผ่น 1 ธงสำคัญ: ' + str(len(important)) + ' ข้อ (ระดับ ★★ ขึ้นไป)', 'แผ่น 2 ชุดสุ่มอ่านเต็ม: ' + str(len(sample)) + ' ข้อ (สุ่มแบ่งชั้นตามฉบับ×กลุ่ม ไม่ซ้ำแผ่น 1 ก็ได้ — ซ้ำได้)', 'แผ่น 3 ธงรอง: ' + str(len(minor)) + ' ข้อ (★ ระดับเบา)', 'แผ่น 4 ความครอบคลุมหน่วย · แผ่น 5 ท่อนที่ยังไม่สกัด · แผ่น 6 เอนทิตี/กราฟ/กลุ่ม · แผ่น 7 ข้อเสนอเอนทิตีรออนุมัติ', '', 'จำนวนธงต่อชนิด (ระดับ ★ = ความน่าสงสัย 0 ข้อมูล / 1 เบา / 2 ปานกลาง / 3 สูง):']
for (s, t), n in sorted(cnt.items(), key=lambda x: (-x[0][0], -x[1])): lines.append(f'  ระดับ {s} · {t}: {n}')
lines += ['', 'วิธีใช้: กรอกช่องสีเหลืองเท่านั้น หลังได้ผลตัดสินแล้ว ผมจะนำเข้าการแก้ไว้ใน data/supplement/ (ไม่ทับชุดเดิม) แล้วสร้างกราฟใหม่และรันทดสอบซ้ำ']
for l in lines: ws.append([l])
ws.column_dimensions['A'].width = 150; ws['A1'].font = Font(bold=True, size=13)
for row in ws.iter_rows():
    for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
wb.save('/home/user/ตรวจฐานข้อมูลใหม่_รายข้อ.xlsx')
print(len(important), len(sample), len(minor)); print('\n'.join(lines[9:]))
