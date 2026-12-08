# -*- coding: utf-8 -*-
"""ทดสอบ GraphRAG: ข้อเท็จจริงผ่านการตรวจ, กราฟสร้างได้, ตัวค้นและเว็บตอบถูก
รัน: python -m unittest graphrag/tests/test_graphrag.py  (จากรากของ repo; ต้องมีโมเดล e5 ที่ models/ หรือตั้ง VAT_E5_DIR)"""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from verify_facts import verify, quote_ok

class T(unittest.TestCase):
    def test_facts_verified(self):
        facts, errs = verify(); self.assertEqual(errs, []); self.assertGreater(len(facts), 0)
    def test_quote_must_match_source(self):
        self.assertTrue(quote_ok('ก ข … ค', 'ก  ข ง ค'))
        self.assertFalse(quote_ok('ค … ก', 'ก ข ค'))          # ลำดับสลับต้องไม่ผ่าน
        self.assertFalse(quote_ok('ไม่มีในต้นฉบับ', 'ก ข ค'))
    def test_query_penalty(self):
        from query import GraphRAG
        # บทลงโทษตัดออกจากกราฟแล้ว (ตามผู้ใช้): ไม่มีข้อเท็จจริงบทลงโทษ และทุกข้อที่เหลือมีข้อความอ้าง
        r = GraphRAG().ask('ไม่จดทะเบียนภาษีมูลค่าเพิ่มมีโทษอย่างไร')
        self.assertFalse(r['in_scope'])   # บทลงโทษนอกสโคป ระบบปฏิเสธและแสดงหัวข้อที่ตอบได้
        ids = [f['unit_id'] for f in r['facts']]
        self.assertNotIn('RC_S89', ids); self.assertNotIn('RC_S90_2', ids)
        self.assertTrue(all(f['quote'] and f['unit_id'] for f in r['facts']))
    def test_web(self):
        import app as A; c = A.app.test_client()
        self.assertEqual(c.post('/api/ask', json={'question': ' '}).status_code, 400)
        r = c.post('/api/ask', json={'question': 'ใครมีอำนาจออกใบทะเบียนภาษีมูลค่าเพิ่ม'}).get_json()
        self.assertTrue(r['facts']); self.assertEqual(c.get('/').status_code, 200)
        g = c.get('/api/graph').get_json(); self.assertGreater(len(g['nodes']), 10)

    def test_reference_facts_in_graph_but_never_answered(self):
        # ข้อเท็จจริงกลุ่มอ้างอิง (ยื่นแบบ บทลงโทษ ใบกำกับภาษี ฯลฯ) อยู่ในกราฟครบ 98 หน่วย แต่ไม่ถูกใช้ตอบ
        import json
        g = json.load(open(os.path.join(os.path.dirname(HERE), 'graph.json'), encoding='utf-8'))
        ref = {f['id'] for f in g['facts'] if f.get('group') == 'reference'}
        self.assertTrue(all(f.get('group') == 'reference' for f in g['facts'] if f.get('topic') == 'filing'))
        self.assertIn('RC_S83', {f['unit_id'] for f in g['facts']})
        from query import GraphRAG
        gr = GraphRAG(use_vectors=False)
        cases = json.load(open(os.path.join(HERE, 'scope_cases.json'), encoding='utf-8'))
        for q in cases['in_scope'] + ['ขายของในตลาดนัด ต้องเสียภาษีมูลค่าเพิ่มหรือไม่']:
            r = gr.ask(q)
            self.assertFalse([f['id'] for f in r['facts'] if f['id'] in ref], q)
        r = gr.ask('ไม่จดทะเบียนภาษีมูลค่าเพิ่มมีโทษอย่างไร')
        self.assertFalse(r['in_scope']); self.assertEqual(r['facts'], [])
    # ---- สโคป (ชุดพัฒนาที่ผู้เขียนสร้างเอง ดู tests/scope_cases.json)
    def _cases(self):
        import json; return json.load(open(os.path.join(HERE, 'scope_cases.json'), encoding='utf-8'))
    def test_scope_python(self):
        from query import GraphRAG
        G = GraphRAG(use_vectors=False); C = self._cases()
        bad_in = [q for q in C['in_scope'] if not G.scope(q)[0]]; bad_out = [q for q in C['out_of_scope'] if G.scope(q)[0]]
        self.assertEqual(bad_in, [], 'ปฏิเสธผิด'); self.assertEqual(bad_out, [], 'ตอบผิด')
    def test_out_of_scope_returns_no_facts(self):
        from query import GraphRAG
        r = GraphRAG(use_vectors=False).ask('ภาษีเงินได้บุคคลธรรมดาคำนวณอย่างไร')
        self.assertFalse(r['in_scope']); self.assertEqual(r['facts'], []); self.assertTrue(r['topics'])
    def test_scope_js_matches_python(self):
        import json, subprocess, shutil
        if not shutil.which('node'): self.skipTest('ไม่มี node')
        from query import GraphRAG
        from entities import REFERENCE_ENTITIES, OUT_PHRASES, ENTITIES, CORE, PERIPHERAL_MIN, OTHER_TAX, QUERY_IGNORE_ALIASES, TOPICS, WEAK_SCORE, NOT_VAT_REG, VAT_MARK, SCOPE_ANCHORS, FILING_TERMS, PENALTY_SHARED, DEFINITION_ENTITIES, DEFN_CUES
        C = self._cases(); qs = C['in_scope'] + C['out_of_scope']
        g = json.load(open(os.path.join(os.path.dirname(HERE), 'graph.json'), encoding='utf-8'))
        data = {'scope': {'core': sorted(CORE), 'peripheral_min': PERIPHERAL_MIN, 'other_tax': OTHER_TAX, 'ignore_aliases': QUERY_IGNORE_ALIASES, 'topics': TOPICS,
                          'weak_score': WEAK_SCORE, 'not_vat_reg': NOT_VAT_REG, 'vat_mark': VAT_MARK, 'anchors': SCOPE_ANCHORS, 'filing_terms': FILING_TERMS, 'penalty_shared': sorted(PENALTY_SHARED), 'definition_entities': DEFINITION_ENTITIES, 'defn_cues': DEFN_CUES, 'out_phrases': OUT_PHRASES, 'reference_entities': sorted(REFERENCE_ENTITIES)},
                'entities': ENTITIES, 'facts': g['facts'], 'edges': g['edges']}
        js = ("const C=require(process.argv[1])(JSON.parse(require('fs').readFileSync(0,'utf8')));"
              "const qs=JSON.parse(process.argv[2]);console.log(JSON.stringify(qs.map(q=>C.scope(q)[0])))")
        out = subprocess.run(['node', '-e', js, os.path.join(os.path.dirname(HERE), 'standalone_core.js'), json.dumps(qs, ensure_ascii=False)],
                             input=json.dumps(data, ensure_ascii=False), capture_output=True, text=True, check=True).stdout
        G = GraphRAG(use_vectors=False)
        self.assertEqual(json.loads(out), [G.scope(q)[0] for q in qs])

