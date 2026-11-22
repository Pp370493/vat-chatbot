# -*- coding: utf-8 -*-
import os, sys, unittest, shutil, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_data

FIX = os.path.join(HERE, 'fixtures', 'ok')

class T(unittest.TestCase):
    def test_ok_fixture(self):
        errs, ns, nq = build_data.validate(FIX)
        self.assertEqual(errs, []); self.assertEqual((ns, nq), (1, 1))

    def test_bad_refs_and_reference_line(self):
        d = tempfile.mkdtemp()
        try:
            shutil.copytree(FIX, d, dirs_exist_ok=True)
            with open(os.path.join(d, 'qa', 'sample.jsonl'), 'a', encoding='utf-8') as f:
                f.write('{"id":"QA_0002","question":"q","answer":"a","refs":["NOPE"],"source":"s","reviewed":false}\n')
            with open(os.path.join(d, 'statute', 'sample.jsonl'), 'a', encoding='utf-8') as f:
                f.write('{"id":"RC_BAD","kind":"statute","law":"x","section":"1","title":"t","text":"ข้อ 1 (ดูประกาศอธิบดีฯ ฉบับที่ 1)","notes":[],"source":"s","is_current":true,"focus":"หลัก","keywords":[]}\n')
            errs, _, _ = build_data.validate(d)
            self.assertTrue(any('NOPE' in e for e in errs), errs)
            self.assertTrue(any('RC_BAD' in e for e in errs), errs)
        finally:
            shutil.rmtree(d)

    def test_supersede_rules(self):
        d = tempfile.mkdtemp()
        try:
            shutil.copytree(FIX, d, dirs_exist_ok=True)
            with open(os.path.join(d, 'statute', 'sample.jsonl'), 'a', encoding='utf-8') as f:
                f.write('{"id":"VAT57_ART_04","kind":"announcement","law":"ประกาศ 57","section":"4","title":"t","text":"ข้อ 4 ทดสอบ","notes":[],"source":"s","is_current":true,"focus":"หลัก","keywords":[],"superseded_by":"VAT159_ART_05"}\n')
            errs, _, _ = build_data.validate(d)
            self.assertTrue(any('VAT159_ART_05' in e for e in errs), errs)
            self.assertTrue(any('is_current' in e for e in errs), errs)
        finally:
            shutil.rmtree(d)

if __name__ == '__main__':
    unittest.main()
