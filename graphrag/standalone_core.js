// ตัวค้น GraphRAG ที่ทำงานในเบราว์เซอร์ (ไม่ใช้โมเดล): จับคำเรียกของเอนทิตีในคำถาม -> เดิน 2 ขั้น -> ข้อเท็จจริง
function GraphRAGCore(D) {
  const TD = '๐๑๒๓๔๕๖๗๘๙';
  function norm(s) {
    s = String(s).normalize('NFC').replace(/[๐-๙]/g, c => String(TD.indexOf(c))).replace(/ํา/g, 'ำ');
    return s.replace(/[\s​ ]+/g, '');
  }
  const SC = D.scope, CORE = new Set(SC.core), IGN = new Set(SC.ignore_aliases);
  const names = Object.keys(D.entities), N = D.facts.length;
  const adj = {}, byEntity = {};
  names.forEach(n => { adj[n] = new Set(); byEntity[n] = []; });
  D.edges.forEach(e => { adj[e.a].add(e.b); adj[e.b].add(e.a); });
  D.facts.forEach(f => f.entities.forEach(e => byEntity[e].push(f.id)));
  const idf = {}; names.forEach(n => { idf[n] = Math.log((N + 1) / (1 + byEntity[n].length)) + 0.2; });
  const factById = {}; D.facts.forEach(f => { factById[f.id] = f; f._n = norm(f.subject + f.relation + f.object); });
  function bigrams(s) { const g = new Set(); for (let i = 0; i + 1 < s.length; i++) g.add(s.slice(i, i + 2)); return g; }
  function dice(a, b) { if (!a.size || !b.size) return 0; let c = 0; a.forEach(x => { if (b.has(x)) c++; }); return 2 * c / (a.size + b.size); }
  function startEntities(q, k = 3) {
    const t = norm(q), score = {}, why = {};
    names.forEach(n => {
      const hit = D.entities[n].filter(a => !IGN.has(a) && t.includes(norm(a)));
      if (hit.length) { score[n] = idf[n] / 2; why[n] = 'คำในคำถามตรง: ' + hit.slice(0, 2).join(', '); }
    });
    if (!Object.keys(score).length) {           // ไม่เจอคำตรง: ใช้ความคล้ายของตัวอักษรกับชื่อเอนทิตี
      const qb = bigrams(t);
      names.forEach(n => { const s = dice(qb, bigrams(norm(n + D.entities[n].join('')))); if (s > 0.12) { score[n] = s * 2; why[n] = 'ตัวอักษรใกล้คำถาม (' + s.toFixed(2) + ')'; } });
    }
    return Object.keys(score).sort((a, b) => score[b] - score[a]).slice(0, k).map(n => ({ entity: n, score: +score[n].toFixed(3), why: why[n] }));
  }
  function scope(q) {   // ตรรกะเดียวกับ GraphRAG.scope() ใน query.py
    const t = norm(q), has = ws => ws.filter(w => t.includes(norm(w)));
    const hits = names.filter(n => D.entities[n].some(a => !IGN.has(a) && t.includes(norm(a))));
    const core = hits.filter(n => CORE.has(n)), peri = hits.filter(n => !CORE.has(n));
    const vat = has(SC.vat_mark).length > 0, other = has(SC.other_tax), neg = has(SC.not_vat_reg);
    if (neg.length && !vat) return [false, 'เป็นการจดทะเบียนอย่างอื่น (' + neg[0] + ') ไม่ใช่ภาษีมูลค่าเพิ่ม'];
    if (other.length && !vat && !core.length) return [false, 'คำถามเกี่ยวกับเรื่องอื่น (' + other[0] + ') ไม่ใช่การจดทะเบียนภาษีมูลค่าเพิ่ม'];
    const filing = has(SC.filing_terms), anchors = has(SC.anchors);
    const regCore = core.filter(n => !SC.penalty_shared.includes(n));
    if (filing.length && !regCore.length && !anchors.length) return [false, 'การยื่นแบบแสดงรายการภาษีและการชำระภาษีรายเดือนอยู่นอกสโคป (ระบบตอบเฉพาะการจดทะเบียน)'];
    if (core.length) return [true, 'พบหัวข้อการจดทะเบียนในคำถาม: ' + core.slice(0, 3).join(', ')];
    if (anchors.length) return [true, 'พบคำที่เกี่ยวกับการจดทะเบียน: ' + anchors[0]];
    if (peri.length >= SC.peripheral_min) return [true, 'พบหลายหัวข้อที่เกี่ยวข้อง: ' + peri.slice(0, 3).join(', ')];
    return [false, 'ไม่พบหัวข้อการจดทะเบียนภาษีมูลค่าเพิ่มในคำถาม'];
  }
  function ask(q, top = 12, hops = 2) {
    const [ok, reason] = scope(q);
    if (!ok) return { question: q, in_scope: false, reason, topics: SC.topics, start_entities: [], reached: [], facts: [], weak: false };
    const r = _ask(q, top, hops); r.in_scope = true; r.reason = reason; r.topics = SC.topics;
    r.weak = !r.facts.length || r.facts[0].score < SC.weak_score; return r;
  }
  function _ask(q, top = 12, hops = 2) {
    const starts = startEntities(q), hop = {}, parent = {};
    starts.forEach(s => hop[s.entity] = 0);
    let frontier = Object.keys(hop);
    for (let h = 1; h <= hops; h++) {
      const nxt = [];
      frontier.forEach(e => adj[e].forEach(nb => { if (!(nb in hop)) { hop[nb] = h; parent[nb] = e; nxt.push(nb); } }));
      frontier = nxt;
    }
    const qb = bigrams(norm(q)), decay = { 0: 1.0, 1: 0.45, 2: 0.2 }, scored = [];
    D.facts.forEach(f => {
      const es = f.entities.filter(e => e in hop); if (!es.length) return;
      const g = Math.max(...es.map(e => idf[e] * decay[hop[e]])), sem = dice(qb, bigrams(f._n));
      const via = es.reduce((a, b) => hop[a] <= hop[b] ? a : b);
      scored.push({ s: g + 2.0 * sem, f, via, sem });
    });
    scored.sort((a, b) => b.s - a.s);
    const facts = scored.slice(0, top).map(x => {
      let path = [x.via]; while (path[0] in parent) path.unshift(parent[path[0]]);
      return { id: x.f.id, score: +x.s.toFixed(3), subject: x.f.subject, relation: x.f.relation, object: x.f.object, quote: x.f.quote,
               source: x.f.source_label, unit_id: x.f.unit_id, hop: hop[x.via], path, reviewed: x.f.reviewed };
    });
    return { question: q, start_entities: starts, reached: Object.entries(hop).sort((a, b) => a[1] - b[1]).map(([entity, h]) => ({ entity, hop: h })), facts };
  }
  return { ask, scope, startEntities, entities: names, byEntity };
}
if (typeof module !== 'undefined') module.exports = GraphRAGCore;
