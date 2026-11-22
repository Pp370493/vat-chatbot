# -*- coding: utf-8 -*-
"""สร้างไฟล์ HTML ไฟล์เดียว (graphrag_standalone.html) ที่ฝังกราฟ+ข้อเท็จจริง+ตัวค้น เปิดในเบราว์เซอร์ได้เลย ไม่ต้องติดตั้ง Python"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from entities import ENTITIES
g = json.load(open(os.path.join(HERE, 'graph.json'), encoding='utf-8'))
keep = ('id', 'subject', 'relation', 'object', 'quote', 'unit_id', 'reviewed', 'entities', 'source_label')
data = {'entities': ENTITIES, 'facts': [{k: f[k] for k in keep} for f in g['facts']], 'edges': g['edges']}
tpl = open(os.path.join(HERE, 'standalone_template.html'), encoding='utf-8').read()
core = open(os.path.join(HERE, 'standalone_core.js'), encoding='utf-8').read().split('if (typeof module')[0]
out = tpl.replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('</', '<\\/')).replace('__CORE__', core)
open(os.path.join(HERE, 'graphrag_standalone.html'), 'w', encoding='utf-8').write(out); print('bytes', len(out))
