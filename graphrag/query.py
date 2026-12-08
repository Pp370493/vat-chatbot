# -*- coding: utf-8 -*-
"""ตัวค้น GraphRAG: คำถาม -> เอนทิตีเริ่มต้น -> เดินตามเส้นเชื่อม 2 ขั้น -> ข้อเท็จจริงที่เกี่ยวข้อง
ไม่เรียกโมเดลภาษา: คืนข้อเท็จจริง (ประธาน-ความสัมพันธ์-กรรม) พร้อมข้อความอ้างและที่มา เรียงตามความเกี่ยวข้อง
ใช้: from query import GraphRAG; G = GraphRAG(); G.ask('ไม่จดทะเบียนมีโทษอย่างไร')"""
import json, os, sys, math, collections, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'core'))
os.environ.setdefault('VAT_E5_DIR', os.path.join(ROOT, 'models', 'multilingual-e5-small-q8'))
from entities import REFERENCE_ENTITIES, OUT_PHRASES, ENTITIES, CORE, PERIPHERAL_MIN, OTHER_TAX, QUERY_IGNORE_ALIASES, TOPICS, WEAK_SCORE, NOT_VAT_REG, VAT_MARK, SCOPE_ANCHORS, FILING_TERMS, PENALTY_SHARED, DEFINITION_ENTITIES, DEFN_CUES
from verify_facts import norm
from entities import CHANNELS, CHANNEL_NAMES, CHAIN_GENERIC, CHAIN_MIN_LCS, SAME_RULE_SIM, DEDUP_SIM, ANN_MARGIN, CODE_MARGIN, LINK_MIN_SCORE, LINK_FIRST, LINK_CONTAIN_MIN, CHANNEL_ALIAS_ENTITIES, INTENT_MERGE_MARK, INTENT_ON_BASE, COV_ON_BASE, COV_MASK_CHANNEL, COV_MASK_ALIAS, COV_ALIAS_MIN_LEN, COV_SNORM, TERM_BONUS, HYBRID_E5_WEIGHT, COV_STRIP_FILLERS, RETRIEVAL_STRIP_FILLERS, COV_MIN_BIGRAMS, COV_MIN_UNCOVERED, FILLER_LONG, FILLER_SHORT, FILLER_END, UNSUPPORTED_ACTIONS, ACTION_CHECK, COVERAGE_STOP, COVERAGE_MIN, CHAIN_TERM_RATIO, MERGE_SIM, CHAIN_ITEM_ALIASES, INTENT_MARK, INTENT_MIN_CHARS, TAU_SUPPORT, TAU_ADD, BASIS_RATIO, BASIS_GENERIC_ENTITIES, NUM_WORDS, TYPE_UNITS, NAMED_BONUS, NAMED_MIN_LEN, NAMED_GENERIC
import compose as CP
from synonyms import expand_query, snorm
from chains import channel_of_unit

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
        self._init_atoms()
        self.ul = collections.defaultdict(set)
        for e in self.g.get('unit_links', []): self.ul[e['a']].add(e['b']); self.ul[e['b']].add(e['a'])
        self.cedges = self.g.get('chain_edges', []); self.fpara = self.g.get('fact_para', {})
        self.idf = {e: math.log((self.N + 1) / (1 + len(self.by_entity[e]))) + 0.2 for e in self.names}
        self.E = self.F = self.emb = None
        fv, ev = os.path.join(HERE, 'facts_vectors.npy'), os.path.join(HERE, 'entity_vectors.npy')
        if use_vectors and os.path.exists(fv) and os.path.exists(ev):
            try:
                from embedders import OnnxE5
                self.emb = OnnxE5(); self.emb.encode(['ทดสอบ'], 'query'); F = np.load(fv); E = np.load(ev)   # ลองโหลดโมเดลจริงก่อน ถ้าไม่มีโมเดลจะใช้การเทียบคำแทน
                self.mF = F.mean(axis=0); self.mE = E.mean(axis=0)
                self.F = self._c(F, self.mF); self.E = self._c(E, self.mE)
                self.fid = json.load(open(os.path.join(HERE, 'facts_vector_ids.json')))
            except Exception as ex:
                print('ไม่ใช้เวกเตอร์:', type(ex).__name__, ex, file=sys.stderr); self.emb = None
    QUAL = ('เงื่อนไข', 'เอกสาร/แบบ (ระดับชื่อ)', 'ระยะเวลา', 'สถานที่/ช่องทาง', 'ข้อยกเว้น')
    def _init_atoms(self):
        # ชั้น atom: รายละเอียดประกอบข้อเท็จจริง (reviewed=false) กลุ่ม reference ไม่ใช้ตอบ
        self.atoms = {a['id']: a for a in self.g.get('atoms', []) if not a.get('group')}
        self.atoms_by_unit = collections.defaultdict(list)
        for a in self.atoms.values(): self.atoms_by_unit[a['unit_id']].append(a['id'])
        self.qual_of = collections.defaultdict(list)    # atom ข้อกำหนด -> atom ที่ขยายความ (เงื่อนไข/ข้อยกเว้น/เวลา/สถานที่/เอกสาร)
        for e in self.g.get('atom_edges', []):
            if e['a'] in self.atoms and e['b'] in self.atoms: self.qual_of[e['b']].append(e['a'])
        self.facts_by_unit = collections.defaultdict(list)
        for f in self.g['facts']:
            if f.get('group') != 'reference': self.facts_by_unit[f['unit_id']].append(f['id'])
        self.atoms_by_entity = collections.defaultdict(list)
        for a in self.atoms.values():
            for n in a.get('nodes', []): self.atoms_by_entity[n].append(a['id'])
    def _details(self, f):
        """atom ที่ประกอบข้อเท็จจริงนี้: หา atom ที่ตรงกับ quote แล้วขยายตามเส้น condition_of/exception_of/modifies/object_of/part_of"""
        nq = norm(f['quote']); segs = [norm(x) for x in f['quote'].split('…') if norm(x)]
        anchors = [i for i in self.atoms_by_unit.get(f['unit_id'], [])
                   if norm(self.atoms[i]['text']) in nq or any(sg in norm(self.atoms[i]['text']) for sg in segs)]
        keep = {}
        for i in anchors:
            for j in [i] + self.qual_of.get(i, []):
                for k in [j] + self.qual_of.get(j, []):
                    if self.atoms[k]['role'] in self.QUAL: keep[k] = self.atoms[k]
        out = collections.OrderedDict()
        for a in sorted(keep.values(), key=lambda a: a['id']):
            if any(x['text'] == a['text'] for x in out.get(a['role'], [])): continue      # ชื่อเอกสารซ้ำในหน่วยเดียวกันแสดงครั้งเดียว
            out.setdefault(a['role'], []).append({'id': a['id'], 'text': a['text']})
        refs = []
        for i in anchors:
            for r in self.atoms[i].get('refs', []):
                for t in r['targets']:
                    if self.facts_by_unit.get(t) and t != f['unit_id'] and not any(x['unit_id'] == t for x in refs): refs.append({'ref': r['ref'], 'unit_id': t, 'fact_ids': self.facts_by_unit[t][:3]})
        if refs: out['อ้างอิงไปยังหน่วยอื่น'] = refs
        return out
    def _atom_fallback(self, hop, k=5):
        sc = collections.defaultdict(float)
        for e, h in hop.items():
            if h > 1: continue
            for aid in self.atoms_by_entity.get(e, []):
                if self.atoms[aid]['role'] in ('ข้อกำหนด', 'เงื่อนไข', 'ข้อยกเว้น', 'ระยะเวลา'): sc[aid] = max(sc[aid], self.idf[e] * (1.0 if h == 0 else 0.45))
        top = sorted(sc, key=lambda i: (-sc[i], i))[:k]
        return [{'id': i, 'score': round(sc[i], 3), 'role': self.atoms[i]['role'], 'text': self.atoms[i]['text'], 'unit_id': self.atoms[i]['unit_id'], 'reviewed': False} for i in top]
    @staticmethod
    def _bg(t): return {t[i:i + 2] for i in range(len(t) - 1)}
    @staticmethod
    def _dice(a, b): return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0
    @staticmethod
    def _c(X, m): X = X - m; return X / np.linalg.norm(X, axis=-1, keepdims=True)
    def start_entities(self, q, k=3):
        t = norm(q); score = collections.defaultdict(float); why = {}
        tc = t
        for w in sorted(CHANNELS['159'], key=len, reverse=True): tc = tc.replace(norm(w).lower(), '|')      # วลีบอกช่องทางไม่ใช่คำเรียกเรื่องขายออนไลน์
        for name, aliases in ENTITIES.items():
            tt = tc if name in CHANNEL_ALIAS_ENTITIES else t
            hit = [a for a in aliases if a not in QUERY_IGNORE_ALIASES and norm(a) in tt]
            if hit: score[name] += 1.0 * self.idf[name] / 2; why[name] = 'คำในคำถามตรง: ' + ', '.join(hit[:2])
        if self.emb is not None and not HYBRID_E5_WEIGHT:
            qv = self.emb.encode([q], 'query')[0]; qc = (qv - self.mE); qc = qc / np.linalg.norm(qc)
            sims = self.E @ qc
            for i in np.argsort(-sims)[:k]:
                if sims[i] > 0.25:
                    score[self.names[i]] += float(sims[i]); why.setdefault(self.names[i], f'ความหมายใกล้คำถาม ({sims[i]:.2f})')
        if not score and (self.emb is None or HYBRID_E5_WEIGHT):        # ไม่มีคำตรงและไม่มีโมเดล: ใช้ความคล้ายตัวอักษรกับชื่อเอนทิตี (เหมือน standalone_core.js)
            qb = self._bg(t)
            for n in self.names:
                sc = self._dice(qb, self._bg(norm(n + ''.join(ENTITIES[n]))))
                if sc > 0.12: score[n] = sc * 2; why[n] = f'ตัวอักษรใกล้คำถาม ({sc:.2f})'
        top = sorted(score, key=lambda n: -score[n])[:k]
        return [{'entity': n, 'score': round(score[n], 3), 'why': why[n]} for n in top]
    def scope(self, q):
        """ตัดสินว่าคำถามอยู่ในสโคป (หัวข้อการจดทะเบียน) หรือไม่ ใช้การจับคำเฉพาะ ไม่ใช้โมเดล ผลเหมือนกันกับเวอร์ชัน JavaScript"""
        base = []; q = expand_query(q, None, None, base)       # แปลงคำพ้อง/ภาษาพูด/รหัสแบบฟอร์มเป็นคำตามตัวบทก่อนตัดสินสโคป (ผู้เรียกต้องส่งคำถามดิบ)
        t = norm(q); b = norm(base[0])         # b = คำถามของผู้ถามเอง (ก่อนต่อท้ายคำพ้อง) ใช้ดูว่าผู้ถามพูดถึงภาษีมูลค่าเพิ่ม/การจดทะเบียนเอง ไม่ใช่วลีที่ตารางคำพ้องต่อท้าย
        hit_out = [w for w in OUT_PHRASES if norm(w) in t]
        if hit_out: return False, 'เรื่องนี้อยู่นอกสโคป (' + hit_out[0] + ')'
        hits = [n for n, al in ENTITIES.items() if n not in REFERENCE_ENTITIES and any(a not in QUERY_IGNORE_ALIASES and norm(a) in t for a in al)]
        core = [n for n in hits if n in CORE]; peri = [n for n in hits if n not in CORE]
        vat = any(norm(w) in b for w in VAT_MARK)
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
        defn = [n for n in hits if n in DEFINITION_ENTITIES]
        if defn and (vat or any(norm(w) in b for w in DEFN_CUES)): return True, 'พบหัวข้อนิยาม/ข้อยกเว้นตามประมวล: ' + ', '.join(defn[:2])
        if len(peri) >= PERIPHERAL_MIN: return True, 'พบหลายหัวข้อที่เกี่ยวข้อง: ' + ', '.join(peri[:3])
        return False, 'ไม่พบหัวข้อการจดทะเบียนภาษีมูลค่าเพิ่มในคำถาม'
    def ask(self, q, top_facts=12):
        oq = q; q = expand_query(q)
        ok, reason = self.scope(oq)
        if not ok:
            return {'question': q, 'in_scope': False, 'reason': reason, 'topics': TOPICS, 'start_entities': [], 'reached': [], 'facts': [], 'weak': False}
        r = self._ask(q, top_facts); r['in_scope'] = True; r['reason'] = reason; r['topics'] = TOPICS
        r['weak'] = (not r['facts']) or r['facts'][0]['score'] < WEAK_SCORE
        hop = r.pop('_hop', {})
        r['atoms'] = self._atom_fallback(hop) if r['weak'] else []     # ไม่มีข้อเท็จจริงตรง: แสดงตัวบทย่อยที่เกี่ยวข้อง (ไม่สร้างคำตอบเอง)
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
        sim = {}; e5 = {}
        if self.emb is not None:
            qv = self.emb.encode([q], 'query')[0]; qc = (qv - self.mF); qc = qc / np.linalg.norm(qc)
            sims = self.F @ qc; sim = {fid: float(s) for fid, s in zip(self.fid, sims)}
        if self.emb is None or HYBRID_E5_WEIGHT:
            e5 = sim                                          # ไม่มีโมเดล e5 (หรือโหมดผสม): ใช้ความคล้ายตัวอักษร (bigram-Dice) เหมือน standalone_core.js
            qb = self._bg(norm(q))
            sim = {fid: self._dice(qb, self._bg(norm(f['subject'] + f['relation'] + f['object']))) for fid, f in self.facts.items()}
        decay = {0: 1.0, 1: 0.45, 2: 0.2}; scored = []; gq = self._grams(q) if TERM_BONUS else set()
        for fid, f in self.facts.items():
            if f.get('group') == 'reference': continue      # กลุ่มอ้างอิง: อยู่ในกราฟแต่ไม่ใช้ตอบ (นอกสโคป)
            es = [e for e in f['entities'] if e in hop]
            if not es: continue
            g = max(self.idf[e] * decay[hop[e]] for e in es)
            s = g + 2.0 * max(sim.get(fid, 0.0), 0.0) + (HYBRID_E5_WEIGHT * max(e5.get(fid, 0.0), 0.0) if HYBRID_E5_WEIGHT else 0.0) + (TERM_BONUS * self._contain(gq, fid) if TERM_BONUS else 0.0)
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
        details = {}
        for x in res:
            d = self._details(self.facts[x['id']])
            if d: details[x['id']] = d
        return {'question': q, 'start_entities': starts, 'reached': [{'entity': e, 'hop': h} for e, h in sorted(hop.items(), key=lambda x: x[1])], 'facts': res, 'details': details, '_hop': hop}
    # ---------------------------------------------------------------- ตอบแบบไล่ประเด็น: สโคป -> ช่องทาง -> ข้อของประกาศ -> ข้ามมาตราในประมวล -> ประกอบคำตอบ
    @staticmethod
    def channel_of(q):
        t = norm(q).lower()
        return next((c for c, ws in CHANNELS.items() if any(norm(w).lower() in t for w in ws)), None)
    @staticmethod
    def channels_of(q):
        """ทุกช่องทางที่คำถามเอ่ยถึง (เรียงตาม CHANNELS) — ถ้า >= 2 ถือเป็นคำถามเปรียบเทียบ"""
        t = norm(q).lower()
        return [c for c, ws in CHANNELS.items() if any(norm(w).lower() in t for w in ws)]
    def _answer_compare(self, q, chs):
        pkg = {'question': q, 'status': 'ok', 'channel': None, 'channel_name': ' เทียบกับ '.join(CHANNEL_NAMES[c] for c in chs), 'mode': 'compare', 'steps': [], 'citations': [], 'notes': [], 'options': [], 'trace': ['② ช่องทาง: คำถามเอ่ยหลายช่องทาง → แสดงเปรียบเทียบแยกตามช่องทาง: ' + ', '.join(chs)]}
        subs = [self.answer(q, c) for c in chs]
        for c, sub in zip(chs, subs):
            pkg['trace'] += ['— ช่องทาง ' + c + ' —'] + sub['trace'][1:]
            if sub['status'] != 'ok': pkg['notes'].append(f'ช่องทาง {c}: ' + ('ข้อมูลไม่พอ ส่งผู้เชี่ยวชาญ' if sub['status'] == 'needs_expert' else 'ตอบไม่ได้'))
            for st in sub['steps']:
                pkg['steps'].append({'title': f"[ช่องทาง {c}] " + st['title'], 'facts': st['facts']})
                for f in st['facts']:
                    for ct in [f['cite']] + [a['cite'] for a in f.get('also', [])]:
                        if all(x['label'] != ct['label'] for x in pkg['citations']): pkg['citations'].append(ct)
        if not pkg['steps']: pkg['status'] = 'needs_expert'; pkg['review'] = {'coverage': 0.0, 'nearest': []}
        pkg['text'] = CP.compose_answer(pkg); return pkg
    @staticmethod
    def _strip(s):
        t = norm(s)
        for w in sorted(CHAIN_GENERIC, key=len, reverse=True): t = t.replace(norm(w), '')
        return t
    @staticmethod
    def _lcs(a, b):
        best = 0; prev = [0] * (len(b) + 1)
        for i in range(1, len(a) + 1):
            cur = [0] * (len(b) + 1)
            for j in range(1, len(b) + 1):
                if a[i - 1] == b[j - 1]: cur[j] = prev[j - 1] + 1; best = max(best, cur[j])
            prev = cur
        return best
    def _chain_alias_ln(self, q, item):
        """คำเรียกข้อย่อยที่ผู้ถามใช้ (CHAIN_ITEM_ALIASES) ปรากฏในคำถาม -> คืนความยาวคำนั้น (ใช้เป็นคะแนนจับประเภทกิจการ)"""
        t = norm(q); return max([len(norm(a)) for a in CHAIN_ITEM_ALIASES.get(item, []) if norm(a) in t] or [0])
    def _chain_ln(self, qs, obj):
        """ความยาวคำที่ตรงกันของคำถามกับ "คำเรียกประเภทกิจการ" (ส่วนหน้าของ object ก่อน 'ที่/ไม่ว่า/(/ทั้ง' แยกเป็นคำย่อยตามช่องว่าง) ต้องตรงทั้งคำย่อยจึงนับ"""
        head = re.split(r'ที่|ไม่ว่า|\(|ทั้ง', obj)[0]; best = 0
        for term in head.split():
            t = self._strip(term)
            if len(t) < 4: continue
            ln = self._lcs(qs, t)
            if ln >= max(CHAIN_MIN_LCS, math.ceil(CHAIN_TERM_RATIO * len(t))): best = max(best, ln)
        return best
    @staticmethod
    def strip_fillers(t):
        """ตัดคำถามภาษาพูด/คำลงท้ายที่ไม่ใช่คำสำคัญ (ใช้กับค่าครอบคลุมเท่านั้น)"""
        for w in sorted(FILLER_LONG, key=len, reverse=True): t = t.replace(w, ' ')
        t = re.sub('(?:' + '|'.join(FILLER_END) + r')(?=[\s?!.,]*$)', ' ', t)
        return re.sub('(?<![ก-๙])(?:' + '|'.join(sorted(FILLER_SHORT, key=len, reverse=True)) + ')(?![ก-๙])', ' ', t)
    def _coverage(self, q, facts, known=(), ok_words=()):
        """สัดส่วนคู่อักษรของคำถามที่พบในข้อเท็จจริง; known = คำที่กลบทิ้ง (ไม่นับ); ok_words = คำที่นับว่าครอบคลุมแล้ว (นับทั้งตัวตั้งและตัวหาร ไม่ใช่กลบทิ้ง)"""
        t = snorm(q) if (known or ok_words or COV_SNORM) else norm(q)
        for w in sorted(known, key=len, reverse=True): t = t.replace(snorm(w), '|')       # คำเรียกที่ผูกกับข้อย่อยตัวบทแล้ว (CHAIN_ITEM_ALIASES) ถือว่าครอบคลุม
        for w in sorted(COVERAGE_STOP, key=len, reverse=True): t = t.replace(norm(w), '|')
        bg = {seg[i:i + 2] for seg in t.split('|') for i in range(len(seg) - 1)}
        self._unc = 0
        if len(bg) < COV_MIN_BIGRAMS: return 1.0
        okb = set()
        for w in ok_words:
            n = snorm(w)
            if n and n in t: okb |= {n[i:i + 2] for i in range(len(n) - 1)}
        txt = norm(' '.join(f['subject'] + f['relation'] + f['object'] + f['quote'] for f in facts))
        self._unc = sum(1 for b in bg if b not in txt and b not in okb)           # จำนวนคู่อักษรสำคัญที่ไม่พบ (ใช้กับ COV_MIN_UNCOVERED)
        return sum(1 for b in bg if b in txt or b in okb) / len(bg)
    # ---------------------------------------------------------------- แยกประเด็นย่อยของคำถามและตรวจว่ามีคำตอบครบทุกประเด็น
    def _cov_extra(self, qbase, facts_used):
        """คำของผู้ถามที่ไม่ต้องนับเป็นคำสำคัญที่ขาด: คำบอกช่องทาง และคำเรียก (alias) ของเอนทิตีที่ข้อเท็จจริงที่ใช้ตอบผูกอยู่"""
        out = []
        if COV_MASK_CHANNEL: out += [w for c in sorted(CHANNELS) for w in CHANNELS[c]]
        if COV_MASK_ALIAS:
            tb = norm(qbase); ents = sorted({e for f in facts_used for e in self.facts[f['id']]['entities']})
            for e in ents:
                for a in ENTITIES.get(e, []):
                    if a not in QUERY_IGNORE_ALIASES and len(norm(a)) >= COV_ALIAS_MIN_LEN and norm(a) in tb: out.append(a)
        return out
    def _intents(self, q):
        out = []; last = 0
        for m in re.finditer(INTENT_MARK, q):
            out.append(q[last:m.end()]); last = m.end()
        if last < len(q) and q[last:].strip():
            if out: out[-1] += q[last:]
            else: out.append(q)
        mg = []
        for x in out:                                  # ชิ้นที่มีแต่คำบ่งชี้ (เช่น "หรือไม่" ที่ตามหลัง "เมื่อใด") ไม่ใช่ประเด็นใหม่ ควบเข้าชิ้นก่อนหน้า
            if INTENT_MERGE_MARK and mg and not norm(re.sub(INTENT_MARK, '', x)): mg[-1] += x
            else: mg.append(x)
        out = mg
        segs = []; carry = ''
        for x in out:                                  # ประเด็นที่สั้นเกินไป (เช่น "ใคร" ต้นประโยค) ควบเข้ากับประเด็นถัดไป
            carry += x
            if len(norm(carry)) >= INTENT_MIN_CHARS: segs.append(carry.strip()); carry = ''
        if carry.strip():
            if segs: segs[-1] += carry
            else: segs.append(carry.strip())
        return segs or [q]
    @staticmethod
    def _grams(s, known=()):
        t = snorm(s) if known else norm(s)
        for w in sorted(known, key=len, reverse=True): t = t.replace(snorm(w), '|')          # คำพ้อง/ภาษาพูดที่แปลงเป็นคำตามตัวบทแล้ว ไม่นับเป็นคำสำคัญที่ขาด
        for w in sorted(COVERAGE_STOP, key=len, reverse=True): t = t.replace(norm(w), '|')
        return {x[i:i + 2] for x in t.split('|') for i in range(len(x) - 1)}
    def _ftxt(self, fid):
        c = self.__dict__.setdefault('_ftxt_c', {})
        if fid not in c: f = self.facts[fid]; c[fid] = norm(f['subject'] + f['relation'] + f['object'] + f['quote'])
        return c[fid]
    def _w(self, b):
        c = self.__dict__.setdefault('_w_c', {})
        if b not in c: c[b] = math.log((self.N + 1) / (1 + sum(1 for i in self.facts if b in self._ftxt(i))))     # คู่อักษรที่หายากในข้อเท็จจริงมีน้ำหนักมาก (idf)
        return c[b]
    def _contain(self, gs, fid, named=()):
        den = sum(self._w(b) for b in sorted(gs))
        base = (sum(self._w(b) for b in sorted(gs) if b in self._ftxt(fid)) / den) if den else 1.0
        return base + NAMED_BONUS * sum(1 for w in named if w in self._ftxt(fid))      # คำเรียกเฉพาะ (alias ของเอนทิตี) ที่ปรากฏทั้งในประเด็นและในข้อเท็จจริง
    def _named(self, sg):
        t = norm(sg); out = set()
        for al in ENTITIES.values():
            for a in al:
                n = norm(a)
                if len(n) >= NAMED_MIN_LEN and a not in QUERY_IGNORE_ALIASES and n in t and n not in NAMED_GENERIC: out.add(n)
        return sorted(out)
    def _type_ok(self, q, fids):
        """ชนิดคำตอบที่คำถามต้องการ (กี่วัน/กี่เดือน/เท่าใด) ต้องมีตัวเลข+หน่วยนั้นในข้อเท็จจริงที่ใช้ตอบ"""
        txt = ''.join(self._ftxt(i) for i in fids); t = norm(q)
        num = '(?:[0-9]+|' + '|'.join(norm(w) for w in NUM_WORDS) + ')+'
        for m in re.finditer('กี่([ก-๙]+)', t):
            rest = m.group(1); unit = next((u for u in TYPE_UNITS if rest.startswith(norm(u))), None)
            if unit and not re.search(num + re.escape(norm(unit)), txt): return False
        if re.search('เท่าใด|เท่าไร', t) and not re.search(num + '(?:บาท|ร้อยละ|วัน|เดือน|ปี)', txt): return False
        return True
    def _sig(self, fid):
        f = self.facts[fid]; return self._bg(norm(f['subject'] + f['relation'] + f['object']))
    def _same_rule(self, ids):
        """ข้อเท็จจริงอันดับ 1 ของทุกช่องทางคล้ายกันพอที่จะตอบรวมโดยไม่ถามช่องทาง"""
        return all(self._dice(self._sig(a), self._sig(b)) >= SAME_RULE_SIM for i, a in enumerate(ids) for b in ids[i + 1:])
    def _dedupe(self, ids):
        out = []
        for f in ids:
            if all(self._dice(self._sig(f), self._sig(g)) < DEDUP_SIM for g in out): out.append(f)
        return out
    def _msim(self, a, b):
        fa, fb = self.facts[a], self.facts[b]
        return max(self._dice(self._sig(a), self._sig(b)), self._dice(self._bg(norm(fa['quote'])), self._bg(norm(fb['quote']))))
    def _merge(self, ids):
        """รวมข้อเท็จจริงของประกาศต่างฉบับ (คนละช่องทาง) ที่ข้อความคล้ายกัน (Dice >= SAME_RULE_SIM กับตัวแทนกลุ่ม) เป็นกลุ่มเดียว
        ตัวแทน = รายการแรกใน ids (เรียงคะแนนมาแล้ว) ; ห้ามรวมสองรายการจากประกาศฉบับเดียวกัน ; คืน (ตัวแทน, {ตัวแทน: [id ที่รวม]})"""
        reps = []; also = {}; used = set()
        for f in ids:
            if f in used: continue
            used.add(f); reps.append(f); also[f] = []; chans = {channel_of_unit(self.facts[f]['unit_id'])}
            for g in ids:
                if g in used: continue
                cg = channel_of_unit(self.facts[g]['unit_id'])
                if cg == 'RC' or cg in chans or 'RC' in chans: continue
                if self._msim(f, g) >= MERGE_SIM: used.add(g); also[f].append(g); chans.add(cg)
        return reps, also
    def _entry(self, fid, score, sub='', also=()):
        f = self.facts[fid]
        e = {'id': fid, 'subject': f['subject'], 'relation': f['relation'], 'object': f['object'], 'quote': f['quote'], 'source': f['source_label'],
             'unit_id': f['unit_id'], 'score': score, 'cite': CP.cite(f['source_label'], self.fpara.get(fid, ''), sub)}
        if also: e['also'] = [{'id': g, 'cite': CP.cite(self.facts[g]['source_label'], self.fpara.get(g, ''))} for g in also]
        return e
    def answer(self, q, channel=None):
        """คืน answer_package: status = ok | out_of_scope | needs_channel | needs_expert | not_found (+ steps, citations, text, trace)
        trace = ขั้นตอนที่ระบบไล่ (สำหรับแสดงให้ผู้ตรวจดูการเชื่อมโยง; ฝั่ง JS ยังไม่มี trace)"""
        pkg = {'question': q, 'status': 'ok', 'channel': None, 'channel_name': '', 'mode': '', 'steps': [], 'citations': [], 'notes': [], 'options': [], 'trace': []}
        T = pkg['trace']
        oq = q; syn = []; ksyn = []; qb = []; q = expand_query(q, syn, ksyn, qb); qbase = qb[0]; qb = qbase if INTENT_ON_BASE else q       # คำพ้อง/ตัวสะกดผิด/รหัสแบบฟอร์ม -> คำตามตัวบท (ต่อท้ายคำถาม) ใช้กับทุกขั้นถัดไป; คำถามเดิมเก็บใน pkg['question']
        if syn: T.append('⓪ ปรับคำถามด้วยตารางคำพ้อง: ' + '; '.join(syn))
        ok, reason = self.scope(oq)
        if not ok:
            T.append('① สโคป: นอกขอบเขต — ' + reason)
            pkg.update(status='out_of_scope', reason=reason, topics=TOPICS); pkg['text'] = CP.compose_answer(pkg); return pkg
        T.append('① สโคป: อยู่ในขอบเขตการจดทะเบียนภาษีมูลค่าเพิ่ม — ' + reason)
        if not channel and len(self.channels_of(q)) >= 2: return self._answer_compare(q, self.channels_of(q))
        ch = channel or self.channel_of(q)
        if ch: pkg['channel'] = ch; pkg['channel_name'] = CHANNEL_NAMES[ch]
        T.append('② ช่องทาง: ' + (CHANNEL_NAMES[ch] if ch else 'ผู้ถามไม่ระบุ'))
        res = self._ask(self.strip_fillers(q) if RETRIEVAL_STRIP_FILLERS else q, top_facts=100000)
        T.append('   เอนทิตีเริ่มต้น: ' + ', '.join(x['entity'] for x in res['start_entities']))
        score = {f['id']: f['score'] for f in res['facts']}
        ANN = lambda fid: self.facts[fid]['unit_id'].startswith('VAT')
        lab = lambda fid: self.facts[fid]['source_label']
        steps = []; need = None; cands = []; known = []
        # ---- สายเหตุผล: ประเภทกิจการ -> สิทธิ/เงื่อนไขในประมวล -> วิธีปฏิบัติและเวลา
        qs = self._strip(q); best = None
        for e in self.cedges:
            if e['type'] != 'เป็นกรณีของ' or e['a'] not in score or e['b'] not in score: continue
            ln = max(self._chain_ln(qs, self.facts[e['a']]['object']), self._chain_alias_ln(q, e.get('item', '')))
            key = (ln, score[e['a']], score[e['b']])
            if ln >= CHAIN_MIN_LCS and (best is None or key > best[0]): best = (key, e)
        if best:
            e = best[1]; A, B = e['a'], e['b']; pkg['mode'] = 'chain'; known = [a for a in CHAIN_ITEM_ALIASES.get(e.get('item', ''), []) if norm(a) in norm(q)]
            T.append(f"③ ประเภทกิจการ: {self.facts[A]['object']} ({A}, {lab(A)} {e['cite']}) ตรงคำในคำถาม {best[0][0]} ตัวอักษร")
            T.append(f"④ เชื่อมข้ามมาตรา: {A} —เป็นกรณีของ[{e['basis']}]→ {B} ({lab(B)})")
            steps.append({'title': 'จัดประเภทกิจการ', 'facts': [self._entry(A, score[A], e['cite'])]})
            steps.append({'title': 'สิทธิ/เงื่อนไขตามประมวลรัษฎากร', 'facts': [self._entry(B, score[B])]})
            Cs = [x for x in self.cedges if x['type'] == 'กำหนดวิธีและเวลา' and x['a'] == B and x['b'] in score]
            Cids = [x['b'] for x in Cs]; basis = {x['b']: x['basis'] for x in Cs}
            ann = sorted([c for c in Cids if ANN(c)], key=lambda c: (-score[c], c)); rc = sorted([c for c in Cids if not ANN(c)], key=lambda c: (-score[c], c))
            byc = {}
            for c in ann: byc.setdefault(channel_of_unit(self.facts[c]['unit_id']), c)
            joint = not ch and len(byc) >= 2 and self._same_rule([byc[c] for c in sorted(byc)]); also_m = {}
            if not ch and len(byc) >= 2 and not joint: need = sorted(byc); T.append('⑤ ช่องทางต่างกัน ข้อความประกาศแต่ละช่องทางไม่ใกล้เคียงกัน → ถามกลับ')
            else:
                pick = []
                if joint:
                    order = sorted((byc[c] for c in byc), key=lambda c: (-score[c], c)); reps, also_m = self._merge(order); pick += reps
                    pkg['notes'].append('ประกาศแต่ละช่องทางที่เกี่ยวข้องมีข้อความใกล้เคียงกัน จึงตอบรวมครั้งเดียวและอ้างอิงทุกประกาศ ระบุช่องทางหากต้องการเฉพาะช่องทางเดียว')
                    T.append('⑤ ประกาศทุกช่องทางที่เกี่ยวข้องข้อความใกล้เคียงกัน → ตอบรอบเดียว อ้างอิง ' + ', '.join(lab(c) for c in order))
                elif ch and ch in byc: pick.append(byc[ch])
                elif not ch and byc: pick.append(next(iter(byc.values())))
                if ch and ch not in byc: pkg['notes'].append('ไม่พบข้อกำหนดเฉพาะของช่องทางนี้ในประกาศสำหรับเรื่องนี้ จึงใช้ตามประมวลรัษฎากร'); T.append('⑤ ประกาศช่องทางนี้ไม่มีข้อเฉพาะ → ใช้ตามประมวล')
                pick += rc[:1]
                for c in pick: T.append(f"⑤ {B} —กำหนดวิธีและเวลา[{basis[c]}]→ {c} ({lab(c)})")
                if pick: steps.append({'title': 'วิธีปฏิบัติและกำหนดเวลา', 'facts': [self._entry(c, score[c], '', also_m.get(c, ())) for c in pick]})
        else:
            annf = sorted([f for f in score if ANN(f) and score[f] >= WEAK_SCORE], key=lambda f: (-score[f], f))
            rcall = sorted([f for f in score if not ANN(f) and score[f] >= WEAK_SCORE], key=lambda f: (-score[f], f))
            chs = sorted({channel_of_unit(self.facts[f]['unit_id']) for f in annf[:5]})
            topc = {}
            for f in annf: topc.setdefault(channel_of_unit(self.facts[f]['unit_id']), f)
            code_first = bool(annf) and not ch and bool(rcall) and score[rcall[0]] >= score[annf[0]] + CODE_MARGIN
            joint = bool(annf) and not ch and len(chs) >= 2 and not code_first and self._same_rule([topc[c] for c in chs])
            if code_first:
                T.append(f"③ ประมวลตอบตรงกว่าประกาศ (คะแนน {score[rcall[0]]:.2f} ≥ {score[annf[0]]:.2f}) → ตอบจากประมวลโดยไม่ต้องถามช่องทาง")
                pkg['mode'] = 'code'; steps.append({'title': 'ตรวจจากประมวลรัษฎากร (ตอบตรงกว่าประกาศ)', 'facts': [self._entry(x, score[x]) for x in rcall[:3]]})
            elif annf and not ch and len(chs) >= 2 and not joint:
                need = chs; pkg['mode'] = 'announcement'; cands = [self._entry(f, score[f]) for f in annf[:3]]; T.append('③ ประกาศหลายช่องทางที่เกี่ยวข้องมีข้อความต่างกัน → ถามช่องทางกลับ')
            else:
                also_m = {}
                if joint:
                    order = sorted([topc[c] for c in chs], key=lambda f: (-score[f], f))
                    lst = [f for f in annf if score[f] >= score[annf[0]] - ANN_MARGIN]; reps, also_m = self._merge(lst); use = self._dedupe(reps)[:3]
                    pkg['notes'].append('ประกาศแต่ละช่องทางที่เกี่ยวข้องมีข้อความใกล้เคียงกัน จึงตอบรวมครั้งเดียวและอ้างอิงทุกประกาศ ระบุช่องทางหากต้องการเฉพาะช่องทางเดียว')
                    T.append('③ ประกาศทุกช่องทางที่เกี่ยวข้องข้อความใกล้เคียงกัน → ตอบรอบเดียว อ้างอิง ' + ', '.join(lab(f) for f in order))
                else:
                    lst = [f for f in annf if not ch or channel_of_unit(self.facts[f]['unit_id']) == ch]
                    lst = [f for f in lst if score[f] >= score[lst[0]] - ANN_MARGIN] if lst else []
                    reps, also_m = self._merge(lst); use = self._dedupe(reps)[:3]
                if use:
                    pkg['mode'] = 'announcement'
                    T.append('③ ข้อของประกาศที่เกี่ยวข้อง: ' + '; '.join(f"{f} ({lab(f)}, {score[f]:.2f})" for f in use))
                    use0 = list(use); ints0 = self._intents(qb)
                    if len(ints0) >= 2:                        # ประเด็นย่อยที่ข้อของประกาศที่เลือกยังไม่ครอบคลุม: เพิ่มข้อของประกาศ (ช่องทางเดียวกัน) ก่อนไล่ไปประมวล
                        for sg in ints0:
                            gs = self._grams(sg, ksyn); nm = self._named(sg)
                            if not gs or max([self._contain(gs, i, nm) for i in use] or [0]) >= TAU_SUPPORT: continue
                            c2 = [f for f in annf if f not in use and (not ch or channel_of_unit(self.facts[f]['unit_id']) == ch)]
                            b2 = max(c2, key=lambda f: (self._contain(gs, f, nm), score[f], f), default=None)
                            if b2 and self._contain(gs, b2, nm) >= TAU_ADD:
                                use = use + [b2]
                                if self._contain(gs, b2, nm) >= TAU_SUPPORT: use0.append(b2)          # ข้อที่ตรงประเด็นมาก นับเป็นหลักฐานของคำตอบ (ไม่ถือเป็นการเพิ่มเพื่อดันค่าครอบคลุม)
                                T.append(f"③ ประเด็นย่อย \"{sg[:40]}\" ยังไม่มีข้อประกาศรองรับ → เพิ่ม {b2} ({lab(b2)})")
                    steps.append({'title': 'ข้อของประกาศที่เกี่ยวข้อง', 'facts': [self._entry(f, score[f], '', also_m.get(f, ())) for f in use], 'core_ids': use0})
                    seen = set(); rc = []; via = {}; gq = self._grams(q, ksyn) if LINK_CONTAIN_MIN >= 0 else set()
                    for f in use:
                        for u in sorted(self.ul.get(self.facts[f]['unit_id'], ())):
                            if u.startswith('RC_') and u not in seen:
                                seen.add(u)
                                for x in self.facts_by_unit.get(u, []):
                                    if score.get(x, 0) < LINK_MIN_SCORE and LINK_CONTAIN_MIN >= 0 and gq and self._contain(gq, x) >= LINK_CONTAIN_MIN: score[x] = LINK_MIN_SCORE       # ข้อที่ประกาศอ้างถึงแต่ค้นด้วยเอนทิตีไม่เจอ แต่คำถามครอบคลุมพอ
                                    if score.get(x, 0) >= LINK_MIN_SCORE: rc.append(x); via[x] = f"{self.facts[f]['unit_id']} อ้าง/เชื่อมถึง {u}"
                    top_ann = score[use[0]]
                    direct = sorted([x for x in score if not ANN(x) and score[x] >= max(WEAK_SCORE, top_ann)], key=lambda x: (-score[x], x))
                    ents = {e for f in use for e in self.facts[f]['entities'] if e not in BASIS_GENERIC_ENTITIES}
                    basis = sorted([x for x in score if not ANN(x) and score[x] >= max(WEAK_SCORE, BASIS_RATIO * top_ann) and ents & set(self.facts[x]['entities'])], key=lambda x: (-score[x], x))
                    lk = sorted(set(rc), key=lambda x: (-score[x], x)); rc0 = (direct[:2] + [x for x in lk if x not in direct[:2]][:2])[:2]; rc = []
                    for x in (direct[:2] + lk[:2] + basis[:2] if LINK_FIRST else direct[:2] + basis[:2] + lk[:2]):
                        if x not in rc: rc.append(x)
                    rc = rc[:4]
                    if rc:
                        for x in rc: T.append(f"④ ตรวจประมวล: {x} ({lab(x)}) " + ('ประมวลตอบตรงกว่าประกาศ' if x in direct else ('ฐานกฎหมายร่วมเอนทิตีกับข้อประกาศที่เลือก' if x in basis else '← ' + via.get(x, ''))))
                        steps.append({'title': 'ตรวจประมวลรัษฎากรตามมาตราที่ประกาศอ้าง', 'facts': [self._entry(x, score[x]) for x in rc], 'core_ids': rc0})
                    else: T.append('④ ประกาศตอบครบ ไม่ต้องไปตรวจประมวลเพิ่ม (ไม่พบมาตราที่เชื่อมและตอบได้)')
                else:
                    if ch and annf: pkg['notes'].append('ไม่พบข้อของประกาศช่องทางนี้ที่ตอบเรื่องนี้ ตรวจจากประมวลรัษฎากรแทน')
                    rcf = rcall[:3]
                    if rcf:
                        pkg['mode'] = 'code'; T.append('③ ไม่พบข้อของประกาศที่ตอบ → ตรวจประมวลโดยตรง: ' + '; '.join(f"{x} ({lab(x)})" for x in rcf))
                        steps.append({'title': 'ไม่พบในประกาศ ตรวจจากประมวลรัษฎากร', 'facts': [self._entry(x, score[x]) for x in rcf]})
                    else: T.append('③ ไม่พบข้อเท็จจริงทั้งในประกาศและประมวลที่ตอบเรื่องนี้ได้')
        # ---- ไล่ต่อชั้นที่ 3: ประมวลที่ใช้ตอบ อ้าง/เชื่อมไปมาตราอื่นที่เกี่ยวข้อง (ตาม unit_links) เฉพาะมาตราในสโคปที่มีข้อเท็จจริงและคะแนนผ่านเกณฑ์
        if pkg['mode'] in ('announcement', 'code') and steps and steps[-1]['title'].startswith(('ตรวจประมวล', 'ตรวจจากประมวล', 'ไม่พบในประกาศ')):
            shown = {f['id'] for st in steps for f in st['facts']}; shown_u = {self.facts[i]['unit_id'] for i in shown}
            nxt = []; via3 = {}
            for f in steps[-1]['facts']:
                for u in sorted(self.ul.get(f['unit_id'], ())):
                    if u.startswith('RC_') and u not in shown_u:
                        for x in self.facts_by_unit.get(u, []):
                            if x not in shown and score.get(x, 0) >= WEAK_SCORE and x not in via3: nxt.append(x); via3[x] = f"{f['unit_id']} อ้าง/เชื่อมถึง {u}"
            nxt = sorted(set(nxt), key=lambda x: (-score[x], x))[:2]
            if nxt:
                for x in nxt: T.append(f"⑤ ไล่ต่อชั้นที่ 3: {x} ({lab(x)}) ← {via3[x]}")
                steps.append({'title': 'ตามมาตราที่อ้างต่อ (ชั้นที่ 3)', 'facts': [self._entry(x, score[x]) for x in nxt], 'core': False})
        # ---- ประเด็นย่อยที่ยังไม่มีข้อเท็จจริงรองรับ: เพิ่มข้อเท็จจริงที่ครอบคลุมคำสำคัญของประเด็นนั้นมากที่สุด (เฉพาะช่องทางที่ระบุ/ประมวล)
        ints = self._intents(qb)
        if steps and len(ints) >= 2 and pkg['mode'] in ('announcement', 'code', 'chain'):
            have = [f['id'] for st in steps for f in st['facts']]; extra = []
            for sg in ints:
                gs = self._grams(sg, ksyn); nm = self._named(sg)
                if not gs or max([self._contain(gs, i, nm) for i in have + extra] or [0]) >= TAU_SUPPORT: continue
                cands2 = [f for f in score if f not in have and f not in extra and (not ANN(f) or not ch or channel_of_unit(self.facts[f]['unit_id']) == ch)]
                best2 = max(cands2, key=lambda f: (self._contain(gs, f, nm), score[f], f), default=None)
                if best2 and self._contain(gs, best2, nm) >= TAU_ADD:
                    extra.append(best2); T.append(f"⑤ ประเด็นย่อย \"{sg[:40]}\" ยังไม่มีข้อเท็จจริงรองรับ → เพิ่ม {best2} ({lab(best2)})")
            if extra: steps.append({'title': 'ประเด็นอื่นในคำถาม', 'facts': [self._entry(f, score[f]) for f in extra], 'core': False})
        pkg['steps'] = steps
        for stp in steps:
            for f in stp['facts']:
                for ct in [f['cite']] + [a['cite'] for a in f.get('also', [])]:
                    if all(c['label'] != ct['label'] for c in pkg['citations']): pkg['citations'].append(ct)
        facts_used = [f for st in steps if st.get('core', True) for f in st['facts'] if f['id'] in st.get('core_ids', [f['id']])] or cands     # ไม่นับข้อเท็จจริงที่เพิ่มตามประเด็นย่อย/ชั้นที่ 3 (กันดันค่าครอบคลุมให้สูงเกินจริง)     # ยังไม่มี steps (กำลังจะถามช่องทาง) ใช้ข้อเท็จจริงผู้สมัคร
        cq = qbase if COV_ON_BASE else q
        if COV_STRIP_FILLERS: cq = self.strip_fillers(cq)
        cmask = known + ksyn; cok = self._cov_extra(qbase, facts_used) if facts_used else []
        low = bool(facts_used) and ((self._coverage(cq, facts_used, cmask, cok) < COVERAGE_MIN and self._unc >= COV_MIN_UNCOVERED) or not self._type_ok(q, [f['id'] for f in facts_used]))
        act_missing = []
        if ACTION_CHECK and facts_used:
            tq = norm(qbase); ftx = ''.join(self._ftxt(f['id']) for f in facts_used)
            act_missing = [a for a in UNSUPPORTED_ACTIONS if norm(a) in tq and norm(a) not in ftx]
            if act_missing: low = True; T.append('⑥ การกระทำที่ถามถึง (' + ', '.join(act_missing) + ') ไม่มีข้อเท็จจริงรองรับในฐานข้อมูล → ส่งผู้เชี่ยวชาญ')
        if need and not low:
            pkg['status'] = 'needs_channel'; pkg['options'] = [{'channel': c, 'name': CHANNEL_NAMES[c]} for c in need]
        elif low or not steps:
            cov = self._coverage(cq, facts_used, cmask, cok) if facts_used else 0.0
            near = [self._entry(f, score[f]) for f in sorted(score, key=lambda f: (-score[f], f))[:3]] if not facts_used else facts_used[:3]
            T.append(f"⑥ ข้อมูลไม่พอ: คำสำคัญของคำถามพบในข้อเท็จจริงที่ใช้เพียง {cov:.0%} (เกณฑ์ {COVERAGE_MIN:.0%}) → ส่งผู้เชี่ยวชาญ" if facts_used else '⑥ ไม่พบข้อเท็จจริงที่ตอบได้ → ส่งผู้เชี่ยวชาญ')
            pkg.update(status='needs_expert', steps=[], citations=[], review={'coverage': round(cov, 2), 'nearest': near}, notes=[])
        pkg['text'] = CP.compose_answer(pkg)
        return pkg

if __name__ == '__main__':
    G = GraphRAG(); q = ' '.join(sys.argv[1:]) or 'จดทะเบียนล่วงหน้าก่อนเริ่มกิจการได้กี่เดือน'
    r = G.ask(q); print('คำถาม:', q); print('จุดเริ่มต้น:', [(s['entity'], s['why']) for s in r['start_entities']])
    for f in r['facts'][:8]:
        print(f"  {f['id']} [{f['score']:.2f} hop{f['hop']}] {f['subject'][:40]} | {f['relation'][:24]} | {f['object'][:46]}  ({f['source']})")
