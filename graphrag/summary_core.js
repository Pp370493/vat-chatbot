// สรุปคำตอบย่อหน้าเดียว: ตรรกะเดียวกับ compose.py (short_ref / build_summary_prompt / fallback_paragraph / check_summary)
// ใช้ฝังในหน้า graphrag_chat และให้ node ทดสอบเทียบกับ Python: require('./summary_core.js')(promptHead)
function SummaryCore(promptHead) {
  const REF = [/ฉบับที่ \d+/g, /มาตรา \d+(?:\/\d+)?/g, /ข้อ \d+(?:\/\d+)?/g];
  const refsOf = text => { const t = text.split('ม.').join('มาตรา ').replace(/\s+/g, ' '); const out = new Set(); REF.forEach(rx => { for (const m of t.matchAll(rx)) out.add(m[0]); }); return out; };
  const line = f => (f.subject + ' ' + f.relation + ' ' + f.object).split('  ').join(' ');
  const citesOf = f => [f.cite].concat((f.also || []).map(a => a.cite));
  const shortRef = c => {
    if (c.label.startsWith('ประกาศ') && c.tokens && c.tokens.length) return c.tokens.join(' ');
    if (c.tokens && c.tokens.length) return 'ประมวลรัษฎากร ' + c.tokens[0];
    return c.label;
  };
  const flat = pkg => { const out = []; pkg.steps.forEach(st => st.facts.forEach(f => out.push([st.title, f]))); return out; };
  function buildSummaryPrompt(pkg) {
    const data = {
      'คำถาม': pkg.question,
      'ช่องทาง': pkg.channel_name || 'ไม่ได้ระบุ (ตอบรวมเมื่อข้อความของประกาศแต่ละช่องทางใกล้เคียงกัน)',
      'ข้อเท็จจริง': flat(pkg).map(([t, f]) => ({ 'ขั้น': t, 'ข้อความ': line(f), 'ตัวบท': f.quote, 'อ้างอิง': citesOf(f).map(c => c.label) })),
      'อ้างอิงที่ใช้ได้': pkg.citations.map(shortRef),
      'หมายเหตุ': pkg.notes || []
    };
    return promptHead + JSON.stringify(data, null, 1);
  }
  const FALLBACK_MAX = 4;
  function pickForFallback(pkg) {
    const fl = flat(pkg), idx = [];
    pkg.steps.forEach(st => { if (st.facts.length) { const k = fl.findIndex(([t, f]) => f === st.facts[0] && t === st.title); if (!idx.includes(k)) idx.push(k); } });
    for (let k = 0; k < fl.length; k++) { if (idx.length >= FALLBACK_MAX) break; if (!idx.includes(k)) idx.push(k); }
    const use = (idx.length > FALLBACK_MAX ? idx.slice(0, FALLBACK_MAX) : idx).slice().sort((a, b) => a - b);
    return use.map(k => fl[k]);
  }
  function fallbackParagraph(pkg) {
    const seen = new Set(), parts = [];
    pickForFallback(pkg).forEach(([, f]) => {
      const l = line(f); if (seen.has(l)) return; seen.add(l);
      parts.push(l + ' (' + [...new Set(citesOf(f).map(shortRef))].join('; ') + ')');
    });
    const head = pkg.channel_name ? 'ช่องทาง ' + pkg.channel_name + ': ' : '';
    const total = new Set(flat(pkg).map(([, f]) => line(f))).size;
    const more = total > parts.length ? ' (ดูข้อความตัวบทครบทุกข้อในส่วนอ้างอิง)' : '';
    const tail = (pkg.notes || []).map(n => ' หมายเหตุ: ' + n + '.').join('');
    return head + parts.join('; ') + (parts.length ? '.' : '') + more + tail;
  }
  const NUMW = 'หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|ร้อย|พัน|หมื่น|แสน|ล้าน';
  const sq = s => s.split('ม.').join('มาตรา ').replace(/[\s,]+/g, '');
  function checkSummary(text, pkg) {
    const reasons = [], t = text.trim();
    if (!t) return { ok: false, reasons: ['ว่างเปล่า'], unknown_refs: [], bad_numbers: [] };
    if (/\n\s*\n/.test(t) || /^\s*(?:[-*•·]|\d+[.)])\s/m.test(t) || t.includes('\n') || /\*\*|^#/m.test(t)) reasons.push('ไม่ใช่ย่อหน้าเดียวแบบข้อความล้วน');
    if (t.length > 1500) reasons.push('ยาวเกินไป');
    const allowed = new Set(); pkg.citations.forEach(c => (c.tokens || []).forEach(x => allowed.add(x)));
    const mentioned = new Set(), src = [pkg.question];
    pkg.steps.forEach(st => { src.push(st.title); st.facts.forEach(f => { src.push(f.subject, f.relation, f.object, f.quote); citesOf(f).forEach(c => src.push(c.label)); }); });
    src.forEach(s => refsOf(s).forEach(x => mentioned.add(x)));
    const unknown = [...refsOf(t)].filter(u => !allowed.has(u) && !mentioned.has(u)).sort();
    if (unknown.length) reasons.push('อ้างอิงที่ไม่มีในข้อมูล: ' + unknown.join(', '));
    const S = sq(src.join(' ')), bad = [];
    const found = [...t.matchAll(/\d+(?:[.,]\d+)*/g)].concat([...t.matchAll(new RegExp('(?:' + NUMW + ')+\\s?(?:วันทำการ|วัน|เดือน|ปี|บาท|ฉบับ|แห่ง|คน)', 'g'))]);
    found.forEach(m => { const v = m[0]; if (!S.includes(sq(v)) && !bad.includes(v)) bad.push(v); });
    if (bad.length) reasons.push('ตัวเลข/ระยะเวลาที่ไม่มีในข้อมูล: ' + bad.join(', '));
    return { ok: !reasons.length, reasons, unknown_refs: unknown, bad_numbers: bad };
  }
  return { shortRef, buildSummaryPrompt, fallbackParagraph, checkSummary, refsOf };
}
if (typeof module !== 'undefined') module.exports = SummaryCore;
