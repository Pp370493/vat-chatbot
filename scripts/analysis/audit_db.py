import sys, json, re, collections, random, unicodedata, itertools
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import verify_facts as V, entities as E
ROOT = '/home/user/vat-chatbot'
g = json.load(open(ROOT + '/graphrag/graph.json', encoding='utf-8'))
U = V.load_units(); allu = {u['id']: u for u in V.iter_unit_records() if u['level'] == 'L1'}
facts = g['facts']; byid = {f['id']: f for f in facts}
TD = V.TD
def clean(s): return unicodedata.normalize('NFC', s).translate(TD).replace('ํา', 'ำ')
# ---------- A: ข้อเท็จจริง
THNUM = ['หนึ่ง','สอง','สาม','สี่','ห้า','หก','เจ็ด','แปด','เก้า','สิบ','ร้อย','พัน','หมื่น','แสน','ล้าน']
COND = ['ไม่เกิน','ไม่น้อยกว่า','ไม่มี','ไม่ต้อง','ไม่','เว้นแต่','ยกเว้น','เฉพาะ','ต้อง','อาจ','เมื่อ','ภายใน','ก่อน','หลัง','ถ้า','หาก','เว้น','ทุก','แต่']
def nums(s):
    s = V.norm(s); out = set(re.findall(r'\d[\d,\.]*\d|\d', s))
    return {x.replace(',', '') for x in out}
def bg(s):
    s = V.norm(s); return {s[i:i + 2] for i in range(len(s) - 1)}
def dice(a, b): return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0

# ตรวจว่าหน่วยหลักที่มีฉบับแก้ไข มีข้อความของฉบับแก้ไขรวมอยู่ครบ (ตรวจแบบแผ่นชิงเกิล 25 ตัวอักษร)
def shingles(t, n=25): return {t[i:i + n] for i in range(0, max(len(t) - n + 1, 1), 5)}
def parse_list(v):
    try: return json.loads(str(v).replace("'", '"'))
    except Exception: return []
AMD = {}
for uid, u in allu.items():
    am = parse_list(u.get('amended_by'))
    if not am: continue
    pn = V.norm(u['raw']); res = []
    for a in am:
        au = allu.get(a)
        if not au: res.append((0.0, a + ' ไม่พบ')); continue
        raw = au['raw']; m = max(raw.rfind('ให้ใช้ความต่อไปนี้แทน'), raw.rfind('ให้เพิ่มความต่อไปนี้'), raw.rfind('ความต่อไปนี้'))
        q1 = raw.find('“')
        if q1 >= 0: body = V.norm(raw[q1 + 1:].rsplit('”', 1)[0])
        else:
            body = V.norm(raw[m:]) if m >= 0 else V.norm(raw)
            body = re.sub(r'^.{0,30}?(แทน|ต่อไปนี้)', '', body, count=1) if m >= 0 else body
        body = body.replace('http://', '').replace('https://', '')
        sh = shingles(body); hit = sum(1 for x in sh if x in pn) / len(sh) if sh else 0
        res.append((round(hit, 2), a))
    best = max(r[0] for r in res)
    AMD[(uid, 'amended_by')] = (3 if best < 0.6 else 1, 'ฉบับแก้ไข ' + ', '.join(f'{a} (ข้อความใหม่พบในหน่วยหลัก {h:.0%})' for h, a in res))