class TestAtoms(unittest.TestCase):
    """ชั้น atom: หน่วยย่อยของตัวบท เป็นรายละเอียดประกอบข้อเท็จจริง (reviewed=false) ไม่เปลี่ยนผลตอบเดิม"""
    def test_atoms_verbatim_unique_covered(self):
        import atoms as A
        facts_units = {f['unit_id'] for f in __import__('verify_facts').verify()[0] if f.get('group') != 'reference'}
        atoms, rels = A.build(facts_units)
        self.assertEqual(A.check(atoms), [])              # ตรงตัวบท + รหัสไม่ซ้ำ
        cov = A.coverage(atoms); self.assertTrue(all(c >= 0.99 for c in cov.values()), [k for k, c in cov.items() if c < 0.99][:5])
    def test_graph_has_atoms_and_facts_unchanged(self):
        import json
        g = json.load(open(os.path.join(os.path.dirname(HERE), 'graph.json'), encoding='utf-8'))
        self.assertGreater(len(g['atoms']), 1400); self.assertEqual(sorted(f['id'] for f in g['facts']), [f'f{n:03d}' for n in range(1, 277)])   # f001–f262 เดิม + f263–f276 (ม.81 ที่ขาด + ม.81/2)
        self.assertTrue(all(a['reviewed'] is False for a in g['atoms']))
        ids = {a['id'] for a in g['atoms']}; self.assertTrue(all(e['a'] in ids and e['b'] in ids for e in g['atom_edges']))
    def test_reference_atoms_never_answer(self):
        from query import GraphRAG
        G = GraphRAG(use_vectors=False)
        ref = {a['id'] for a in G.g['atoms'] if a.get('group') == 'reference'}; self.assertTrue(ref)
        self.assertFalse(ref & set(G.atoms))               # ดัชนีตอบไม่มี atom กลุ่มอ้างอิง
        for q in ['จดแวทต้องเตรียมอะไรบ้าง', 'ให้ยื่นคำขอจดทะเบียนภายในกี่วัน', 'กิจการขายปุ๋ยต้องจดทะเบียนไหม']:
            r = G.ask(q); ids = [x['id'] for d in r.get('details', {}).values() for v in d.values() for x in v if 'id' in x] + [a['id'] for a in r.get('atoms', [])]
            self.assertFalse(set(ids) & ref, q)
    def test_details_attached_to_fact(self):
        from query import GraphRAG
        G = GraphRAG(use_vectors=False); d = G._details(G.facts['f090'])        # ข้อ 3 ประกาศ 57: ยื่นภายในสามสิบวัน
        self.assertTrue(any('สามสิบวัน' in x['text'] for x in d.get('ระยะเวลา', [])))
    def test_details_js_matches_python(self):
        import json, subprocess, shutil
        if not shutil.which('node'): self.skipTest('ไม่มี node')
        from query import GraphRAG
        G = GraphRAG(use_vectors=False); path = os.path.join(os.path.dirname(HERE), 'graphrag_standalone.html')
        import re; m = re.search(r'DATA=(\{.*?\});\s*\n', open(path, encoding='utf-8').read(), re.S)
        js = ("const C=require(process.argv[1])(JSON.parse(require('fs').readFileSync(0,'utf8')));const o={};"
              "JSON.parse(process.argv[2]).forEach(i=>o[i]=C.detailsOf(i));console.log(JSON.stringify(o))")
        ids = [f['id'] for f in G.g['facts'] if f.get('group') != 'reference']
        out = subprocess.run(['node', '-e', js, os.path.join(os.path.dirname(HERE), 'standalone_core.js'), json.dumps(ids)], input=m.group(1), capture_output=True, text=True, check=True).stdout
        got = json.loads(out); canon = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
        self.assertEqual([i for i in ids if canon(got[i]) != canon(G._details(G.facts[i]))], [])

