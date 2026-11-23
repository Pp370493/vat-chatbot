# -*- coding: utf-8 -*-
"""สร้างกราฟ GraphRAG จากข้อเท็จจริงที่ตรวจแล้ว: เอนทิตี (โหนด) เชื่อมกันด้วยข้อเท็จจริง (เส้น)
รัน: python graphrag/build_graph.py   -> graphrag/graph.json  (และ facts_vectors.npy ถ้ามีโมเดล e5)"""
import json, os, re, sys, collections, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from entities import ENTITIES
from verify_facts import verify, norm, ROOT, load_units
OUT = os.path.join(ROOT, 'graphrag')
def entity_hits(text):
    t = norm(text); hits = []
    for name, aliases in ENTITIES.items():
        if any(norm(a) in t for a in aliases): hits.append(name)
    return hits
def build():
    facts, errs = verify()
    if errs: raise SystemExit('ข้อเท็จจริงไม่ผ่านการตรวจ:\n' + '\n'.join(errs[:10]))
    facts = [f for f in facts if f.get('topic') != 'filing']      # การยื่นแบบ/ชำระภาษี = นอกสโคป ไม่เข้ากราฟ
    U = load_units(); out = []
    for f in facts:
        s = entity_hits(f['subject']); o = entity_hits(f['object']); r = entity_hits(f['relation'])
        ents = list(dict.fromkeys(s + r + o))
        out.append({**f, 'subject_entities': s, 'object_entities': o, 'entities': ents, 'source_label': U[f['unit_id']]['label']})
    deg = collections.Counter(e for f in out for e in f['entities'])
    edges = collections.defaultdict(list)   # (a,b) -> [fact ids]
    for f in out:
        a = f['subject_entities'] or f['entities'][:1]; b = [e for e in f['entities'] if e not in a]
        for x in a:
            for y in b: edges[tuple(sorted((x, y)))].append(f['id'])
    nodes = [{'id': n, 'degree': deg.get(n, 0)} for n in ENTITIES]
    graph = {'nodes': nodes, 'facts': out, 'edges': [{'a': k[0], 'b': k[1], 'facts': v} for k, v in edges.items()]}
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