flags = collections.defaultdict(list)    # fid -> [(sev, type, detail)]
def fl(fid, sev, typ, det): flags[fid].append((sev, typ, det))
for f in facts:
    fid = f['id']; u = allu.get(f['unit_id']); q = f['quote']; fact_txt = f['subject'] + f['relation'] + f['object']
    if u is None: fl(fid, 3, 'หน่วยไม่พบ', f['unit_id']); continue
    if str(u.get('is_current')) != 'True': fl(fid, 3, 'หน่วยไม่ใช่ฉบับปัจจุบัน', f"{u['label']} is_current={u.get('is_current')}")
    for k in ('amended_by', 'superseded_by'):
        v = u.get(k)
        if v and str(v) not in ('[]', 'None', ''):
            sev, det = AMD.get((f['unit_id'], k), (1, f'{k}={str(v)[:80]}'))
            fl(fid, sev, 'หน่วยหลักมีฉบับแก้ไข' if sev < 3 else 'หน่วยหลักไม่ตรงกับข้อความของฉบับแก้ไข', det)
    if not V.quote_ok(q, u['text']): fl(fid, 3, 'quote ไม่ตรงตัวบท', '')
    nf, nq, nu = nums(fact_txt), nums(q), nums(u['text'])
    miss = sorted(x for x in nf if x not in nq)
    if miss: fl(fid, 1 if all(x in nu for x in miss) else 3, 'ตัวเลขในข้อเท็จจริงไม่อยู่ใน quote', ', '.join(miss) + (' (อยู่ในหน่วยแต่นอก quote)' if all(x in nu for x in miss) else ' (ไม่อยู่ในหน่วยเลย)'))
    extra = sorted(x for x in nq if x not in nf)
    if extra and len(extra) >= 1: fl(fid, 1, 'ตัวเลขใน quote ที่ข้อเท็จจริงไม่กล่าวถึง', ', '.join(extra[:6]))
    nfact = V.norm(fact_txt); dropped = []
    for w in COND:
        nw = V.norm(w)
        if nw in V.norm(q) and nw not in nfact and not any(nw in V.norm(d) for d in dropped if d != w and len(d) > len(w) and False):
            dropped.append(w)
    dropped = [w for w in dropped if not any(w != x and w in x and x in dropped for x in dropped)]
    neg = [w for w in dropped if w in ('ไม่เกิน', 'ไม่น้อยกว่า', 'ไม่มี', 'ไม่ต้อง', 'ไม่', 'เว้นแต่', 'ยกเว้น', 'เว้น', 'เฉพาะ', 'อาจ')]
    if neg: fl(fid, 2, 'คำปฏิเสธ/ข้อยกเว้น/ข้อจำกัดอยู่ใน quote แต่ไม่อยู่ในข้อเท็จจริง', ', '.join(neg))
    elif len(dropped) >= 3: fl(fid, 1, 'คำเงื่อนไขหลายคำอยู่ใน quote แต่ไม่อยู่ในข้อเท็จจริง', ', '.join(dropped[:6]))
    nq_len = len(V.norm(q)); no_len = len(V.norm(f['object']))
    if nq_len < 20: fl(fid, 2, 'quote สั้นมาก', f'{nq_len} ตัวอักษร')
    if nq_len > 700: fl(fid, 1, 'quote ยาวมาก', f'{nq_len} ตัวอักษร')
    if no_len > 0.9 * nq_len and no_len > 60: fl(fid, 1, 'object เกือบเท่า quote (ไม่ได้สรุป)', f'{no_len}/{nq_len}')
    if q.count('…') >= 2: fl(fid, 1, 'quote ตัดหลายช่วง (…)', f"{q.count('…') + 1} ช่วง")
    if not f.get('entities'): fl(fid, 2, 'ไม่มีเอนทิตี', '')
# ซ้ำ/คล้าย
ans = [f for f in facts]
B = {f['id']: bg(f['subject'] + f['relation'] + f['object']) for f in facts}
pairs = []
for a, b in itertools.combinations(facts, 2):
    d = dice(B[a['id']], B[b['id']])
    if d >= 0.75: pairs.append((round(d, 3), a['id'], b['id'], a['unit_id'] == b['unit_id']))