class TestAnswer(unittest.TestCase):
    """GraphRAG.answer: สโคป -> ช่องทาง -> ข้อของประกาศ -> ข้ามมาตราในประมวล -> ประกอบคำตอบ + อ้างอิง"""
    def _cases(self):
        import json; return json.load(open(os.path.join(HERE, 'chain_cases.json'), encoding='utf-8'))['cases']
    def test_chain_cases(self):
        from query import GraphRAG
        G = GraphRAG(use_vectors=False)
        for c in self._cases():
            p = G.answer(c['q'], c['channel']); tag = c['q'][:30] + ' ' + str(c['channel'])
            self.assertEqual(p['status'], c['status'], tag)
            if 'mode' in c: self.assertEqual(p['mode'], c['mode'], tag)
            if 'not_mode' in c: self.assertNotEqual(p['mode'], c['not_mode'], tag)
            if 'steps' in c: self.assertEqual([[f['id'] for f in s['facts']] for s in p['steps']], c['steps'], tag)
            if 'options' in c: self.assertEqual([o['channel'] for o in p['options']], c['options'], tag)
            for i, ids in c.get('step_contains', {}).items(): self.assertTrue(set(ids) <= {f['id'] for f in p['steps'][int(i)]['facts']}, tag)
            if 'anywhere' in c: self.assertTrue(set(c['anywhere']) <= {f['id'] for s in p['steps'] for f in s['facts']}, tag + ' anywhere')
            for k, ids in c.get('also', {}).items():           # ข้อเท็จจริงของประกาศฉบับอื่นที่รวมอยู่ใน entry เดียว (ตอบครั้งเดียว อ้างอิงครบ)
                si, fi = (int(x) for x in k.split('.')); self.assertEqual([a['id'] for a in p['steps'][si]['facts'][fi].get('also', [])], ids, tag + ' also ' + k)
            for t in c.get('cites', []): self.assertTrue(any(t in x['label'] for x in p['citations']), tag + ' ขาดอ้างอิง ' + t)
    def test_merge_never_combines_same_announcement(self):
        from query import GraphRAG
        from chains import channel_of_unit
        G = GraphRAG(use_vectors=False)
        for q in ['ใครมีอำนาจออกใบทะเบียนภาษีมูลค่าเพิ่ม', 'เจ้าพนักงานสรรพากรไม่ออกใบทะเบียนให้ในกรณีใดบ้าง', 'ผู้ประกอบการมีสถานประกอบการหลายแห่ง จะได้ใบทะเบียนกี่ใบ']:
            for s in G.answer(q)['steps']:
                for f in s['facts']:
                    ch = [channel_of_unit(f['unit_id'])] + [channel_of_unit(G.facts[a['id']]['unit_id']) for a in f.get('also', [])]
                    self.assertEqual(len(ch), len(set(ch)), q)                       # คนละช่องทางเท่านั้น
                    self.assertNotIn('RC', ch[1:], q)                               # ไม่รวมประมวลเข้ากับประกาศ
    def test_supplement_unit_81_2_loaded_and_core_data_untouched(self):
        import json
        from verify_facts import load_units, ROOT
        self.assertIn('RC_S81_2', load_units())                                              # หน่วยเสริมจากข้อความที่ผู้ใช้ส่ง
        self.assertNotIn('RC_S81_2', open(os.path.join(ROOT, 'data', 'units.jsonl'), encoding='utf-8').read())   # ชุด v8 เดิมไม่ถูกแก้
        g = json.load(open(os.path.join(ROOT, 'graphrag', 'graph.json'), encoding='utf-8'))
        self.assertTrue(any(a['unit_id'] == 'RC_S81_2' for a in g['atoms']))
    def test_reference_and_out_of_scope_facts_never_in_answers(self):
        from query import GraphRAG
        G = GraphRAG(use_vectors=False); banned = {f'f{n}' for n in range(192, 199)}
        for q in ['จดแวทต้องเตรียมอะไรบ้าง', 'ใครมีอำนาจออกใบทะเบียนภาษีมูลค่าเพิ่ม', 'ผู้ประกอบการนอกราชอาณาจักรมีตัวแทนยื่นจดทะเบียนได้ไหม', 'จดทะเบียนล่วงหน้าก่อนเริ่มกิจการได้กี่เดือน']:
            for ch in (None, '57', '159', '234'):
                p = G.answer(q, ch); self.assertFalse(banned & {f['id'] for s in p['steps'] for f in s['facts']}, q)
    def test_compose_and_check(self):
        from query import GraphRAG
        import compose as CP
        G = GraphRAG(use_vectors=False); p = G.answer('ถ้าประกอบกิจการขายปุ๋ย ต้องยื่นคำขอจดทะเบียนอะไรบ้าง และเงื่อนไขในการยื่น', '57')
        self.assertIn('มีสิทธิ', p['text']); self.assertNotIn('มีสิทธิ ต้อง', p['text'])        # คงถ้อยคำ "มีสิทธิ" ตามตัวบท
        self.assertTrue(CP.check_answer(p['text'], p)['ok'], CP.check_answer(p['text'], p))       # คำตอบแบบ ก อ้างครบและไม่เกิน package
        bad = CP.check_answer(p['text'] + ' ตามมาตรา 999', p); self.assertFalse(bad['ok']); self.assertIn('มาตรา 999', bad['unknown_refs'])
        short = CP.check_answer('กิจการขายปุ๋ยได้รับยกเว้น (ประมวลรัษฎากร มาตรา 81)', p); self.assertFalse(short['ok']); self.assertTrue(short['missing_refs'])
        m = CP.build_llm_messages(p); self.assertEqual([x['role'] for x in m], ['system', 'user']); self.assertIn('อ้างอิง', m[0]['content'])
        for c in p['citations']: self.assertIn(c['label'], m[1]['content'])
    def test_answer_js_matches_python(self):
        import json, subprocess, shutil, re
        if not shutil.which('node'): self.skipTest('ไม่มี node')
        from query import GraphRAG
        G = GraphRAG(use_vectors=False); cases = self._cases()
        html = open(os.path.join(os.path.dirname(HERE), 'graphrag_standalone.html'), encoding='utf-8').read()
        data = re.search(r'DATA=(\{.*?\});\s*\n', html, re.S).group(1)
        js = ("const C=require(process.argv[1])(JSON.parse(require('fs').readFileSync(0,'utf8')));"
              "console.log(JSON.stringify(JSON.parse(process.argv[2]).map(([q,c])=>{const p=C.answer(q,c);return [p.status,p.mode,p.text]})))")
        job = [[c['q'], c['channel']] for c in cases]
        out = json.loads(subprocess.run(['node', '-e', js, os.path.join(os.path.dirname(HERE), 'standalone_core.js'), json.dumps(job, ensure_ascii=False)], input=data, capture_output=True, text=True, check=True).stdout)
        for (q, c), got in zip(job, out):
            p = G.answer(q, c); self.assertEqual([p['status'], p['mode'], p['text']], got, q[:30])
