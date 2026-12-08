# -*- coding: utf-8 -*-
"""ประกอบคำตอบจาก answer_package (ผลของ GraphRAG.answer) — ไม่ใช้โมเดลภาษา
  compose_answer(pkg)        : แบบ ก ข้อความกระชับตามลำดับขั้น ใช้ถ้อยคำตามตัวบท + อ้างอิงครบ
  build_llm_messages(pkg)    : แบบ ข ข้อความสำหรับส่งให้โมเดลภาษาเขียนใหม่ (ใช้พรอมต์ answer_prompt.md)
  check_answer(text, pkg)    : ตรวจคำตอบที่โมเดลเขียน: อ้างเฉพาะกฎหมายที่อยู่ใน package และอ้างครบ"""
import os, re, json
HERE = os.path.dirname(os.path.abspath(__file__))
ANN = 'ประกาศอธิบดีกรมสรรพากร เกี่ยวกับภาษีมูลค่าเพิ่ม'

def cite(source_label, para='', sub=''):
    """คืน {'label': ข้อความอ้างอิงเต็ม, 'tokens': [โทเคนสำหรับตรวจ เช่น 'ฉบับที่ 57','ข้อ 3']}"""
    m = re.match(r'ฉบับ (\d+) ?(.*)$', source_label)
    if m:
        rest = m.group(2).strip()
        toks = ['ฉบับที่ ' + m.group(1)] + ['ข้อ ' + x for x in re.findall(r'ข้อ (\d+(?:/\d+)?)', rest)]
        return {'label': f'{ANN} (ฉบับที่ {m.group(1)})' + (' ' + rest if rest else ''), 'tokens': toks}
    m = re.match(r'มาตรา ([\d/]+)', source_label)
    if m:
        base = sub or source_label
        toks = ['มาตรา ' + (re.match(r'มาตรา ([\d/]+)', base).group(1))]
        return {'label': 'ประมวลรัษฎากร ' + base + ((' ' + para) if para and not sub else ''), 'tokens': toks}
    return {'label': source_label, 'tokens': []}

def _line(s):
    return f"{s['subject']} {s['relation']} {s['object']}".replace('  ', ' ')

def compose_answer(pkg):
    st = pkg['status']
    if st == 'out_of_scope': return 'เรื่องนี้อยู่นอกขอบเขตการจดทะเบียนภาษีมูลค่าเพิ่ม (' + pkg.get('reason', '') + ')'
    if st == 'not_found': return 'ไม่พบเรื่องนี้ในประกาศและประมวลรัษฎากรที่มีอยู่ จึงยังตอบไม่ได้'
    if st == 'needs_expert':
        near = '; '.join(_line(f) + ' (' + f['cite']['label'] + ')' for f in pkg['review']['nearest'])
        return ('เรื่องนี้อยู่ในขอบเขตการจดทะเบียนภาษีมูลค่าเพิ่ม แต่ข้อมูลในประกาศและประมวลรัษฎากรที่มียังไม่พอจะตอบได้อย่างแน่ชัด จึงขอส่งให้ผู้เชี่ยวชาญตรวจสอบก่อน'
                + ('\nข้อมูลใกล้เคียง (ไม่ใช่คำตอบ): ' + near if near else ''))
    out = []
    if st == 'needs_channel':
        out.append('คำถามนี้ขึ้นกับช่องทางการจดทะเบียน กรุณาระบุว่าใช้ช่องทางใด: ' + ' / '.join(o['name'] for o in pkg['options']))
    elif pkg.get('channel_name'): out.append('ช่องทาง: ' + pkg['channel_name'])
    for i, step in enumerate(pkg['steps'], 1):
        items = '; '.join(_line(f) + ' (' + '; '.join([f['cite']['label']] + [a['cite']['label'] for a in f.get('also', [])]) + ')' for f in step['facts'])
        out.append(f"{i}) {step['title']}: {items}")
    for n in pkg.get('notes', []): out.append('หมายเหตุ: ' + n)
    if pkg['citations']: out.append('อ้างอิง: ' + '; '.join(c['label'] for c in pkg['citations']))
    return '\n'.join(out)