pairs.sort(reverse=True)
for d, a, b, same in pairs:
    fl(a, 2 if (d >= 0.9 or same) else 0, 'คล้าย/ซ้ำกับข้ออื่น', f'{b} Dice={d} ' + ('หน่วยเดียวกัน' if same else 'คนละหน่วย')); fl(b, 2 if (d >= 0.9 or same) else 0, 'คล้าย/ซ้ำกับข้ออื่น', f'{a} Dice={d} ' + ('หน่วยเดียวกัน' if same else 'คนละหน่วย'))
# relation เดียวกัน object ต่าง ในหน่วยเดียวกัน (อาจขัดกัน)
grp = collections.defaultdict(list)
for f in facts: grp[(f['unit_id'], V.norm(f['subject']), V.norm(f['relation']))].append(f)
for k, v in grp.items():
    if len(v) > 1 and len({V.norm(x['object']) for x in v}) > 1:
        for x in v: fl(x['id'], 1, 'ประธาน+ความสัมพันธ์เดียวกัน object ต่างกัน (ตรวจว่าไม่ขัดกัน)', ', '.join(y['id'] for y in v if y is not x))
# กลุ่ม vs เอนทิตี
REF = set(E.REFERENCE_ENTITIES)
for f in facts:
    ents = set(f.get('entities') or [])
    if not ents: continue
    allref = ents <= REF
    if f.get('group') == 'reference' and not (ents & REF): fl(f['id'], 2, 'กลุ่ม reference แต่ไม่มีเอนทิตี reference', ', '.join(sorted(ents))[:100])
    if f.get('group') != 'reference' and allref: fl(f['id'], 2, 'กลุ่มตอบ แต่เอนทิตีเป็น reference ล้วน', ', '.join(sorted(ents))[:100])
# ---------- B: ความครอบคลุม
cited = collections.defaultdict(list)
for f in facts: cited[f['unit_id']].append(f)
def uncovered(u, qs):
    t = clean(u['text']); idx = [i for i, ch in enumerate(t) if not ch.isspace()]; nt = ''.join(t[i] for i in idx); cov = [False] * len(nt)
    for q in qs:
        pos = 0
        for seg in [x for x in q.split('…') if x.strip()]:
            n = clean(seg); n = re.sub(r'\s+', '', n); i = nt.find(n, pos)
            if i < 0: i = nt.find(n)
            if i >= 0:
                for j in range(i, i + len(n)): cov[j] = True
                pos = i + len(n)
    runs = []; i = 0
    while i < len(nt):
        if not cov[i]:
            j = i
            while j < len(nt) and not cov[j]: j += 1
            if j - i >= 40: runs.append((idx[i], idx[j - 1] + 1, j - i))
            i = j
        else: i += 1
    return t, runs, sum(cov), len(nt)
cov_rows = []; unc_rows = []
for uid, u in sorted(allu.items()):
    fs = cited.get(uid, [])
    t, runs, c, n = uncovered(u, [f['quote'] for f in fs]) if fs else (clean(u['text']), [], 0, len(V.norm(u['text'])))
    cov_rows.append(dict(id=uid, label=u['label'], doc=u['doc'], cur=str(u.get('is_current')), nf=len(fs), nfa=sum(1 for f in fs if f.get('group') != 'reference'), n=n, cov=round(c / n, 2) if n else 0, nruns=len(runs)))
    for a, b, ln in runs: unc_rows.append(dict(id=uid, label=u['label'], doc=u['doc'], cur=str(u.get('is_current')), ln=ln, text=t[a:b].strip()))
# ---------- C: เอนทิตี/กราฟ
ent_rows = []
deg = {n['id']: n['degree'] for n in g['nodes']}
efacts = collections.defaultdict(set)
for f in facts:
    for e in f.get('entities') or []: efacts[e].add(f['id'])
