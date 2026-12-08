# -*- coding: utf-8 -*-
"""หน้าเว็บ GraphRAG (เวอร์ชันแรก): ถามคำถาม -> เอนทิตีเริ่มต้น -> เส้นทางบนกราฟ -> ข้อเท็จจริงพร้อมข้อความอ้าง
ไม่เรียกโมเดลภาษา รันได้ทั้งในเครื่องและบน cloud (ไลบรารีเบา ไม่ใช้ GPU)
รัน:  python graphrag/app.py   แล้วเปิด http://127.0.0.1:5000   (PORT/HOST ตั้งผ่านตัวแปรสภาพแวดล้อม)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from flask import Flask, jsonify, render_template, request
from query import GraphRAG
app = Flask(__name__, template_folder=os.path.join(HERE, 'templates'))
_G = None
def graph():
    global _G
    if _G is None: _G = GraphRAG()
    return _G
@app.get('/')
def index(): return render_template('index.html')
@app.get('/api/graph')
def api_graph():
    g = graph().g
    return jsonify(nodes=g['nodes'], edges=[{'a': e['a'], 'b': e['b'], 'n': len(e['facts'])} for e in g['edges']], facts=len(g['facts']),
                   reviewed=sum(1 for f in g['facts'] if f['reviewed']))
@app.post('/api/ask')
def api_ask():
    q = ((request.get_json(silent=True) or {}).get('question') or '').strip()
    if not q: return jsonify(error='กรุณาพิมพ์คำถาม'), 400
    if len(q) > 500: return jsonify(error='คำถามยาวเกิน 500 ตัวอักษร'), 400
    return jsonify(graph().ask(q))
@app.post('/api/answer')
def api_answer():
    j = request.get_json(silent=True) or {}; q = (j.get('question') or '').strip(); ch = j.get('channel') or None
    if not q: return jsonify(error='กรุณาพิมพ์คำถาม'), 400
    if len(q) > 500: return jsonify(error='คำถามยาวเกิน 500 ตัวอักษร'), 400
    if ch not in (None, '57', '159', '234'): return jsonify(error='ช่องทางไม่ถูกต้อง'), 400
    return jsonify(graph().answer(q, ch))
@app.get('/api/entity/<path:name>')
def api_entity(name):
    G = graph(); ids = G.by_entity.get(name, [])
    return jsonify(entity=name, facts=[{k: G.facts[i][k] for k in ('id', 'subject', 'relation', 'object', 'quote', 'source_label')} for i in ids])
if __name__ == '__main__':
    app.run(host=os.environ.get('HOST', '127.0.0.1'), port=int(os.environ.get('PORT', '5000')), debug=False)
