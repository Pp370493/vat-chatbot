# -*- coding: utf-8 -*-
"""ตัวค้น GraphRAG: คำถาม -> เอนทิตีเริ่มต้น -> เดินตามเส้นเชื่อม 2 ขั้น -> ข้อเท็จจริงที่เกี่ยวข้อง
ไม่เรียกโมเดลภาษา: คืนข้อเท็จจริง (ประธาน-ความสัมพันธ์-กรรม) พร้อมข้อความอ้างและที่มา เรียงตามความเกี่ยวข้อง
ใช้: from query import GraphRAG; G = GraphRAG(); G.ask('ไม่จดทะเบียนมีโทษอย่างไร')"""
import json, os, sys, math, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'core'))
os.environ.setdefault('VAT_E5_DIR', os.path.join(ROOT, 'models', 'multilingual-e5-small-q8'))
from entities import ENTITIES, CORE, PERIPHERAL_MIN, OTHER_TAX, QUERY_IGNORE_ALIASES, TOPICS, WEAK_SCORE, NOT_VAT_REG, VAT_MARK, SCOPE_ANCHORS, FILING_TERMS, PENALTY_SHARED
from verify_facts import norm

class GraphRAG:
    def __init__(self, use_vectors=True, hops=2):
        self.g = json.load(open(os.path.join(HERE, 'graph.json'), encoding='utf-8'))
        self.facts = {f['id']: f for f in self.g['facts']}; self.hops = hops
        self.names = list(ENTITIES); self.N = len(self.facts)
        self.adj = collections.defaultdict(set)
        for e in self.g['edges']: self.adj[e['a']].add(e['b']); self.adj[e['b']].add(e['a'])
        self.by_entity = collections.defaultdict(list)
        for f in self.g['facts']:
            for e in f['entities']: self.by_entity[e].append(f['id'])
        self.idf = {e: math.log((self.N + 1) / (1 + len(self.by_entity[e]))) + 0.2 for e in self.names}
        self.E = self.F = self.emb = None
        fv, ev = os.path.join(HERE, 'facts_vectors.npy'), os.path.join(HERE, 'entity_vectors.npy')
        if use_vectors and os.path.exists(fv) and os.path.exists(ev):
            try:
                from embedders import OnnxE5
                self.emb = OnnxE5(); F = np.load(fv); E = np.load(ev)
                self.mF = F.mean(axis=0); self.mE = E.mean(axis=0)
                self.F = self._c(F, self.mF); self.E = self._c(E, self.mE)
                self.fid = json.load(open(os.path.join(HERE, 'facts_vector_ids.json')))
            except Exception as ex:
                print('ไม่ใช้เวกเตอร์:', type(ex).__name__, ex, file=sys.stderr); self.emb = None
    @staticmethod
    def _c(X, m): X = X - m; return X / np.linalg.norm(X, axis=-1, keepdims=True)
    def start_entities(self, q, k=3):
        t = norm(q); score = collections.defaultdict(float); why = {}
        for name, aliases in ENTITIES.items():
            hit = [a for a in aliases if a not in QUERY_IGNORE_ALIASES and norm(a) in t]
            if hit: score[name] += 1.0 * self.idf[name] / 2; why[name] = 'คำในคำถามตรง: ' + ', '.join(hit[:2])
        if self.emb is not None:
            qv = self.emb.encode([q], 'query')[0]; qc = (qv - self.mE); qc = qc / np.linalg.norm(qc)
            sims = self.E @ qc
            for i in np.argsort(-sims)[:k]:
                if sims[i] > 0.25:
                    score[self.names[i]] += float(sims[i]); why.setdefault(self.names[i], f'ความหมายใกล้คำถาม ({sims[i]:.2f})')
        top = sorted(score, key=lambda n: -score[n])[:k]
        return [{'entity': n, 'score': round(score[n], 3), 'why': why[n]} for n in top]
    def scope(self, q):
        """ตัดสินว่าคำถามอยู่ในสโคป (หัวข้อการจดทะเบียน) หรือไม่ ใช้การจับคำเฉพาะ ไม่ใช้โมเดล ผลเหมือนกันกับเวอร์ชัน JavaScript"""
        t = norm(q)
        hits = [n for n, al in ENTITIES.items() if any(a not in QUERY_IGNORE_ALIASES and norm(a) in t for a in al)]
        core = [n for n in hits if n in CORE]; peri = [n for n in hits if n not in CORE]
        vat = any(norm(w) in t for w in VAT_MARK)
        other = [w for w in OTHER_TAX if norm(w) in t]
        neg = [w for w in NOT_VAT_REG if norm(w) in t]
        if neg and not vat: return False, 'เป็นการจดทะเบียนอย่างอื่น (' + neg[0] + ') ไม่ใช่ภาษีมูลค่าเพิ่ม'
        if other and not vat and not core: return False, 'คำถามเกี่ยวกับเรื่องอื่น (' + other[0] + ') ไม่ใช่การจดทะเบียนภาษีมูลค่าเพิ่ม'
        filing = [w for w in FILING_TERMS if norm(w) in t]
        anchors = [w for w in SCOPE_ANCHORS if norm(w) in t]
        reg_core = [n for n in core if n not in PENALTY_SHARED]
        if filing and not reg_core and not anchors: return False, 'การยื่นแบบแสดงรายการภาษีและการชำระภาษีรายเดือนอยู่นอกสโคป (ระบบตอบเฉพาะการจดทะเบียน)'
        if core: return True, 'พบหัวข้อการจดทะเบียนในคำถาม: ' + ', '.join(core[:3])
        if anchors: return True, 'พบคำที่เกี่ยวกับการจดทะเบียน: ' + anchors[0]
        if len(peri) >= PERIPHERAL_MIN: return True, 'พบหลายหัวข้อที่เกี่ยวข้อง: ' + ', '.join(peri[:3])
        return False, 'ไม่พบหัวข้อการจดทะเบียนภาษีมูลค่าเพิ่มในคำถาม'
    def ask(self, q, top_facts=12):
        ok, reason = self.scope(q)
        if not ok:
            return {'question': q, 'in_scope': False, 'reason': reason, 'topics': TOPICS, 'start_entities': [], 'reached': [], 'facts': [], 'weak': False}
        r = self._ask(q, top_facts); r['in_scope'] = True; r['reason'] = reason; r['topics'] = TOPICS
        r['weak'] = (not r['facts']) or r['facts'][0]['score'] < WEAK_SCORE
        return r
    def _ask(self, q, top_facts=12):
        starts = self.start_entities(q); hop = {s['entity']: 0 for s in starts}; parent = {}
        frontier = list(hop)
        for h in range(1, self.hops + 1):
            nxt = []
            for e in frontier:
                for nb in self.adj[e]:
                    if nb not in hop: hop[nb] = h; parent[nb] = e; nxt.append(nb)
            frontier = nxt
        sim = {}
        if self.emb is not None:
            qv = self.emb.encode([q], 'query')[0]; qc = (qv - self.mF); qc = qc / np.linalg.norm(qc)
            sims = self.F @ qc; sim = {fid: float(s) for fid, s in zip(self.fid, sims)}
        decay = {0: 1.0, 1: 0.45, 2: 0.2}; scored = []
        for fid, f in self.facts.items():
            es = [e for e in f['entities'] if e in hop]
            if not es: continue
            g = max(self.idf[e] * decay[hop[e]] for e in es)
            s = g + 2.0 * max(sim.get(fid, 0.0), 0.0)
            via = min(es, key=lambda e: hop[e])
            scored.append((s, fid, via))
        scored.sort(reverse=True)
        res = []
        for s, fid, via in scored[:top_facts]:
            f = self.facts[fid]; path = [via]
            while path[0] in parent: path.insert(0, parent[path[0]])
            res.append({'id': fid, 'score': round(s, 3), 'subject': f['subject'], 'relation': f['relation'], 'object': f['object'],
                        'quote': f['quote'], 'source': f['source_label'], 'unit_id': f['unit_id'], 'hop': hop[via], 'path': path,
                        'semantic': round(sim.get(fid, 0.0), 3), 'reviewed': f['reviewed']})
        return {'question': q, 'start_entities': starts, 'reached': [{'entity': e, 'hop': h} for e, h in sorted(hop.items(), key=lambda x: x[1])], 'facts': res}
if __name__ == '__main__':
    G = GraphRAG(); q = ' '.join(sys.argv[1:]) or 'ไม่จดทะเบียนภาษีมูลค่าเพิ่มมีโทษอย่างไร'
    r = G.ask(q); print('คำถาม:', q); print('จุดเริ่มต้น:', [(s['entity'], s['why']) for s in r['start_entities']])
    for f in r['facts'][:8]:
        print(f"  {f['id']} [{f['score']:.2f} hop{f['hop']}] {f['subject'][:40]} | {f['relation'][:24]} | {f['object'][:46]}  ({f['source']})")
