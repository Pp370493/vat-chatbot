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
        r = GraphRAG().ask('ไม่จดทะเบียนภาษีมูลค่าเพิ่มมีโทษอย่างไร')
        ids = [f['unit_id'] for f in r['facts']]
        self.assertIn('RC_S90_2', ids); self.assertIn('RC_S89', ids)
        self.assertTrue(all(f['quote'] and f['unit_id'] for f in r['facts']))
    def test_web(self):
        import app as A; c = A.app.test_client()
        self.assertEqual(c.post('/api/ask', json={'question': ' '}).status_code, 400)
        r = c.post('/api/ask', json={'question': 'ใครมีอำนาจออกใบทะเบียนภาษีมูลค่าเพิ่ม'}).get_json()
        self.assertTrue(r['facts']); self.assertEqual(c.get('/').status_code, 200)
        g = c.get('/api/graph').get_json(); self.assertGreater(len(g['nodes']), 10)

    def test_filing_facts_not_in_graph(self):
        import json
        g = json.load(open(os.path.join(os.path.dirname(HERE), 'graph.json'), encoding='utf-8'))
        self.assertFalse([f['id'] for f in g['facts'] if f.get('topic') == 'filing'])
        self.assertNotIn('RC_S83', {f['unit_id'] for f in g['facts']})
        from query import GraphRAG
        r = GraphRAG(use_vectors=False).ask('ไม่จดทะเบียนภาษีมูลค่าเพิ่มมีโทษอย่างไร')
        self.assertTrue(r['in_scope']); self.assertNotIn('RC_S89_1', {f['unit_id'] for f in r['facts']})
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
        from entities import ENTITIES, CORE, PERIPHERAL_MIN, OTHER_TAX, QUERY_IGNORE_ALIASES, TOPICS, WEAK_SCORE, NOT_VAT_REG, VAT_MARK, SCOPE_ANCHORS, FILING_TERMS, PENALTY_SHARED
        C = self._cases(); qs = C['in_scope'] + C['out_of_scope']
        g = json.load(open(os.path.join(os.path.dirname(HERE), 'graph.json'), encoding='utf-8'))
        data = {'scope': {'core': sorted(CORE), 'peripheral_min': PERIPHERAL_MIN, 'other_tax': OTHER_TAX, 'ignore_aliases': QUERY_IGNORE_ALIASES, 'topics': TOPICS,
                          'weak_score': WEAK_SCORE, 'not_vat_reg': NOT_VAT_REG, 'vat_mark': VAT_MARK, 'anchors': SCOPE_ANCHORS, 'filing_terms': FILING_TERMS, 'penalty_shared': sorted(PENALTY_SHARED)},
                'entities': ENTITIES, 'facts': g['facts'], 'edges': g['edges']}
        js = ("const C=require(process.argv[1])(JSON.parse(require('fs').readFileSync(0,'utf8')));"
              "const qs=JSON.parse(process.argv[2]);console.log(JSON.stringify(qs.map(q=>C.scope(q)[0])))")
        out = subprocess.run(['node', '-e', js, os.path.join(os.path.dirname(HERE), 'standalone_core.js'), json.dumps(qs, ensure_ascii=False)],
                             input=json.dumps(data, ensure_ascii=False), capture_output=True, text=True, check=True).stdout
        G = GraphRAG(use_vectors=False)
        self.assertEqual(json.loads(out), [G.scope(q)[0] for q in qs])
if __name__ == '__main__': unittest.main()
