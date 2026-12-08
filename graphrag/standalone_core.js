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
  // ชั้น atom: รายละเอียดประกอบข้อเท็จจริง (reviewed=false) ตรรกะเดียวกับ GraphRAG._details ใน query.py
  const QUAL = ['เงื่อนไข', 'เอกสาร/แบบ (ระดับชื่อ)', 'ระยะเวลา', 'สถานที่/ช่องทาง', 'ข้อยกเว้น'];
  const atoms = {}, atomsByUnit = {}, qualOf = {}, factsByUnit = {}, atomsByEntity = {};
  (D.atoms || []).forEach(a => { atoms[a.id] = a; (atomsByUnit[a.unit_id] = atomsByUnit[a.unit_id] || []).push(a.id); a._n = norm(a.text);
    (a.nodes || []).forEach(n => { (atomsByEntity[n] = atomsByEntity[n] || []).push(a.id); }); });
  (D.atom_edges || []).forEach(e => { if (atoms[e.a] && atoms[e.b]) (qualOf[e.b] = qualOf[e.b] || []).push(e.a); });
  D.facts.forEach(f => { if (f.group !== 'reference') (factsByUnit[f.unit_id] = factsByUnit[f.unit_id] || []).push(f.id); });
  function details(f) {
    const nq = norm(f.quote), segs = f.quote.split('…').map(norm).filter(x => x);
    const anchors = (atomsByUnit[f.unit_id] || []).filter(i => nq.includes(atoms[i]._n) || segs.some(sg => atoms[i]._n.includes(sg)));
    const keep = {};
    anchors.forEach(i => [i].concat(qualOf[i] || []).forEach(j => [j].concat(qualOf[j] || []).forEach(k => { if (QUAL.includes(atoms[k].role)) keep[k] = atoms[k]; })));
    const out = {};
    Object.values(keep).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0).forEach(a => {
      const L = out[a.role] = out[a.role] || []; if (!L.some(x => x.text === a.text)) L.push({ id: a.id, text: a.text }); });
    const refs = [];
    anchors.forEach(i => (atoms[i].refs || []).forEach(r => r.targets.forEach(t => {
      if (factsByUnit[t] && t !== f.unit_id && !refs.some(x => x.unit_id === t)) refs.push({ ref: r.ref, unit_id: t, fact_ids: factsByUnit[t].slice(0, 3) }); })));
    if (refs.length) out['อ้างอิงไปยังหน่วยอื่น'] = refs;
    return out;
  }
  function atomFallback(hop, k = 5) {
    const sc = {};
    Object.entries(hop).forEach(([e, h]) => { if (h > 1) return;
      (atomsByEntity[e] || []).forEach(id => { if (['ข้อกำหนด', 'เงื่อนไข', 'ข้อยกเว้น', 'ระยะเวลา'].includes(atoms[id].role)) sc[id] = Math.max(sc[id] || 0, idf[e] * (h === 0 ? 1.0 : 0.45)); }); });
    return Object.keys(sc).sort((a, b) => sc[b] - sc[a] || (a < b ? -1 : 1)).slice(0, k).map(i => ({ id: i, score: +sc[i].toFixed(3), role: atoms[i].role, text: atoms[i].text, unit_id: atoms[i].unit_id, reviewed: false }));
  }
  // ---- ตัวขยายคำพ้อง (ตรรกะเดียวกับ synonyms.py)
  const SYNC = D.synonyms || { rules: [], typos: [], pp: [] };
  const TDG = '๐๑๒๓๔๕๖๗๘๙';
  function snorm(s) { return String(s).normalize('NFC').replace(/[๐-๙]/g, c => String(TDG.indexOf(c))).replace(/ํา/g, 'ำ').toLowerCase().replace(/[\s\u200b\xa0.\-_/,]+/g, ''); }
  function hasWord(sn, v) { let i = sn.indexOf(v); while (i !== -1) { if (i === 0 || !'เแโใไ'.includes(sn[i - 1])) return true; i = sn.indexOf(v, i + 1); } return false; }
  function expandQuery(q, matched, base) {
    let t = String(q).normalize('NFC');
    SYNC.typos.forEach(([typo, ok]) => { if (t.includes(typo)) t = t.split(typo).join(ok); });
    SYNC.pp.forEach(rx => { t = t.replace(new RegExp(rx, 'gi'), (m, n) => ' ภ.พ.' + String(parseInt(n, 10)).padStart(2, '0') + ' '); });
    if (base) base.push(t);
    const sn = snorm(t), add = [];
    SYNC.rules.forEach(r => { const hit = r.variants.find(v => hasWord(sn, v)); if (hit && !sn.includes(snorm(r.append)) && !add.includes(r.append)) { add.push(r.append); if (matched) matched.push(hit); } });
    return add.length ? (t + ' ' + add.join(' ')).trim() : t;
  }
  function startEntities(q, k = 3) {
    const t = norm(q), score = {}, why = {};
    let tc = t; [...SC.channels['159']].sort((a, b) => b.length - a.length).forEach(w => { tc = tc.split(norm(w).toLowerCase()).join('|'); });
    names.forEach(n => {
      const tt = SC.channel_alias_entities.includes(n) ? tc : t;
      const hit = D.entities[n].filter(a => !IGN.has(a) && tt.includes(norm(a)));
      if (hit.length) { score[n] = idf[n] / 2; why[n] = 'คำในคำถามตรง: ' + hit.slice(0, 2).join(', '); }
    });
    if (!Object.keys(score).length) {           // ไม่เจอคำตรง: ใช้ความคล้ายของตัวอักษรกับชื่อเอนทิตี
      const qb = bigrams(t);
      names.forEach(n => { const s = dice(qb, bigrams(norm(n + D.entities[n].join('')))); if (s > 0.12) { score[n] = s * 2; why[n] = 'ตัวอักษรใกล้คำถาม (' + s.toFixed(2) + ')'; } });
    }
    return Object.keys(score).sort((a, b) => score[b] - score[a]).slice(0, k).map(n => ({ entity: n, score: +score[n].toFixed(3), why: why[n] }));
  }
  function scope(q) {   // ตรรกะเดียวกับ GraphRAG.scope() ใน query.py
    const baseA = []; q = expandQuery(q, null, baseA); const t = norm(q), b = norm(baseA[0]), has = ws => ws.filter(w => t.includes(norm(w)));
    const hitOut = has(SC.out_phrases || []); if (hitOut.length) return [false, 'เรื่องนี้อยู่นอกสโคป (' + hitOut[0] + ')'];
    const REF = new Set(SC.reference_entities || []);
    const hits = names.filter(n => !REF.has(n) && D.entities[n].some(a => !IGN.has(a) && t.includes(norm(a))));
    const core = hits.filter(n => CORE.has(n)), peri = hits.filter(n => !CORE.has(n));
    const vat = SC.vat_mark.some(w => b.includes(norm(w))), other = has(SC.other_tax), neg = has(SC.not_vat_reg);
    if (neg.length && !vat) return [false, 'เป็นการจดทะเบียนอย่างอื่น (' + neg[0] + ') ไม่ใช่ภาษีมูลค่าเพิ่ม'];
    if (other.length && !vat && !core.length) return [false, 'คำถามเกี่ยวกับเรื่องอื่น (' + other[0] + ') ไม่ใช่การจดทะเบียนภาษีมูลค่าเพิ่ม'];
    const filing = has(SC.filing_terms), anchors = has(SC.anchors);
    const regCore = core.filter(n => !SC.penalty_shared.includes(n));
    if (filing.length && !regCore.length && !anchors.length) return [false, 'การยื่นแบบแสดงรายการภาษีและการชำระภาษีรายเดือนอยู่นอกสโคป (ระบบตอบเฉพาะการจดทะเบียน)'];
    if (core.length) return [true, 'พบหัวข้อการจดทะเบียนในคำถาม: ' + core.slice(0, 3).join(', ')];
    if (anchors.length) return [true, 'พบคำที่เกี่ยวกับการจดทะเบียน: ' + anchors[0]];
    const defn = hits.filter(n => SC.definition_entities.includes(n)); if (defn.length && (vat || SC.defn_cues.some(w => b.includes(norm(w))))) return [true, 'พบหัวข้อนิยาม/ข้อยกเว้นตามประมวล: ' + defn.slice(0, 2).join(', ')];
    if (peri.length >= SC.peripheral_min) return [true, 'พบหลายหัวข้อที่เกี่ยวข้อง: ' + peri.slice(0, 3).join(', ')];
    return [false, 'ไม่พบหัวข้อการจดทะเบียนภาษีมูลค่าเพิ่มในคำถาม'];
  }
  function ask(q, top = 12, hops = 2) {
    const oq0 = q; q = expandQuery(q);
    const [ok, reason] = scope(oq0);
    if (!ok) return { question: q, in_scope: false, reason, topics: SC.topics, start_entities: [], reached: [], facts: [], weak: false };
    const r = _ask(q, top, hops); r.in_scope = true; r.reason = reason; r.topics = SC.topics;
    r.weak = !r.facts.length || r.facts[0].score < SC.weak_score;
    const hop = r._hop || {}; delete r._hop; r.atoms = r.weak ? atomFallback(hop) : []; return r;
  }
  function covExtra(qbase, used) {
    const out = [];
    if (SC.cov_mask_channel) Object.keys(SC.channels).sort().forEach(c => SC.channels[c].forEach(w => out.push(w)));
    if (SC.cov_mask_alias) { const tb = norm(qbase), ents = [...new Set(used.flatMap(f => factById[f.id].entities))].sort();
      ents.forEach(e => (D.entities[e] || []).forEach(a => { if (!IGN.has(a) && norm(a).length >= SC.cov_alias_min_len && tb.includes(norm(a))) out.push(a); })); }
    return out;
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
    const qb = bigrams(norm(q)), decay = { 0: 1.0, 1: 0.45, 2: 0.2 }, scored = [], gq0 = SC.term_bonus ? gramsOf(q, []) : new Set();
    D.facts.forEach(f => {
      if (f.group === 'reference') return;   // กลุ่มอ้างอิง: อยู่ในกราฟแต่ไม่ใช้ตอบ (นอกสโคป)
      const es = f.entities.filter(e => e in hop); if (!es.length) return;
      const g = Math.max(...es.map(e => idf[e] * decay[hop[e]])), sem = dice(qb, bigrams(f._n));
      const via = es.reduce((a, b) => hop[a] <= hop[b] ? a : b);
      scored.push({ s: g + 2.0 * sem + (SC.term_bonus ? SC.term_bonus * containOf(gq0, f.id, []) : 0), f, via, sem });
    });
    scored.sort((a, b) => b.s - a.s);
    const facts = scored.slice(0, top).map(x => {
      let path = [x.via]; while (path[0] in parent) path.unshift(parent[path[0]]);
      return { id: x.f.id, score: +x.s.toFixed(3), subject: x.f.subject, relation: x.f.relation, object: x.f.object, quote: x.f.quote,
               source: x.f.source_label, unit_id: x.f.unit_id, hop: hop[x.via], path, reviewed: x.f.reviewed };
    });
    const dets = {}; facts.forEach(x => { const d = details(factById[x.id]); if (Object.keys(d).length) dets[x.id] = d; });
    return { question: q, start_entities: starts, reached: Object.entries(hop).sort((a, b) => a[1] - b[1]).map(([entity, h]) => ({ entity, hop: h })), facts, details: dets, _hop: hop };
  }

  // ---------------------------------------------------------------- ตอบแบบไล่ประเด็น (ตรรกะเดียวกับ GraphRAG.answer ใน query.py)
  const ANN_DOC = 'ประกาศอธิบดีกรมสรรพากร เกี่ยวกับภาษีมูลค่าเพิ่ม';
  const ul = {}; (D.unit_links || []).forEach(e => { (ul[e.a] = ul[e.a] || new Set()).add(e.b); (ul[e.b] = ul[e.b] || new Set()).add(e.a); });
  const cedges = D.chain_edges || [], fpara = D.fact_para || {};
  const sigOf = id => { const f = factById[id]; return bigrams(norm(f.subject + f.relation + f.object)); };
  const sameRule = ids => ids.every((a, i) => ids.slice(i + 1).every(b => dice(sigOf(a), sigOf(b)) >= SC.same_rule_sim));
  const dedupe = ids => { const out = []; ids.forEach(f => { if (out.every(g => dice(sigOf(f), sigOf(g)) < SC.dedup_sim)) out.push(f); }); return out; };
  const JOINT_NOTE = 'ประกาศแต่ละช่องทางที่เกี่ยวข้องมีข้อความใกล้เคียงกัน จึงตอบรวมครั้งเดียวและอ้างอิงทุกประกาศ ระบุช่องทางหากต้องการเฉพาะช่องทางเดียว';
  const msim = (a, b) => Math.max(dice(sigOf(a), sigOf(b)), dice(bigrams(norm(factById[a].quote)), bigrams(norm(factById[b].quote))));
  function mergeCross(ids) {   // ตรรกะเดียวกับ GraphRAG._merge: รวมเฉพาะคนละช่องทาง ไม่รวมประมวล ไม่รวมประกาศฉบับเดียวกัน
    const reps = [], also = {}, used = new Set();
    ids.forEach(f => { if (used.has(f)) return; used.add(f); reps.push(f); also[f] = []; const chans = new Set([chOfUnit(factById[f].unit_id)]);
      ids.forEach(g => { if (used.has(g)) return; const cg = chOfUnit(factById[g].unit_id);
        if (cg === 'RC' || chans.has(cg) || chans.has('RC')) return;
        if (msim(f, g) >= SC.merge_sim) { used.add(g); also[f].push(g); chans.add(cg); } }); });
    return { reps, also };
  }
  // ---- แยกประเด็นย่อยของคำถาม + น้ำหนัก idf ของคู่อักษร + ตรวจชนิดคำตอบ (ตรรกะเดียวกับ query.py)
  function intents(q) {
    const out = []; let last = 0, m; const re = new RegExp(SC.intent_mark, 'g');
    while ((m = re.exec(q)) !== null) { const e = m.index + m[0].length; out.push(q.slice(last, e)); last = e; if (!m[0].length) re.lastIndex++; }
    if (last < q.length && q.slice(last).trim()) { if (out.length) out[out.length - 1] += q.slice(last); else out.push(q); }
    const mg = []; out.forEach(x => { if (SC.intent_merge_mark && mg.length && !norm(x.replace(new RegExp(SC.intent_mark, 'g'), '')).length) mg[mg.length - 1] += x; else mg.push(x); }); out.length = 0; mg.forEach(x => out.push(x));
    const segs = []; let carry = '';
    out.forEach(x => { carry += x; if (norm(carry).length >= SC.intent_min_chars) { segs.push(carry.trim()); carry = ''; } });
    if (carry.trim()) { if (segs.length) segs[segs.length - 1] += carry; else segs.push(carry.trim()); }
    return segs.length ? segs : [q];
  }
  function gramsOf(s, known) { let t = (known && known.length) ? snorm(s) : norm(s); (known || []).slice().sort((a, b) => b.length - a.length).forEach(w => { t = t.split(snorm(w)).join('|'); }); [...SC.coverage_stop].sort((a, b) => b.length - a.length).forEach(w => { t = t.split(norm(w)).join('|'); });
    const g = new Set(); t.split('|').forEach(x => { for (let i = 0; i + 1 < x.length; i++) g.add(x.slice(i, i + 2)); }); return g; }
  const ftxtC = {}, wC = {};
  const ftxt = id => ftxtC[id] || (ftxtC[id] = norm(factById[id].subject + factById[id].relation + factById[id].object + factById[id].quote));
  const wOf = b => { if (!(b in wC)) wC[b] = Math.log((N + 1) / (1 + D.facts.filter(f => ftxt(f.id).includes(b)).length)); return wC[b]; };
  const containOf = (gs, id, named) => { const arr = [...gs].sort(); const den = arr.reduce((a, b) => a + wOf(b), 0);
    const base = den ? arr.filter(b => ftxt(id).includes(b)).reduce((a, b) => a + wOf(b), 0) / den : 1.0;
    return base + SC.named_bonus * (named || []).filter(w => ftxt(id).includes(w)).length; };
  function namedOf(sg) { const t = norm(sg), out = new Set();
    Object.values(D.entities).forEach(al => al.forEach(a => { const n = norm(a); if (n.length >= SC.named_min_len && !IGN.has(a) && t.includes(n) && !SC.named_generic.map(norm).includes(n)) out.add(n); }));
    return [...out].sort(); }
  function typeOk(q, ids) { const txt = ids.map(ftxt).join(''), t = norm(q), num = '(?:[0-9]+|' + SC.num_words.map(norm).join('|') + ')+';
    const re = /กี่([ก-๙]+)/g; let m;
    while ((m = re.exec(t)) !== null) { const rest = m[1], unit = SC.type_units.find(u => rest.startsWith(norm(u))); if (unit && !new RegExp(num + norm(unit)).test(txt)) return false; }
    if (/เท่าใด|เท่าไร/.test(t) && !new RegExp(num + '(?:บาท|ร้อยละ|วัน|เดือน|ปี)').test(txt)) return false;
    return true; }
  function chOfUnit(u) { return u.startsWith('VAT57') ? '57' : u.startsWith('VAT159') ? '159' : u.startsWith('VAT234') ? '234' : 'RC'; }
  function channelOf(q) { const t = norm(q).toLowerCase(); const cs = SC.channels;
    return Object.keys(cs).find(c => cs[c].some(w => t.includes(norm(w).toLowerCase()))) || null; }
  function channelsOf(q) { const t = norm(q).toLowerCase(), cs = SC.channels; return Object.keys(cs).filter(c => cs[c].some(w => t.includes(norm(w).toLowerCase()))); }
  function answerCompare(q, chs) {
    const pkg = { question: q, status: 'ok', channel: null, channel_name: chs.map(c => SC.channel_names[c]).join(' เทียบกับ '), mode: 'compare', steps: [], citations: [], notes: [], options: [] };
    chs.forEach(c => { const sub = answer(q, c);
      if (sub.status !== 'ok') pkg.notes.push('ช่องทาง ' + c + ': ' + (sub.status === 'needs_expert' ? 'ข้อมูลไม่พอ ส่งผู้เชี่ยวชาญ' : 'ตอบไม่ได้'));
      sub.steps.forEach(st => { pkg.steps.push({ title: '[ช่องทาง ' + c + '] ' + st.title, facts: st.facts });
        st.facts.forEach(f => [f.cite].concat((f.also || []).map(a => a.cite)).forEach(ct => { if (!pkg.citations.some(x => x.label === ct.label)) pkg.citations.push(ct); })); }); });
    if (!pkg.steps.length) { pkg.status = 'needs_expert'; pkg.review = { coverage: 0, nearest: [] }; }
    pkg.text = composeAnswer(pkg); return pkg;
  }
  function strip(s) { let t = norm(s); [...SC.chain_generic].sort((a, b) => b.length - a.length).forEach(w => { t = t.split(norm(w)).join(''); }); return t; }
  function lcs(a, b) { let best = 0, prev = new Array(b.length + 1).fill(0);
    for (let i = 1; i <= a.length; i++) { const cur = new Array(b.length + 1).fill(0);
      for (let j = 1; j <= b.length; j++) if (a[i - 1] === b[j - 1]) { cur[j] = prev[j - 1] + 1; if (cur[j] > best) best = cur[j]; }
      prev = cur; } return best; }
  function cite(sl, para, sub) {
    let m = sl.match(/^ฉบับ (\d+) ?(.*)$/);
    if (m) { const rest = m[2].trim(), toks = ['ฉบับที่ ' + m[1]]; [...rest.matchAll(/ข้อ (\d+(?:\/\d+)?)/g)].forEach(x => toks.push('ข้อ ' + x[1]));
      return { label: ANN_DOC + ' (ฉบับที่ ' + m[1] + ')' + (rest ? ' ' + rest : ''), tokens: toks }; }
    m = sl.match(/^มาตรา ([\d\/]+)/);
    if (m) { const base = sub || sl; return { label: 'ประมวลรัษฎากร ' + base + (para && !sub ? ' ' + para : ''), tokens: ['มาตรา ' + base.match(/^มาตรา ([\d\/]+)/)[1]] }; }
    return { label: sl, tokens: [] };
  }
  const line = f => (f.subject + ' ' + f.relation + ' ' + f.object).split('  ').join(' ');
  function composeAnswer(p) {
    if (p.status === 'out_of_scope') return 'เรื่องนี้อยู่นอกขอบเขตการจดทะเบียนภาษีมูลค่าเพิ่ม (' + (p.reason || '') + ')';
    if (p.status === 'not_found') return 'ไม่พบเรื่องนี้ในประกาศและประมวลรัษฎากรที่มีอยู่ จึงยังตอบไม่ได้';
    if (p.status === 'needs_expert') { const near = p.review.nearest.map(f => line(f) + ' (' + f.cite.label + ')').join('; ');
      return 'เรื่องนี้อยู่ในขอบเขตการจดทะเบียนภาษีมูลค่าเพิ่ม แต่ข้อมูลในประกาศและประมวลรัษฎากรที่มียังไม่พอจะตอบได้อย่างแน่ชัด จึงขอส่งให้ผู้เชี่ยวชาญตรวจสอบก่อน' + (near ? '\nข้อมูลใกล้เคียง (ไม่ใช่คำตอบ): ' + near : ''); }
    const out = [];
    if (p.status === 'needs_channel') out.push('คำถามนี้ขึ้นกับช่องทางการจดทะเบียน กรุณาระบุว่าใช้ช่องทางใด: ' + p.options.map(o => o.name).join(' / '));
    else if (p.channel_name) out.push('ช่องทาง: ' + p.channel_name);
    p.steps.forEach((s, i) => out.push((i + 1) + ') ' + s.title + ': ' + s.facts.map(f => line(f) + ' (' + [f.cite.label].concat((f.also || []).map(a => a.cite.label)).join('; ') + ')').join('; ')));
    p.notes.forEach(n => out.push('หมายเหตุ: ' + n));
    if (p.citations.length) out.push('อ้างอิง: ' + p.citations.map(c => c.label).join('; '));
    return out.join('\n');
  }
  function chainLn(qs, obj) {
    const head = obj.split(/ที่|ไม่ว่า|\(|ทั้ง/)[0]; let best = 0;
    head.split(/\s+/).filter(x => x).forEach(term => { const t = strip(term); if (t.length < 4) return;
      const ln = lcs(qs, t); if (ln >= Math.max(SC.chain_min_lcs, Math.ceil(SC.chain_term_ratio * t.length))) best = Math.max(best, ln); });
    return best;
  }
  function stripFillers(t) {
    [...SC.filler_long].sort((a, b) => b.length - a.length).forEach(w => { t = t.split(w).join(' '); });
    t = t.replace(new RegExp('(?:' + SC.filler_end.join('|') + ')(?=[\\s?!.,]*$)', 'g'), ' ');
    return t.replace(new RegExp('(?<![ก-๙])(?:' + [...SC.filler_short].sort((a, b) => b.length - a.length).join('|') + ')(?![ก-๙])', 'g'), ' ');
  }
  let lastUnc = 0;
  function coverage(q, facts, known, okWords) {
    okWords = okWords || [];
    let t = ((known && known.length) || okWords.length || SC.cov_snorm) ? snorm(q) : norm(q); (known || []).slice().sort((a, b) => b.length - a.length).forEach(w => { t = t.split(snorm(w)).join('|'); }); [...SC.coverage_stop].sort((a, b) => b.length - a.length).forEach(w => { t = t.split(norm(w)).join('|'); });
    const bg = new Set(); t.split('|').forEach(seg => { for (let i = 0; i + 1 < seg.length; i++) bg.add(seg.slice(i, i + 2)); });
    lastUnc = 0;
    if (bg.size < SC.cov_min_bigrams) return 1.0;
    const okb = new Set(); okWords.forEach(w => { const n = snorm(w); if (n && t.includes(n)) for (let i = 0; i + 1 < n.length; i++) okb.add(n.slice(i, i + 2)); });
    const txt = norm(facts.map(f => f.subject + f.relation + f.object + f.quote).join(' ')); let c = 0; bg.forEach(b => { if (txt.includes(b) || okb.has(b)) c++; });
    lastUnc = bg.size - c;
    return c / bg.size;
  }
  function answer(q, channel) {
    const oq = q, ksyn = [], qbA = []; q = expandQuery(q, ksyn, qbA); const qb = SC.intent_on_base ? qbA[0] : q;
    const pkg = { question: oq, status: 'ok', channel: null, channel_name: '', mode: '', steps: [], citations: [], notes: [], options: [] };
    const [ok, reason] = scope(oq);
    if (!ok) { Object.assign(pkg, { status: 'out_of_scope', reason, topics: SC.topics }); pkg.text = composeAnswer(pkg); return pkg; }
    if (!channel && channelsOf(q).length >= 2) return answerCompare(q, channelsOf(q));
    const ch = channel || channelOf(q);
    if (ch) { pkg.channel = ch; pkg.channel_name = SC.channel_names[ch]; }
    const score = {}; _ask(SC.retrieval_strip_fillers ? stripFillers(q) : q, 100000).facts.forEach(f => { score[f.id] = f.score; });
    const isAnn = id => factById[id].unit_id.startsWith('VAT');
    const byScore = (a, b) => score[b] - score[a] || (a < b ? -1 : a > b ? 1 : 0);
    const entry = (id, sub, also) => { const f = factById[id]; const e = { id, subject: f.subject, relation: f.relation, object: f.object, quote: f.quote, source: f.source_label, unit_id: f.unit_id, score: score[id], cite: cite(f.source_label, fpara[id] || '', sub || '') };
      if (also && also.length) e.also = also.map(g => ({ id: g, cite: cite(factById[g].source_label, fpara[g] || '') })); return e; };
    const steps = []; let need = null, cands = [], known = []; const qs = strip(q); let best = null;
    cedges.forEach(e => { if (e.type !== 'เป็นกรณีของ' || !(e.a in score) || !(e.b in score)) return;
      const tq = norm(q), al = Math.max(0, ...((SC.chain_item_aliases || {})[e.item || ''] || []).filter(a => tq.includes(norm(a))).map(a => norm(a).length));
      const ln = Math.max(chainLn(qs, factById[e.a].object), al), key = [ln, score[e.a], score[e.b]];
      const gt = !best || key[0] > best.key[0] || (key[0] === best.key[0] && (key[1] > best.key[1] || (key[1] === best.key[1] && key[2] > best.key[2])));
      if (ln >= SC.chain_min_lcs && gt) best = { key, e }; });
    if (best) {
      const e = best.e, A = e.a, B = e.b; pkg.mode = 'chain'; known = ((SC.chain_item_aliases || {})[e.item || ''] || []).filter(a => norm(q).includes(norm(a)));
      steps.push({ title: 'จัดประเภทกิจการ', facts: [entry(A, e.cite)] });
      steps.push({ title: 'สิทธิ/เงื่อนไขตามประมวลรัษฎากร', facts: [entry(B)] });
      const Cs = cedges.filter(x => x.type === 'กำหนดวิธีและเวลา' && x.a === B && x.b in score).map(x => x.b);
      const ann = Cs.filter(isAnn).sort(byScore), rc = Cs.filter(c => !isAnn(c)).sort(byScore), byc = {};
      ann.forEach(c => { const k = chOfUnit(factById[c].unit_id); if (!(k in byc)) byc[k] = c; });
      const bk = Object.keys(byc).sort(), joint = !ch && bk.length >= 2 && sameRule(bk.map(c => byc[c])); let alsoM = {};
      if (!ch && bk.length >= 2 && !joint) need = bk;
      else { const pick = [];
        if (joint) { const order = bk.map(c => byc[c]).sort(byScore), mg = mergeCross(order); mg.reps.forEach(c => pick.push(c)); alsoM = mg.also; pkg.notes.push(JOINT_NOTE); }
        else if (ch && ch in byc) pick.push(byc[ch]); else if (!ch && Object.keys(byc).length) pick.push(byc[Object.keys(byc)[0]]);
        if (ch && !(ch in byc)) pkg.notes.push('ไม่พบข้อกำหนดเฉพาะของช่องทางนี้ในประกาศสำหรับเรื่องนี้ จึงใช้ตามประมวลรัษฎากร');
        rc.slice(0, 1).forEach(c => pick.push(c));
        if (pick.length) steps.push({ title: 'วิธีปฏิบัติและกำหนดเวลา', facts: pick.map(c => entry(c, '', alsoM[c])) }); }
    } else {
      const annf = Object.keys(score).filter(f => isAnn(f) && score[f] >= SC.weak_score).sort(byScore);
      const rcall = Object.keys(score).filter(f => !isAnn(f) && score[f] >= SC.weak_score).sort(byScore);
      const chs = [...new Set(annf.slice(0, 5).map(f => chOfUnit(factById[f].unit_id)))].sort();
      const topc = {}; annf.forEach(f => { const k = chOfUnit(factById[f].unit_id); if (!(k in topc)) topc[k] = f; });
      const codeFirst = annf.length > 0 && !ch && rcall.length > 0 && score[rcall[0]] >= score[annf[0]] + SC.code_margin;
      const joint = annf.length > 0 && !ch && chs.length >= 2 && !codeFirst && sameRule(chs.map(c => topc[c]));
      if (codeFirst) { pkg.mode = 'code'; steps.push({ title: 'ตรวจจากประมวลรัษฎากร (ตอบตรงกว่าประกาศ)', facts: rcall.slice(0, 3).map(x => entry(x)) }); }
      else if (annf.length && !ch && chs.length >= 2 && !joint) { need = chs; pkg.mode = 'announcement'; cands = annf.slice(0, 3).map(f => entry(f)); }
      else {
        let use;
        let alsoM = {};
        if (joint) { const lst = annf.filter(f => score[f] >= score[annf[0]] - SC.ann_margin), mg = mergeCross(lst); alsoM = mg.also; use = dedupe(mg.reps).slice(0, 3); pkg.notes.push(JOINT_NOTE); }
        else { let lst = annf.filter(f => !ch || chOfUnit(factById[f].unit_id) === ch);
          lst = lst.length ? lst.filter(f => score[f] >= score[lst[0]] - SC.ann_margin) : []; const mg = mergeCross(lst); alsoM = mg.also; use = dedupe(mg.reps).slice(0, 3); }
        if (use.length) { pkg.mode = 'announcement';
          const use0 = use.slice(), ints0 = intents(qb);
          if (ints0.length >= 2) ints0.forEach(sg => {
            const gs = gramsOf(sg, ksyn), nm = namedOf(sg);
            if (!gs.size || Math.max(0, ...use.map(i => containOf(gs, i, nm))) >= SC.tau_support) return;
            const c2 = annf.filter(f => !use.includes(f) && (!ch || chOfUnit(factById[f].unit_id) === ch));
            let b2 = null, bk = null; c2.forEach(f => { const k = [containOf(gs, f, nm), score[f]]; if (!bk || k[0] > bk[0] || (k[0] === bk[0] && (k[1] > bk[1] || (k[1] === bk[1] && f > b2)))) { bk = k; b2 = f; } });
            if (b2 && containOf(gs, b2, nm) >= SC.tau_add) { use.push(b2); if (containOf(gs, b2, nm) >= SC.tau_support) use0.push(b2); } });
          steps.push({ title: 'ข้อของประกาศที่เกี่ยวข้อง', facts: use.map(f => entry(f, '', alsoM[f])), core_ids: use0 });
          const seen = new Set(); let rc = [];
          const gq = SC.link_contain_min >= 0 ? gramsOf(q, ksyn) : new Set();
          use.forEach(f => [...(ul[factById[f].unit_id] || [])].sort().forEach(u => { if (u.startsWith('RC_') && !seen.has(u)) { seen.add(u); rc = rc.concat((factsByUnit[u] || []).filter(x => { if ((score[x] || 0) < SC.link_min_score && SC.link_contain_min >= 0 && gq.size && containOf(gq, x, []) >= SC.link_contain_min) score[x] = SC.link_min_score; return (score[x] || 0) >= SC.link_min_score; })); } }));
          const topAnn = score[use[0]], direct = Object.keys(score).filter(x => !isAnn(x) && score[x] >= Math.max(SC.weak_score, topAnn)).sort(byScore);
          const ents = new Set(); use.forEach(f => factById[f].entities.forEach(e => { if (!SC.basis_generic_entities.includes(e)) ents.add(e); }));
          const basis = Object.keys(score).filter(x => !isAnn(x) && score[x] >= Math.max(SC.weak_score, SC.basis_ratio * topAnn) && factById[x].entities.some(e => ents.has(e))).sort(byScore);
          const lk = [...new Set(rc)].sort(byScore), rc0 = direct.slice(0, 2).concat(lk.filter(x => !direct.slice(0, 2).includes(x)).slice(0, 2)).slice(0, 2);
          rc = []; (SC.link_first ? direct.slice(0, 2).concat(lk.slice(0, 2), basis.slice(0, 2)) : direct.slice(0, 2).concat(basis.slice(0, 2), lk.slice(0, 2))).forEach(x => { if (!rc.includes(x)) rc.push(x); }); rc = rc.slice(0, 4);
          if (rc.length) steps.push({ title: 'ตรวจประมวลรัษฎากรตามมาตราที่ประกาศอ้าง', facts: rc.map(x => entry(x)), core_ids: rc0 });
        } else {
          if (ch && annf.length) pkg.notes.push('ไม่พบข้อของประกาศช่องทางนี้ที่ตอบเรื่องนี้ ตรวจจากประมวลรัษฎากรแทน');
          const rcf = rcall.slice(0, 3);
          if (rcf.length) { pkg.mode = 'code'; steps.push({ title: 'ไม่พบในประกาศ ตรวจจากประมวลรัษฎากร', facts: rcf.map(x => entry(x)) }); } } } }
    if (['announcement', 'code'].includes(pkg.mode) && steps.length && /^(ตรวจประมวล|ตรวจจากประมวล|ไม่พบในประกาศ)/.test(steps[steps.length - 1].title)) {
      const shown = new Set(); steps.forEach(st => st.facts.forEach(f => shown.add(f.id))); const shownU = new Set([...shown].map(i => factById[i].unit_id));
      let nxt = []; const seenX = new Set();
      steps[steps.length - 1].facts.forEach(f => [...(ul[f.unit_id] || [])].sort().forEach(u => { if (u.startsWith('RC_') && !shownU.has(u)) (factsByUnit[u] || []).forEach(x => { if (!shown.has(x) && (score[x] || 0) >= SC.weak_score && !seenX.has(x)) { nxt.push(x); seenX.add(x); } }); }));
      nxt = [...new Set(nxt)].sort(byScore).slice(0, 2);
      if (nxt.length) steps.push({ title: 'ตามมาตราที่อ้างต่อ (ชั้นที่ 3)', facts: nxt.map(x => entry(x)), core: false });
    }
    { const ints = intents(qb);
      if (steps.length && ints.length >= 2 && ['announcement', 'code', 'chain'].includes(pkg.mode)) {
        const have = []; steps.forEach(st => st.facts.forEach(f => have.push(f.id))); const extra = [];
        ints.forEach(sg => { const gs = gramsOf(sg, ksyn), nm = namedOf(sg);
          if (!gs.size || Math.max(0, ...have.concat(extra).map(i => containOf(gs, i, nm))) >= SC.tau_support) return;
          const c2 = Object.keys(score).filter(f => !have.includes(f) && !extra.includes(f) && (!isAnn(f) || !ch || chOfUnit(factById[f].unit_id) === ch));
          let b2 = null, bk = null; c2.forEach(f => { const k = [containOf(gs, f, nm), score[f]]; if (!bk || k[0] > bk[0] || (k[0] === bk[0] && (k[1] > bk[1] || (k[1] === bk[1] && f > b2)))) { bk = k; b2 = f; } });
          if (b2 && containOf(gs, b2, nm) >= SC.tau_add) extra.push(b2); });
        if (extra.length) steps.push({ title: 'ประเด็นอื่นในคำถาม', facts: extra.map(f => entry(f)), core: false });
      } }
    pkg.steps = steps;
    steps.forEach(s => s.facts.forEach(f => [f.cite].concat((f.also || []).map(a => a.cite)).forEach(ct => { if (!pkg.citations.some(c => c.label === ct.label)) pkg.citations.push(ct); })));
    { let used = []; steps.forEach(st => { if (st.core === false) return; st.facts.forEach(f => { if (!st.core_ids || st.core_ids.includes(f.id)) used.push(f); }); }); if (!used.length) used = cands;
      let cq = SC.cov_on_base ? qbA[0] : q; if (SC.cov_strip_fillers) cq = stripFillers(cq);
      const cok = used.length ? covExtra(qbA[0], used) : [];
      let low = used.length > 0 && ((coverage(cq, used, known.concat(ksyn), cok) < SC.coverage_min && lastUnc >= SC.cov_min_uncovered) || !typeOk(q, used.map(f => f.id)));
      if (SC.action_check && used.length) { const tq = norm(qbA[0]), ftx = used.map(f => ftxt(f.id)).join(''); if (SC.unsupported_actions.some(a => tq.includes(norm(a)) && !ftx.includes(norm(a)))) low = true; }
      if (need && !low) { pkg.status = 'needs_channel'; pkg.options = need.map(c => ({ channel: c, name: SC.channel_names[c] })); }
      else if (low || !steps.length) {
        const cov = used.length ? coverage(cq, used, known.concat(ksyn), cok) : 0;
        const near = used.length ? used.slice(0, 3) : Object.keys(score).sort(byScore).slice(0, 3).map(f => entry(f));
        Object.assign(pkg, { status: 'needs_expert', steps: [], citations: [], notes: [], options: [], review: { coverage: Math.round(cov * 100) / 100, nearest: near } });
      } }
    pkg.text = composeAnswer(pkg); return pkg;
  }
  return { ask, answer, scope, startEntities, entities: names, byEntity, detailsOf: id => details(factById[id]) };
}
if (typeof module !== 'undefined') module.exports = GraphRAGCore;
