# -*- coding: utf-8 -*-
"""ตัวขยายคำพ้องของคำถาม: แปลงภาษาพูด/ตัวสะกดผิด/รหัสแบบฟอร์ม ให้เป็นคำเรียกตามตัวบท แล้วต่อท้ายคำถามก่อนจับเอนทิตี/ค้น/ตัดสินสโคป
แหล่ง: ตารางคำพ้องของผู้ใช้ data/term_variants.json (80 concept, 170 คำสะกดผิด, ขั้นตอน normalize ข้อ 8–12) + คำเพิ่มของผู้เขียนใน synonyms_map.json (ยังไม่ผ่านผู้รู้)
ไม่ใช้ fuzzy match; ข้ามคำที่ตารางติดป้าย "กว้าง/กำกวม/ใกล้เคียง/ไม่ตรง"; compile เป็น synonyms_compiled.json ให้ JS ใช้ตรรกะเดียวกัน
รัน: python graphrag/synonyms.py  (สร้าง synonyms_compiled.json)"""
import os, re, json, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
AMBIG = ('กว้าง', 'กำกวม', 'ใกล้เคียง', 'ไม่เหมือน', 'ไม่ตรง', 'ไม่เท่ากัน', 'ไม่แนะนำ', 'พิมพ์ผิด', 'บางคนเรียก', 'ไม่ใช่')
TD = str.maketrans('๐๑๒๓๔๕๖๗๘๙', '0123456789')
def snorm(s):
    s = unicodedata.normalize('NFC', s).translate(TD).replace('ํา', 'ำ').lower()
    return re.sub(r'[\s​\xa0.\-_/,]+', '', s)
# รหัสแบบ ภ.พ.NN (ขั้นตอน normalize ข้อ 8 ของตาราง): ไทย / อังกฤษ pp / ออกเสียง พีพี
PP_RX = [r'ภ[\s\.,\-]*พ[\s\.,\-:/_]*0*(\d{1,2})(?!\d)', r'(?<![a-z])p[\s\.\-]*p[\s\.\-_:/]*0*(\d{1,2})(?!\d)', r'(?:พีพี|พี\.พี\.|พี พี)[\s\.\-:/]*0*(\d{1,2})(?!\d)']
def compile_rules():
    tv = json.load(open(os.path.join(ROOT, 'data', 'term_variants.json'), encoding='utf-8'))
    mp = json.load(open(os.path.join(HERE, 'synonyms_map.json'), encoding='utf-8'))
    block = {snorm(x) for x in mp['block']}
    by_c = {c['id']: c for c in tv['concepts']}
    vrows = {}
    for v in tv['variants']:
        if v.get('confidence') in ('สูง', 'กลาง') and v.get('type') in ('ภาษาพูด/สแลง', 'อังกฤษ/ตัวย่อ', 'คำพ้อง/ความหมายเดียวกัน', 'คำหลัก (ตามตัวบท)'): vrows.setdefault(v['concept'], []).append(v['variant'])
    def clean(cands):
        out = []
        for x in cands:
            if any(a in x for a in AMBIG): continue
            n = snorm(re.sub(r'\(.*?\)', '', x))
            if len(n) < 3 or n in block or n in out: continue
            out.append(n)
        return out
    rules = []
    for kind in ('append', 'out'):
        for cid, app in mp[kind].items():
            c = by_c.get(cid)
            if not c: continue
            var = clean(list(c.get('colloquial', [])) + list(c.get('synonyms', [])) + vrows.get(cid, []))
            var = [v for v in var if v not in {snorm(x) for x in mp.get('drop', {}).get(cid, [])}]    # คำที่ตัดออกเฉพาะกลุ่ม (เช่น 'ใบ vat' ผูกใบทะเบียนอย่างเดียว ไม่ผูกใบกำกับภาษี)
            canon = snorm(re.sub(r'\(.*?\)', '', c['canonical']))
            var = [v for v in var if v not in canon]    # คำเรียกตามตัวบท/ส่วนหนึ่งของคำตามตัวบทเอง ไม่ต้องขยาย (เช่น 'สรรพากร' ใน 'กรมสรรพากร')
            if kind == 'append': var = [v for v in var if v not in snorm(app)]    # คำที่เป็นส่วนของวลีที่จะต่อท้ายอยู่แล้ว (ผู้ถามใช้ศัพท์ตัวบทตรง ๆ) ไม่ต้องขยาย
            if var: rules.append({'id': cid, 'kind': kind, 'append': app, 'variants': sorted(var, key=lambda v: -len(v))})
    for i, e in enumerate(mp['extras']):
        rules.append({'id': 'EXTRA%d' % (i + 1), 'kind': e.get('kind', 'append'), 'append': e['append'], 'variants': sorted({snorm(v) for v in e['variants']}, key=lambda v: -len(v))})
    typos = sorted({(t['typo'], t['correct']) for t in tv['typos'] if t['typo'] != t['correct'] and len(snorm(t['typo'])) >= 5
                    and t['typo'] not in t['correct'] and t['correct'] not in t['typo']}, key=lambda p: -len(p[0]))   # ข้ามคู่ที่คำหนึ่งอยู่ในอีกคำ (เช่น เน็ต→อินเทอร์เน็ต จะซ้อนทับคำที่ถูกอยู่แล้ว)
    return {'rules': rules, 'typos': [list(p) for p in typos], 'pp': PP_RX}