class TestEntityOverrides(unittest.TestCase):
    """ข้อเสนอแก้เอนทิตีข้อ 1 (คำเรียกจับคำถามอย่างเดียวไม่ติดป้าย) และข้อ 6 (ผู้ตรวจกำหนดเอนทิตีเอง)"""
    def setUp(self):
        sys.path.insert(0, os.path.dirname(HERE)); import build_graph, entities; self.B = build_graph; self.E = entities
    def _facts(self):
        return [{'id': 'fX', 'subject_entities': ['คนต่างด้าว'], 'object_entities': [], 'entities': ['คนต่างด้าว']}]
    def _write(self, ov):
        import tempfile, json; fd, p = tempfile.mkstemp(suffix='.json'); os.close(fd)
        json.dump({'overrides': ov}, open(p, 'w', encoding='utf-8'), ensure_ascii=False); self.addCleanup(os.remove, p); return p
    def test_unapproved_has_no_effect(self):
        out = self._facts(); p = self._write([{'fact': 'fX', 'add': ['สถานประกอบการ'], 'remove': ['คนต่างด้าว'], 'approved': False}])
        self.assertEqual(self.B.apply_overrides(out, p, whatif=False), (0, 1)); self.assertEqual(out[0]['entities'], ['คนต่างด้าว'])
    def test_approved_changes_tags(self):
        out = self._facts(); p = self._write([{'fact': 'fX', 'add': ['สถานประกอบการ'], 'remove': ['คนต่างด้าว'], 'approved': True, 'reviewer': 'ผู้ตรวจ'}])
        self.assertEqual(self.B.apply_overrides(out, p, whatif=False), (1, 0))
        self.assertEqual(out[0]['entities'], ['สถานประกอบการ']); self.assertEqual(out[0]['subject_entities'], []); self.assertTrue(out[0]['entity_override']['approved'])
    def test_bad_entity_name_stops_build(self):
        p = self._write([{'fact': 'fX', 'add': ['ไม่มีเอนทิตีนี้'], 'remove': [], 'approved': False}])
        with self.assertRaises(SystemExit): self.B.apply_overrides(self._facts(), p, whatif=False)
    def test_query_only_alias_does_not_tag(self):
        self.assertNotIn('การจดทะเบียนภาษีมูลค่าเพิ่ม', self.B.entity_hits('อยากจดแวท'))          # "จดแวท" ใช้จับคำถามอย่างเดียว
        self.assertIn('การจดทะเบียนภาษีมูลค่าเพิ่ม', self.B.entity_hits('ยื่นคำขอจดทะเบียนภาษีมูลค่าเพิ่ม'))
        for n, al in self.E.QUERY_ONLY_ALIASES.items():
            for a in al: self.assertIn(a, self.E.ENTITIES[n])                                        # ทุกคำในรายการต้องเป็นคำเรียกที่มีอยู่จริง
    def test_override_file_valid(self):
        self.B.apply_overrides([dict(f) for f in __import__('json').load(open(os.path.join(os.path.dirname(HERE), 'graph.json'), encoding='utf-8'))['facts']], whatif=False)