def build_llm_messages(pkg):
    system = open(os.path.join(HERE, 'answer_prompt.md'), encoding='utf-8').read()
    data = {'คำถาม': pkg['question'], 'ช่องทาง': pkg.get('channel_name', ''),
            'ขั้นตอน': [{'ลำดับ': i, 'หัวข้อ': s['title'], 'ข้อเท็จจริง': [{'ข้อความ': _line(f), 'ตัวบท': f['quote'], 'อ้างอิง': '; '.join([f['cite']['label']] + [a['cite']['label'] for a in f.get('also', [])])} for f in s['facts']]} for i, s in enumerate(pkg['steps'], 1)],
            'อ้างอิงที่ใช้ได้': [c['label'] for c in pkg['citations']], 'หมายเหตุ': pkg.get('notes', [])}
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': json.dumps(data, ensure_ascii=False, indent=1)}]

_REF = [r'ฉบับที่ \d+', r'มาตรา \d+(?:/\d+)?', r'ข้อ \d+(?:/\d+)?']
def _refs(text):
    t = re.sub(r'\s+', ' ', text.replace('ม.', 'มาตรา '))
    return {m.group(0) for rx in _REF for m in re.finditer(rx, t)}

def check_answer(text, pkg):
    """ok = ทุกการอ้างอิงในคำตอบอยู่ใน package และอ้างครบทุกโทเคนของอ้างอิงที่ใช้"""
    allowed = {t for c in pkg['citations'] for t in c['tokens']}
    # การอ้างที่ปรากฏอยู่ในถ้อยคำของข้อเท็จจริง/ตัวบทที่ให้มา (เช่น "ตามมาตรา 82/3") พูดถึงได้ แต่ไม่บังคับให้ต้องอ้างท้ายคำตอบ
    mentioned = set()
    for st in pkg['steps']:
        for f in st['facts']: mentioned |= _refs(' '.join([f['subject'], f['relation'], f['object'], f['quote']]))
    used = _refs(text)
    unknown = sorted(u for u in used if u not in allowed and u not in mentioned)
    missing = sorted(t for t in allowed if t not in used)
    return {'ok': not unknown and not missing, 'unknown_refs': unknown, 'missing_refs': missing}


# ================================================================ สรุปคำตอบย่อหน้าเดียว (ใช้กับหน้า graphrag_chat — ต้นแบบให้ summary_core.js ตรงกัน)
def short_ref(c):
    """ชื่ออ้างอิงสั้นสำหรับวงเล็บในย่อหน้า: ประกาศ -> 'ฉบับที่ 159 ข้อ 2' ; ประมวล -> 'ประมวลรัษฎากร มาตรา 85/1'"""
    if c['label'].startswith('ประกาศ') and c.get('tokens'): return ' '.join(c['tokens'])
    if c.get('tokens'): return 'ประมวลรัษฎากร ' + c['tokens'][0]
    return c['label']

def _facts_flat(pkg):
    out = []
    for st in pkg['steps']:
        for f in st['facts']: out.append((st['title'], f))
    return out

def build_summary_prompt(pkg):
    """พรอมต์ (ข้อความเดียว) ให้โมเดลเขียนสรุปย่อหน้าเดียว: กติกา + ข้อมูล JSON ของ answer_package"""
    head = open(os.path.join(HERE, 'summary_prompt.md'), encoding='utf-8').read().rstrip('\n') + '\n'
    data = {'คำถาม': pkg['question'], 'ช่องทาง': pkg.get('channel_name') or 'ไม่ได้ระบุ (ตอบรวมเมื่อข้อความของประกาศแต่ละช่องทางใกล้เคียงกัน)',
            'ข้อเท็จจริง': [{'ขั้น': t, 'ข้อความ': _line(f), 'ตัวบท': f['quote'],
                            'อ้างอิง': [c['label'] for c in [f['cite']] + [a['cite'] for a in f.get('also', [])]]} for t, f in _facts_flat(pkg)],
            'อ้างอิงที่ใช้ได้': [short_ref(c) for c in pkg['citations']], 'หมายเหตุ': pkg.get('notes', [])}
    return head + json.dumps(data, ensure_ascii=False, indent=1)

FALLBACK_MAX = 4      # ย่อหน้าสำรองใช้ข้อเท็จจริงไม่เกินกี่ข้อ (ข้อแรกของแต่ละขั้นก่อน แล้วเติมตามลำดับ) ที่เหลือดูได้ในแผงตัวบทอ้างอิง