def write():
    d = compile_rules(); json.dump(d, open(os.path.join(HERE, 'synonyms_compiled.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('กฎคำพ้อง', len(d['rules']), '· คำแปรผัน', sum(len(r['variants']) for r in d['rules']), '· คำสะกดผิด', len(d['typos'])); return d
LEAD = 'เแโใไ'
def has_word(sn, v):
    """พบคำแปรผัน v ใน sn โดยไม่เริ่มกลางคำ (ถ้าตัวอักษรก่อนหน้าเป็นสระหน้า เ แ โ ใ ไ แปลว่าเป็นกลางคำ เช่น 'ปิดร้าน' ใน 'เปิดร้าน')"""
    i = sn.find(v)
    while i != -1:
        if i == 0 or sn[i - 1] not in LEAD: return True
        i = sn.find(v, i + 1)
    return False
_C = None
def compiled():
    global _C
    if _C is None:
        p = os.path.join(HERE, 'synonyms_compiled.json')
        _C = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else write()
    return _C
def expand_query(q, trace=None, matched=None, base=None):
    """คืนคำถามที่ปรับแล้ว: แก้คำสะกดผิด -> รหัส ภ.พ.NN -> ต่อท้ายคำเรียกตามตัวบทของ concept ที่เจอ (ไม่ซ้ำ ไม่ต่อซ้ำเมื่อรันซ้ำ)"""
    C = compiled(); t = unicodedata.normalize('NFC', q)
    for typo, ok in C['typos']:
        if typo in t: t = t.replace(typo, ok); trace is not None and trace.append(f'แก้คำสะกดผิด {typo} → {ok}')
    def pp(m): return ' ภ.พ.%02d ' % int(m.group(1))
    for rx in C['pp']: t = re.sub(rx, pp, t, flags=re.I)
    base is not None and base.append(t)      # คำถามหลังแก้สะกด/รหัส ก่อนต่อท้ายคำพ้อง (ใช้แยกประเด็นย่อย)
    sn = snorm(t); add = []
    for r in C['rules']:
        hit = next((v for v in r['variants'] if has_word(sn, v)), None)
        if hit and snorm(r['append']) not in sn and r['append'] not in add:
            add.append(r['append']); matched is not None and matched.append(hit); trace is not None and trace.append(f"คำพ้อง {r['id']} ({hit}) → {r['append']}")
    return (t + ' ' + ' '.join(add)).strip() if add else t
if __name__ == '__main__': write()