class TestGate(unittest.TestCase):
    """ด่านตรวจนอกสโคป (ต้องเข้มคงเดิม) + ด่านข้อมูลพอ (ไม่ไวต่อคำพูด แต่ยังกันการกระทำที่ฐานไม่รองรับ) — ชุด tests/gate_*.json"""
    FILL = ['เมื่อไหร่', 'ใช่ไหม', 'ครับ']; ANSD = ('ok', 'needs_channel')
    def setUp(self):
        sys.path.insert(0, os.path.dirname(HERE)); import query; self.G = query.GraphRAG(use_vectors=False)
    def _cases(self, name):
        import json; return json.load(open(os.path.join(HERE, name), encoding='utf-8'))['cases']
    def test_strip_fillers(self):
        f = self.G.strip_fillers
        self.assertNotIn('ไหม', f('จดแวทใช่ไหมครับ')); self.assertNotIn('เมื่อไหร่', f('จดเมื่อไหร่'))
        self.assertIn('คะแนน', f('คะแนนเท่าไร')); self.assertIn('แนะนำ', f('แนะนำหน่อยนะ'))     # ไม่ตัดคำสั้นที่อยู่ในคำอื่น
    def test_out_of_scope_never_leaks(self):
        for c in self._cases('gate_oos.json')[::3]:
            for suf in [''] + [' ' + x for x in self.FILL]:
                self.assertEqual(self.G.answer(c['q'] + suf, c.get('ch'))['status'], 'out_of_scope', c['q'][:40] + suf)
    def test_answerable_not_flipped_by_fillers(self):
        n = 0
        for c in self._cases('gate_answerable.json')[::6]:
            if self.G.answer(c['q'], c.get('ch'))['status'] not in self.ANSD: continue
            for x in self.FILL:
                self.assertIn(self.G.answer(c['q'] + ' ' + x, c.get('ch'))['status'], self.ANSD, c['q'][:40] + ' ' + x); n += 1
        self.assertGreater(n, 10)
    def test_action_check(self):
        self.assertEqual(self.G.answer('ยกเลิกคำขอจดทะเบียนที่ยื่นไปแล้วต้องทำอย่างไร')['status'], 'needs_expert')
        self.assertEqual(self.G.answer('จดทะเบียนล่วงหน้าก่อนเริ่มกิจการได้กี่เดือน')['status'], 'ok')
    def test_js_matches_python_gate(self):
        import json, subprocess, shutil, re
        if not shutil.which('node'): self.skipTest('ไม่มี node')
        html = open(os.path.join(os.path.dirname(HERE), 'graphrag_standalone.html'), encoding='utf-8').read()
        data = re.search(r'DATA=(\{.*?\});\s*\n', html, re.S).group(1)
        qs = [c['q'] for c in self._cases('gate_expert_heldout.json')[:6]] + ['วันที่เป็นผู้ประกอบการจด vat เมื่อไหร่', 'วันที่เป็นผู้ประกอบการจด vat ใช่ไหมครับ', 'ขายปุ๋ยต้องจดแวทไหม ครับ', 'ภาษีเงินได้บุคคลธรรมดาคำนวณอย่างไร ครับ', 'จดทะเบียนล่วงหน้าก่อนเริ่มกิจการได้กี่เดือน ยังไง']
        js = ("const D=JSON.parse(require('fs').readFileSync(0,'utf8'));const C=require(process.argv[1])(D.data);console.log(JSON.stringify(D.qs.map(q=>{const p=C.answer(q,null);return [p.status,p.mode,p.text]})))")
        out = json.loads(subprocess.run(['node', '-e', js, os.path.join(os.path.dirname(HERE), 'standalone_core.js')], input='{"data":' + data + ',"qs":' + json.dumps(qs, ensure_ascii=False) + '}', capture_output=True, text=True, check=True).stdout)
        for q, got in zip(qs, out):
            p = self.G.answer(q); self.assertEqual([p['status'], p['mode'], p['text']], got, q[:40])
