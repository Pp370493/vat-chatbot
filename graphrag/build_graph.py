# -*- coding: utf-8 -*-
"""สร้างกราฟ GraphRAG จากข้อเท็จจริงที่ตรวจแล้ว: เอนทิตี (โหนด) เชื่อมกันด้วยข้อเท็จจริง (เส้น)
รัน: python graphrag/build_graph.py   -> graphrag/graph.json  (และ facts_vectors.npy ถ้ามีโมเดล e5)"""
import json, os, re, sys, collections, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from entities import ENTITIES, tag_aliases
from verify_facts import verify, norm, ROOT, load_units
import atoms as ATOMS
import chains as CHAINS
OUT = os.path.join(ROOT, 'graphrag')
def entity_hits(text):
    t = norm(text); hits = []
    for name in ENTITIES:
        if any(norm(a) in t for a in tag_aliases(name)): hits.append(name)      # ใช้เฉพาะคำเรียกติดป้าย (ไม่รวมคำที่ใช้จับคำถามอย่างเดียว)
    return hits
OVERRIDES = os.path.join(ROOT, 'data', 'entity_overrides.json')
def apply_overrides(out, path=OVERRIDES, whatif=None):
    """ป้ายเอนทิตีที่ผู้ตรวจกำหนดเอง (data/entity_overrides.json) ใช้เฉพาะรายการ approved=true
    (whatif=True หรือ OVERRIDES_WHATIF=1: นับรายการรอตรวจด้วย ใช้ดูผลล่วงหน้าเท่านั้น ห้ามใช้สร้างฐานจริง)"""
    if whatif is None: whatif = os.environ.get('OVERRIDES_WHATIF') == '1'
    if not os.path.exists(path): return 0, 0
    data = json.load(open(path, encoding='utf-8')); byid = {f['id']: f for f in out}; errs = []; used = pend = 0
    for i, o in enumerate(data.get('overrides', [])):
        fid = o.get('fact'); f = byid.get(fid)
        if f is None: errs.append(f'รายการ {i + 1}: ไม่พบข้อเท็จจริง {fid}')
        for e in list(o.get('add', [])) + list(o.get('remove', [])):
            if e not in ENTITIES: errs.append(f'รายการ {i + 1} ({fid}): ไม่มีเอนทิตีชื่อ "{e}"')
        if not (o.get('approved') is True or whatif):
            pend += 1; continue
        if f is None: continue
        rm = set(o.get('remove', [])); side = 'subject_entities' if o.get('side') == 'subject' else 'object_entities'
        for k in ('subject_entities', 'object_entities', 'entities'): f[k] = [e for e in f[k] if e not in rm]
        for e in o.get('add', []):
            if e not in f[side]: f[side].append(e)
            if e not in f['entities']: f['entities'].append(e)
        f['entity_override'] = {'add': o.get('add', []), 'remove': o.get('remove', []), 'reviewer': o.get('reviewer', ''), 'approved': o.get('approved') is True}
        used += 1
    if errs: raise SystemExit('entity_overrides.json ไม่ผ่านการตรวจ:\n' + '\n'.join(errs[:20]))
    return used, pend
