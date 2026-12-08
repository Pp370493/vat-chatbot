import sys, json, re, collections, statistics
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import verify_facts as V, entities as E
import build_graph as BG
assert BG.__file__.startswith('/home/user/vat-chatbot'), BG.__file__
ROOT = '/home/user/vat-chatbot'
g = json.load(open(ROOT + '/graphrag/graph.json', encoding='utf-8')); F = g['facts']
U = {u['id']: u for u in V.iter_unit_records()}
L1 = {i: u for i, u in U.items() if u['level'] == 'L1'}
cur = {i: u for i, u in L1.items() if str(u['is_current']) == 'True'}
# กลุ่มส่วนของข้อ/มาตราเดียวกัน
def base(uid): return re.sub(r'_[A-Z]$', '', uid)
groups = collections.defaultdict(list)
for i in cur: groups[base(i)].append(i)
for k in groups: groups[k].sort()
def start_type(raw):
    r = raw.lstrip()
    if re.match(r'^(ข้อ|มาตรา)\s*\d', r): return 'เริ่มที่ข้อ/มาตรา'
    if re.match(r'^[\(（]\s*[\dก-ฮ]', r): return 'เริ่มที่อนุข้อ/รายการ ( )'
    return 'เริ่มกลางข้อ (ไม่ขึ้นต้นข้อ/มาตรา/อนุข้อ)'
def sub_count(raw): return len(re.findall(r'(?m)^\s*[\(（]\s*[\dก-ฮ]+\s*[\)）]', raw))
rows = []
for uid, u in sorted(cur.items()):
    raw = u['raw']; grp = groups[base(uid)]; idx = grp.index(uid)
    m = re.search(r'ส่วน\s*(\d+)/(\d+)', u['label']); part_n = int(m.group(1)) if m else (idx + 1 if len(grp) > 1 else 1)
    split = len(grp) > 1 or bool(m); cont = split and part_n > 1
    st = start_type(raw)
    end = raw.rstrip()[-1:]
    rows.append(dict(id=uid, label=u['label'], doc=u['doc'], ln=len(raw), start=st, split=split, cont=cont, part=f'{part_n}/{len(grp) if len(grp) > 1 else (m.group(2) if m else 1)}', subs=sub_count(raw),
                     lead=(L1[grp[0]]['raw'].split('\n')[0][:160] if cont else ''), long=len(raw) > 1500))
R = {r['id']: r for r in rows}
byunit = collections.defaultdict(list)
for f in F: byunit[f['unit_id']].append(f)
GENERIC = {'ผู้ประกอบการ', 'ผู้ประกอบการจดทะเบียน', 'ผู้ประกอบการที่ยื่นคำขอจดทะเบียน', 'ผู้ยื่นคำขอ'}
ovr = {o['fact'] for o in json.load(open(ROOT + '/data/entity_overrides.json', encoding='utf-8'))['overrides']}
def cls(r):
    if r['cont'] and r['start'] != 'เริ่มที่ข้อ/มาตรา': return 'ท่อนต่อ (เริ่มกลางข้อ/มาตรา)'
    if r['long']: return 'ท่อนยาว > 1,500 ตัวอักษร'
    if r['split']: return 'ท่อนแรกของข้อที่ถูกตัด'
    return 'ปกติ (ทั้งข้อ/มาตราเดียวจบ)'
for r in rows: r['cls'] = cls(r)
def stat(units):
    fs = [f for u in units for f in byunit.get(u, [])]
    if not fs: return dict(units=len(units), facts=0)
    return dict(units=len(units), facts=len(fs), no_subj_ent=sum(1 for f in fs if not f['subject_entities']) / len(fs), avg_ent=statistics.mean(len(f['entities']) for f in fs),
                generic_subj=sum(1 for f in fs if V.norm(f['subject']) in {V.norm(x) for x in GENERIC}) / len(fs), no_ent=sum(1 for f in fs if not f['entities']) / len(fs), ovr=sum(1 for f in fs if f['id'] in ovr) / len(fs), ovr_n=sum(1 for f in fs if f['id'] in ovr))
bycls = collections.defaultdict(list)
for r in rows: bycls[r['cls']].append(r['id'])
S = {k: stat(v) for k, v in bycls.items()}
for k, v in S.items(): print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})
# what-if: เติมหัวข้อของข้อ/มาตราหลักหน้า subject ของข้อเท็จจริงในท่อนต่อ
wi = []
for r in rows:
    if r['cls'] != 'ท่อนต่อ (เริ่มกลางข้อ/มาตรา)': continue
    lead = r['lead']
    for f in byunit.get(r['id'], []):
        base_h = set(BG.entity_hits(f['subject'])) | set(BG.entity_hits(f['relation'])) | set(BG.entity_hits(f['object']))
        new_h = set(BG.entity_hits(lead + ' ' + f['subject'])) | set(BG.entity_hits(f['relation'])) | set(BG.entity_hits(f['object']))
        add = sorted(new_h - base_h)
        wi.append(dict(fid=f['id'], unit=r['id'], label=r['label'], subject=f['subject'], now=sorted(f['entities']), lead=lead, add=add, group=f.get('group') or 'answer'))
chg = [w for w in wi if w['add']]
print('what-if facts in continuation units', len(wi), 'would gain entities', len(chg), 'avg add', round(statistics.mean(len(w['add']) for w in chg), 2) if chg else 0)
print(collections.Counter(a for w in chg for a in w['add']).most_common(8))
# atom: node ตามบทบาทที่ไม่ได้มาจากข้อความ atom
A = g['atoms']; role_added = 0; tot = 0; per_unit = collections.Counter()
ROLEN = set(getattr(__import__('atoms'), 'ROLE_NODE', {}).values()) if True else set()
import atoms as AT; assert AT.__file__.startswith('/home/user/vat-chatbot'), AT.__file__
for a in A:
    tot += 1
    own = {n for n in E.ENTITIES if any(V.norm(x) in V.norm(a['text']) for x in E.tag_aliases(n) if x not in E.QUERY_IGNORE_ALIASES)}
    extra = [n for n in a.get('nodes', []) if n not in own]
    if extra: role_added += 1; per_unit[a['unit_id']] += 1
print('atoms', tot, 'with role-added nodes', role_added)
json.dump(dict(rows=rows, S=S, wi=wi, role_added=role_added, atoms=tot, per_unit=per_unit), open('chunk_audit.json', 'w', encoding='utf-8'), ensure_ascii=False, default=lambda o: dict(o))
print(collections.Counter(r['cls'] for r in rows)); print(collections.Counter(r['start'] for r in rows))
