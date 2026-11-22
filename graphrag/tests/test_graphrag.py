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
if __name__ == '__main__': unittest.main()