def build():
    facts, errs = verify()
    if errs: raise SystemExit('ข้อเท็จจริงไม่ผ่านการตรวจ:\n' + '\n'.join(errs[:10]))
    # ข้อเท็จจริงกลุ่มอ้างอิง (group=reference เช่น การยื่นแบบ บทลงโทษ ใบกำกับภาษี) อยู่ในกราฟแต่ไม่ถูกใช้ตอบ (ดู query.py)
    U = load_units(); out = []
    for f in facts:
        s = entity_hits(f['subject']); o = entity_hits(f['object']); r = entity_hits(f['relation'])
        ents = list(dict.fromkeys(s + r + o))
        out.append({**f, 'subject_entities': s, 'object_entities': o, 'entities': ents, 'source_label': U[f['unit_id']]['label']})
    used, pend = apply_overrides(out); print(f'ป้ายเอนทิตีที่ผู้ตรวจกำหนด: ใช้ {used} รายการ · รอตรวจ {pend} รายการ' + (' (โหมด what-if: นับรายการรอตรวจด้วย)' if os.environ.get('OVERRIDES_WHATIF') == '1' else ''))
    deg = collections.Counter(e for f in out for e in f['entities'])
    edges = collections.defaultdict(list)   # (a,b) -> [fact ids]
    for f in out:
        a = f['subject_entities'] or f['entities'][:1]; b = [e for e in f['entities'] if e not in a]
        for x in a:
            for y in b: edges[tuple(sorted((x, y)))].append(f['id'])
    nodes = [{'id': n, 'degree': deg.get(n, 0)} for n in ENTITIES]
    graph = {'nodes': nodes, 'facts': out, 'edges': [{'a': k[0], 'b': k[1], 'facts': v} for k, v in edges.items()]}
    # ชั้น atom: หน่วยย่อยของตัวบท (ไม่เปลี่ยนข้อเท็จจริง/เส้นเดิม) — atom เป็นรายละเอียดประกอบ reviewed=false
    reg_units = collections.defaultdict(set)      # หน่วย -> เอนทิตีของข้อเท็จจริงกลุ่มตอบ (ให้ atom ใส่ node ตามบทบาทเฉพาะที่หน่วยนั้นมีเรื่องนั้นจริง)
    for f in out:
        if f.get('group') != 'reference': reg_units[f['unit_id']].update(f['entities'])
    atoms, rels = ATOMS.build(reg_units); aerr = ATOMS.check(atoms)
    if aerr: raise SystemExit('atom ไม่ผ่านการตรวจ:\n' + '\n'.join(aerr[:10]))
    ATOMS.write(atoms)
    keep = ('id', 'unit_id', 'l0', 'role', 'modality', 'text', 'nodes', 'group', 'reviewed', 'parent_atom')
    ids = {a['id'] for a in atoms}; ctypes = {'condition_of', 'exception_of', 'modifies', 'object_of', 'part_of'}
    graph['atoms'] = [{**{k: a.get(k) for k in keep if a.get(k) not in (None, '')}, 'refs': [{'ref': r['ref'], 'targets': r['targets'], 'status': r['status'], **({'atom_targets': r['atom_targets']} if r.get('atom_targets') else {})} for r in a['refs']]} for a in atoms]
    graph['atom_edges'] = [{'a': a, 'type': t, 'b': b} for a, t, b, _ in rels if t in ctypes and a in ids and b in ids]
    graph['unit_links'] = sorted({(a['unit_id'], t) for a in atoms for r in a['refs'] for t in r['targets'] if t != a['unit_id']})
    graph['unit_links'] = [{'a': x, 'b': y} for x, y in graph['unit_links']]
    ans_atoms = [a for a in graph['atoms'] if not a.get('group')]
    graph['chain_edges'] = CHAINS.build(out, ans_atoms, graph['unit_links'])
    graph['fact_para'] = CHAINS.fact_paragraphs(out, ans_atoms)
    import collections as _c; print('chain_edges', dict(_c.Counter(e['type'] for e in graph['chain_edges'])))
    print(f"atom {len(atoms)} (กลุ่มตอบ {sum(1 for a in atoms if not a['group'])}) · เส้น atom {len(graph['atom_edges'])} · ลิงก์ข้ามหน่วย {len(graph['unit_links'])}")
    json.dump(graph, open(os.path.join(OUT, 'graph.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    no_ent = [f['id'] for f in out if not f['entities']]
    print(f'ข้อเท็จจริง {len(out)} · เอนทิตี {len(nodes)} (มีข้อเท็จจริง {sum(1 for n in nodes if n["degree"])}) · เส้นเชื่อม {len(edges)} · ไม่มีเอนทิตีเลย {len(no_ent)}')
    # เวกเตอร์ของข้อเท็จจริง (ถ้ามีโมเดล e5)
    try:
        import numpy as np
        sys.path.insert(0, os.path.join(ROOT, 'graphrag', 'core'))
        os.environ.setdefault('VAT_E5_DIR', os.path.join(ROOT, 'models', 'multilingual-e5-small-q8'))
        from embedders import OnnxE5
        E = OnnxE5().encode([f"{f['subject']} {f['relation']} {f['object']}" for f in out], 'doc')
        np.save(os.path.join(OUT, 'facts_vectors.npy'), E); json.dump([f['id'] for f in out], open(os.path.join(OUT, 'facts_vector_ids.json'), 'w'))
        ee = OnnxE5().encode([n + ' ' + ' '.join(ENTITIES[n]) for n in ENTITIES], 'doc'); np.save(os.path.join(OUT, 'entity_vectors.npy'), ee)
        print('สร้างเวกเตอร์ข้อเท็จจริงและเอนทิตีแล้ว', E.shape, ee.shape)
    except Exception as e:
        print('ข้ามการสร้างเวกเตอร์ (ใช้การจับคำแทน):', type(e).__name__, e)
    return graph
if __name__ == '__main__': build()