class TestSummary(unittest.TestCase):
    """สรุปคำตอบย่อหน้าเดียว: compose.py (ต้นแบบ) ตรงกับ summary_core.js ทุกกรณี และตัวตรวจจับการแต่งเอง"""
    QS = [('จดทะเบียนล่วงหน้าก่อนเริ่มกิจการได้กี่เดือน', None), ('ใครมีอำนาจออกใบทะเบียนภาษีมูลค่าเพิ่ม', None), ('ขายปุ๋ยต้องจดแวทไหม', None),
          ('เปรียบเทียบเอกสารที่นิติบุคคลต้องแนบ ระหว่างยื่นด้วยกระดาษกับยื่นทางอินเทอร์เน็ต', None), ('นิติบุคคลที่อยู่ระหว่างชำระบัญชีจะยื่นคำขอจดทะเบียนภาษีมูลค่าเพิ่มได้หรือไม่', '159'),
          ('ผู้ประกอบการที่ขายสินค้าเฉพาะบางเดือนตามฤดูกาล ต้องจดทะเบียนภาษีมูลค่าเพิ่มตลอดทั้งปีหรือไม่', None)]
    def setUp(self):
        sys.path.insert(0, os.path.dirname(HERE)); import compose, query; self.CP = compose; self.G = query.GraphRAG(use_vectors=False)
    def test_checker(self):
        p = self.G.answer('จดทะเบียนล่วงหน้าก่อนเริ่มกิจการได้กี่เดือน'); ck = self.CP.check_summary
        self.assertTrue(ck('ยื่นได้ภายในหกเดือนก่อนวันเริ่มประกอบกิจการ (ฉบับที่ 159 ข้อ 2)', p)['ok'])
        self.assertFalse(ck('ยื่นได้ภายในหกเดือน (ฉบับที่ 159 ข้อ 99)', p)['ok'])                 # อ้างอิงที่ไม่มี
        self.assertFalse(ck('ยื่นได้ภายในเก้าสิบวัน (ฉบับที่ 159 ข้อ 2)', p)['ok'])              # ระยะเวลาที่ไม่มีในข้อมูล
        self.assertFalse(ck('ยื่นได้ภายในหกเดือน 12 ครั้ง (ฉบับที่ 159 ข้อ 2)', p)['ok'])        # ตัวเลขที่ไม่มี
        self.assertFalse(ck('บรรทัดแรก\n\nบรรทัดสอง', p)['ok']); self.assertFalse(ck('- ข้อหนึ่ง\n- ข้อสอง', p)['ok']); self.assertFalse(ck('', p)['ok'])
    def test_prompt_and_fallback(self):
        p = self.G.answer(*self.QS[0]); pr = self.CP.build_summary_prompt(p)
        self.assertIn('ย่อหน้าเดียว', pr); self.assertIn(p['steps'][0]['facts'][0]['quote'], pr)
        for c in p['citations']: self.assertIn(self.CP.short_ref(c), pr)
        self.assertTrue(self.CP.check_summary(self.CP.fallback_paragraph(p), p)['ok'])           # ย่อหน้าสำรองต้องผ่านตัวตรวจของตัวเอง
    def test_js_matches_python(self):
        import json, subprocess, shutil, re
        if not shutil.which('node'): self.skipTest('ไม่มี node')
        html = open(os.path.join(os.path.dirname(HERE), 'graphrag_standalone.html'), encoding='utf-8').read()
        data = re.search(r'DATA=(\{.*?\});\s*\n', html, re.S).group(1)
        head = open(os.path.join(os.path.dirname(HERE), 'summary_prompt.md'), encoding='utf-8').read().rstrip('\n') + '\n'
        texts = ['ยื่นได้ภายในหกเดือน (ฉบับที่ 159 ข้อ 2)', 'ยื่นภายในเก้าสิบวัน (ฉบับที่ 159 ข้อ 99)', 'ก\n\nข', '- ก\n- ข', 'ตามมาตรา 85 ภายใน 30 วัน และ 600,000 บาท', 'ไม่ต้องจดทะเบียน (ประมวลรัษฎากร มาตรา 85/3)']
        js = ("const D=JSON.parse(require('fs').readFileSync(0,'utf8'));const C=require(process.argv[1])(D.data);const S=require(process.argv[2])(D.head);"
              "console.log(JSON.stringify(D.qs.map(([q,ch])=>{const p=C.answer(q,ch);return [S.buildSummaryPrompt(p),S.fallbackParagraph(p),D.texts.map(t=>S.checkSummary(t,p))]})))")
        core = os.path.join(os.path.dirname(HERE), 'standalone_core.js'); sc = os.path.join(os.path.dirname(HERE), 'summary_core.js')
        inp = '{"data":' + data + ',"head":' + json.dumps(head, ensure_ascii=False) + ',"qs":' + json.dumps(self.QS, ensure_ascii=False) + ',"texts":' + json.dumps(texts, ensure_ascii=False) + '}'
        out = json.loads(subprocess.run(['node', '-e', js, core, sc], input=inp, capture_output=True, text=True, check=True).stdout)
        for (q, ch), got in zip(self.QS, out):
            p = self.G.answer(q, ch)
            if p['status'] != 'ok': continue
            self.assertEqual(self.CP.build_summary_prompt(p), got[0], 'prompt ' + q[:25]); self.assertEqual(self.CP.fallback_paragraph(p), got[1], 'fallback ' + q[:25])
            for t, g in zip(texts, got[2]): self.assertEqual(self.CP.check_summary(t, p), g, 'check ' + t[:20] + ' / ' + q[:25])
