import sys, json, ast, collections, statistics
sys.path.insert(0, '/home/user/vat-chatbot/graphrag')
import verify_facts as V
d = json.load(open('chunk_audit.json', encoding='utf-8')); rows = d['rows']
U = {u['id']: u for u in V.iter_unit_records() if u['level'] == 'L1'}
out = []
for r in rows:
    u = U[r['id']]
    try: kws = ast.literal_eval(u['keywords']) if isinstance(u['keywords'], str) else u['keywords']
    except Exception: kws = []
    nraw = V.norm(u['raw']); inn = [k for k in kws if V.norm(k) in nraw]; r['kw'] = len(kws); r['kw_in'] = len(inn); r['kw_out'] = [k for k in kws if k not in inn]
    out.append(r)
by = collections.defaultdict(list)
for r in out: by[r['cls']].append(r)
for k, v in by.items(): print(k, len(v), 'kw เฉลี่ย', round(statistics.mean(x['kw'] for x in v), 1), 'นอกข้อความหน่วย', round(sum(len(x['kw_out']) for x in v) / max(1, sum(x['kw'] for x in v)), 3), 'ยาวเฉลี่ย', round(statistics.mean(x['ln'] for x in v)))
print([ (r['id'], r['kw_out'][:6]) for r in out if r['cls'].startswith('ท่อนต่อ')][:6])
d['rows'] = out; json.dump(d, open('chunk_audit.json', 'w', encoding='utf-8'), ensure_ascii=False)