def _pick_for_fallback(pkg):
    flat = _facts_flat(pkg); idx = []
    for si, st in enumerate(pkg['steps']):
        if st['facts']:
            k = next(i for i, (t, f) in enumerate(flat) if f is st['facts'][0] and t == st['title'])
            if k not in idx: idx.append(k)
    for k in range(len(flat)):
        if len(idx) >= FALLBACK_MAX: break
        if k not in idx: idx.append(k)
    return [flat[k] for k in sorted(idx[:max(FALLBACK_MAX, 0)] if len(idx) > FALLBACK_MAX else idx)]

def fallback_paragraph(pkg):
    """ย่อหน้าเดียวที่ประกอบด้วยกฎ (ไม่ใช้โมเดลภาษา) — ใช้เมื่อไม่มี LLM หรือย่อหน้าของโมเดลไม่ผ่านการตรวจ"""
    seen = set(); parts = []
    for _, f in _pick_for_fallback(pkg):
        line = _line(f)
        if line in seen: continue
        seen.add(line); refs = '; '.join(dict.fromkeys(short_ref(c) for c in [f['cite']] + [a['cite'] for a in f.get('also', [])]))
        parts.append(f'{line} ({refs})')
    head = ('ช่องทาง ' + pkg['channel_name'] + ': ') if pkg.get('channel_name') else ''
    total = len({_line(f) for _, f in _facts_flat(pkg)})
    more = (' (ดูข้อความตัวบทครบทุกข้อในส่วนอ้างอิง)' if total > len(parts) else '')
    tail = ''.join(' หมายเหตุ: ' + n + '.' for n in pkg.get('notes', []))
    return head + '; '.join(parts) + ('.' if parts else '') + more + tail

_NUMW = 'หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|ร้อย|พัน|หมื่น|แสน|ล้าน'
_NUM_UNIT = re.compile(r'(?:' + _NUMW + r')+\s?(?:วันทำการ|วัน|เดือน|ปี|บาท|ฉบับ|แห่ง|คน)')
_DIGITS = re.compile(r'[0-9]+(?:[.,][0-9]+)*')
_LIST_HEAD = re.compile(r'^\s*(?:[-*•·]|\d+[.)])\s', re.M)

def _sq(s):
    return re.sub(r'[\s,]+', '', s.replace('ม.', 'มาตรา '))

def check_summary(text, pkg):
    """ตรวจย่อหน้าที่โมเดลเขียน: ok = ย่อหน้าเดียว + ทุกอ้างอิงอยู่ในรายการที่ใช้ได้/ปรากฏในข้อมูล + ทุกตัวเลข(และเลขคำไทย+หน่วย)ปรากฏในข้อมูลที่ให้
    ไม่ตรวจความหมายของถ้อยคำ; คืน {'ok','reasons','unknown_refs','bad_numbers'}"""
    reasons = []; t = text.strip()
    if not t: return {'ok': False, 'reasons': ['ว่างเปล่า'], 'unknown_refs': [], 'bad_numbers': []}
    if re.search(r'\n\s*\n', t) or _LIST_HEAD.search(t) or '\n' in t or re.search(r'\*\*|^#', t, re.M): reasons.append('ไม่ใช่ย่อหน้าเดียวแบบข้อความล้วน')
    if len(t) > 1500: reasons.append('ยาวเกินไป')
    allowed = {tok for c in pkg['citations'] for tok in c['tokens']}
    mentioned = set(); src = [pkg['question']]
    for st in pkg['steps']:
        src.append(st['title'])
        for f in st['facts']:
            src += [f['subject'], f['relation'], f['object'], f['quote']] + [c['label'] for c in [f['cite']] + [a['cite'] for a in f.get('also', [])]]
    for s in src: mentioned |= _refs(s)
    unknown = sorted(u for u in _refs(t) if u not in allowed and u not in mentioned)
    if unknown: reasons.append('อ้างอิงที่ไม่มีในข้อมูล: ' + ', '.join(unknown))
    sq = _sq(' '.join(src)); bad = []
    for m in list(_DIGITS.finditer(t)) + list(_NUM_UNIT.finditer(t)):
        v = m.group(0)
        if _sq(v) not in sq and v not in bad: bad.append(v)
    if bad: reasons.append('ตัวเลข/ระยะเวลาที่ไม่มีในข้อมูล: ' + ', '.join(bad))
    return {'ok': not reasons, 'reasons': reasons, 'unknown_refs': unknown, 'bad_numbers': bad}