class TestSynonyms(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.path.dirname(HERE)); import synonyms; self.S = synonyms
    def test_expand_colloquial(self):
        self.assertIn('จดทะเบียนภาษีมูลค่าเพิ่ม', self.S.expand_query('อยากจด vat ต้องทำไง'))
    def test_idempotent(self):
        q = 'อยากจด vat ต้องทำไง'; a = self.S.expand_query(q); self.assertEqual(a, self.S.expand_query(a))
    def test_boundary_guard(self):
        q = 'อยากเปิดร้านต้องทำอย่างไร'; self.assertNotIn('เลิกประกอบกิจการ', self.S.expand_query(q))
    def test_not_corrupt_correct_words(self):
        q = 'ขอเปอร์เซ็นต์ส่วนลด'; self.assertEqual(self.S.expand_query(q), q); self.assertTrue(self.S.expand_query('คิดดอกเบี้ย 7 เปอร์เซ็นต์').startswith('คิดดอกเบี้ย 7 เปอร์เซ็นต์'))
    def test_statute_term_not_expanded(self):
        q = 'มีสถานประกอบการหลายแห่ง ต้องออกใบทะเบียนอย่างไร'; self.assertEqual(self.S.expand_query(q), q)
    def test_round2_proposals(self):
        self.assertIn('มีอำนาจวินิจฉัย', self.S.expand_query('ตีความไม่ตรงกันใครชี้ขาด'))
        e = self.S.expand_query('ใบ vat ยังไม่มา'); self.assertIn('ใบทะเบียนภาษีมูลค่าเพิ่ม', e); self.assertNotIn('ใบกำกับภาษี', e)
        self.assertFalse(__import__('query').GraphRAG().scope('ย้ายร้านไปจังหวัดอื่น ต้องแจ้ง vat ด้วยภพ09 ไหม')[0])
        self.assertFalse(__import__('query').GraphRAG().scope('ขอคืน vat จากการส่งออกต้องทำยังไง')[0])
    def test_intent_mark_only_piece_merged(self):
        G = __import__('query').GraphRAG(use_vectors=False)
        ints = G._intents('ผู้ประกอบการถือเป็นผู้ประกอบการจดทะเบียนตั้งแต่เมื่อใดหรือไม่ กรณีจดผ่านกรมพัฒนาธุรกิจการค้า')
        self.assertTrue(all(len(i) > 12 for i in ints), ints)
    def test_scope_definition_tier(self):
        G = __import__('query').GraphRAG(use_vectors=False)
        for q in ['ขายปุ๋ยเสียภาษีเงินได้เท่าไร', 'คลินิกต้องยื่น ภ.ง.ด.หักภาษี ณ ที่จ่ายไหม', 'ปล่อยเช่าห้องเสียอากรแสตมป์ไหม', 'หนังสือพิมพ์ฉบับวันนี้ราคาเท่าไร', 'รถบรรทุกต้องต่อภาษีรถประจำปีไหม', 'เปลี่ยนชื่อร้านต้องแจ้งแก้ใบแวทไหม']:
            self.assertFalse(G.scope(q)[0], q)          # คำพ้องที่ต่อท้ายต้องไม่ทำให้คำถามภาษีอื่น/นอกสโคปหลุดเข้ามา
        for q in ['ขายหนังสือพิมพ์ต้องเสียแวทไหม', 'ปล่อยเช่าห้องแถวต้องจดแวทไหม', 'ประกาศ 234 เริ่มใช้เมื่อไร']:
            self.assertTrue(G.scope(q)[0], q)
    def test_pp_code(self):
        self.assertIn('ภ.พ.01', self.S.expand_query('ยื่นแบบ ภพ01'))
if __name__ == '__main__': unittest.main()