for name, al in E.ENTITIES.items():
    n = len(efacts.get(name, ())); notes = []
    if n == 0: notes.append(('2', 'ไม่มีข้อเท็จจริงเลย'))
    elif n == 1: notes.append(('1', 'มีข้อเท็จจริงเดียว'))
    if n > 0.25 * len(facts): notes.append(('1', f'เป็น hub ติด {n}/{len(facts)} ข้อ'))
    for a, sev in [(a, 2) for a in al if len(V.norm(a)) <= 2]: notes.append(('2', f'alias สั้นมาก "{a}"'))
    for s, t in notes: ent_rows.append(dict(kind='เอนทิตี', obj=name, sev=int(s), detail=t, extra=f"alias {len(al)}; ในกลุ่ม " + ('CORE' if name in E.CORE else 'REFERENCE' if name in REF else 'อื่น')))
al_owner = collections.defaultdict(set)
for name, al in E.ENTITIES.items():
    for a in al: al_owner[V.norm(a)].add(name)
for a, owners in al_owner.items():
    if len(owners) > 1: ent_rows.append(dict(kind='alias ชนกัน', obj=a, sev=2, detail='alias เดียวกันอยู่ใน ' + ' / '.join(sorted(owners)), extra=''))
names = set(E.ENTITIES); nodes = {n['id'] for n in g['nodes']}
for f in facts:
    for e in f.get('entities') or []:
        if e not in names: ent_rows.append(dict(kind='เอนทิตีไม่อยู่ใน entities.py', obj=e, sev=3, detail=f"จากข้อ {f['id']}", extra=''))
adj = collections.defaultdict(set)
for e in g['edges']: adj[e['a']].add(e['b']); adj[e['b']].add(e['a'])
seen = set(); comps = []
for n in nodes:
    if n in seen: continue
    st = [n]; c = set()
    while st:
        x = st.pop()
        if x in c: continue
        c.add(x); st += list(adj[x] - c)
    seen |= c; comps.append(c)
comps.sort(key=len, reverse=True)
for c in comps[1:]: ent_rows.append(dict(kind='เอนทิตีโดดเดี่ยว/แยกคอมโพเนนต์', obj=', '.join(sorted(c))[:120], sev=1, detail=f'คอมโพเนนต์ขนาด {len(c)} (ใหญ่สุด {len(comps[0])})', extra=''))
for e in g['unit_links']:
    for k in ('a', 'b'):
        u = allu.get(e[k])
        if u is None: ent_rows.append(dict(kind='unit_links', obj=f"{e['a']}↔{e['b']}", sev=3, detail=f'หน่วย {e[k]} ไม่พบ', extra=''))
        elif str(u.get('is_current')) != 'True': ent_rows.append(dict(kind='unit_links', obj=f"{e['a']}↔{e['b']}", sev=2, detail=f"หน่วย {e[k]} ไม่ใช่ฉบับปัจจุบัน", extra=''))
for e in g['chain_edges']:
    for k in ('a', 'b'):
        if e[k] not in byid: ent_rows.append(dict(kind='chain_edges', obj=f"{e['a']}→{e['b']}", sev=3, detail=f'ข้อเท็จจริง {e[k]} ไม่พบ', extra=''))
ovr = json.load(open(ROOT + '/data/entity_overrides.json', encoding='utf-8'))['overrides']
json.dump(dict(flags={k: v for k, v in flags.items()}, pairs=pairs, cov_rows=cov_rows, unc_rows=unc_rows, ent_rows=ent_rows, ovr=ovr, ncomp=[len(c) for c in comps]), open('audit_out.json', 'w', encoding='utf-8'), ensure_ascii=False)
cnt = collections.Counter(t for v in flags.values() for _, t, _ in v)
print('facts flagged', len(flags), '/', len(facts))
for t, n in cnt.most_common(): print(n, t)
print('pairs>=0.75', len(pairs), 'cov rows', len(cov_rows), 'zero-fact units', sum(1 for r in cov_rows if r['nf'] == 0), 'unc runs', len(unc_rows), 'ent rows', collections.Counter(r['kind'] for r in ent_rows), 'comps', [len(c) for c in comps][:6])
