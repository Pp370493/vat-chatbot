# -*- coding: utf-8 -*-
"""สร้างไฟล์ HTML ไฟล์เดียว (graphrag_standalone.html) ที่ฝังกราฟ+ข้อเท็จจริง+ตัวค้น เปิดในเบราว์เซอร์ได้เลย ไม่ต้องติดตั้ง Python"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from entities import INTENT_MARK, INTENT_MIN_CHARS, TAU_SUPPORT, TAU_ADD, BASIS_RATIO, BASIS_GENERIC_ENTITIES, NUM_WORDS, TYPE_UNITS, NAMED_BONUS, NAMED_MIN_LEN, NAMED_GENERIC, CHAIN_ITEM_ALIASES, MERGE_SIM, COVERAGE_STOP, COVERAGE_MIN, CHAIN_TERM_RATIO, SAME_RULE_SIM, DEDUP_SIM, ANN_MARGIN, CODE_MARGIN, LINK_MIN_SCORE, LINK_FIRST, LINK_CONTAIN_MIN, CHANNEL_ALIAS_ENTITIES, INTENT_MERGE_MARK, INTENT_ON_BASE, COV_ON_BASE, COV_MASK_CHANNEL, COV_MASK_ALIAS, COV_ALIAS_MIN_LEN, COV_SNORM, TERM_BONUS, COV_STRIP_FILLERS, RETRIEVAL_STRIP_FILLERS, COV_MIN_BIGRAMS, COV_MIN_UNCOVERED, FILLER_LONG, FILLER_SHORT, FILLER_END, UNSUPPORTED_ACTIONS, ACTION_CHECK, CHANNELS, CHANNEL_NAMES, CHAIN_GENERIC, CHAIN_MIN_LCS, REFERENCE_ENTITIES, OUT_PHRASES, ENTITIES, CORE, PERIPHERAL_MIN, OTHER_TAX, QUERY_IGNORE_ALIASES, TOPICS, WEAK_SCORE, NOT_VAT_REG, VAT_MARK, SCOPE_ANCHORS, FILING_TERMS, PENALTY_SHARED, DEFINITION_ENTITIES, DEFN_CUES
g = json.load(open(os.path.join(HERE, 'graph.json'), encoding='utf-8'))
keep = ('id', 'subject', 'relation', 'object', 'quote', 'unit_id', 'reviewed', 'entities', 'source_label', 'group')
scope = {'core': sorted(CORE), 'peripheral_min': PERIPHERAL_MIN, 'other_tax': OTHER_TAX, 'ignore_aliases': QUERY_IGNORE_ALIASES, 'topics': TOPICS, 'weak_score': WEAK_SCORE, 'channels': CHANNELS, 'channel_names': CHANNEL_NAMES, 'chain_generic': CHAIN_GENERIC, 'chain_min_lcs': CHAIN_MIN_LCS, 'coverage_stop': COVERAGE_STOP, 'coverage_min': COVERAGE_MIN, 'chain_term_ratio': CHAIN_TERM_RATIO, 'chain_item_aliases': CHAIN_ITEM_ALIASES, 'intent_mark': INTENT_MARK, 'intent_min_chars': INTENT_MIN_CHARS, 'tau_support': TAU_SUPPORT, 'tau_add': TAU_ADD, 'basis_ratio': BASIS_RATIO, 'basis_generic_entities': BASIS_GENERIC_ENTITIES, 'num_words': NUM_WORDS, 'type_units': TYPE_UNITS, 'named_bonus': NAMED_BONUS, 'named_min_len': NAMED_MIN_LEN, 'named_generic': NAMED_GENERIC, 'merge_sim': MERGE_SIM, 'same_rule_sim': SAME_RULE_SIM, 'dedup_sim': DEDUP_SIM, 'ann_margin': ANN_MARGIN, 'code_margin': CODE_MARGIN, 'link_min_score': LINK_MIN_SCORE, 'link_first': LINK_FIRST, 'link_contain_min': LINK_CONTAIN_MIN, 'channel_alias_entities': CHANNEL_ALIAS_ENTITIES, 'intent_merge_mark': INTENT_MERGE_MARK, 'intent_on_base': INTENT_ON_BASE, 'cov_on_base': COV_ON_BASE, 'cov_mask_channel': COV_MASK_CHANNEL, 'cov_mask_alias': COV_MASK_ALIAS, 'cov_alias_min_len': COV_ALIAS_MIN_LEN, 'cov_snorm': COV_SNORM, 'term_bonus': TERM_BONUS, 'cov_strip_fillers': COV_STRIP_FILLERS, 'retrieval_strip_fillers': RETRIEVAL_STRIP_FILLERS, 'cov_min_bigrams': COV_MIN_BIGRAMS, 'cov_min_uncovered': COV_MIN_UNCOVERED, 'filler_long': FILLER_LONG, 'filler_short': FILLER_SHORT, 'filler_end': FILLER_END, 'unsupported_actions': UNSUPPORTED_ACTIONS, 'action_check': ACTION_CHECK, 'not_vat_reg': NOT_VAT_REG, 'vat_mark': VAT_MARK, 'anchors': SCOPE_ANCHORS, 'filing_terms': FILING_TERMS, 'penalty_shared': sorted(PENALTY_SHARED), 'definition_entities': DEFINITION_ENTITIES, 'defn_cues': DEFN_CUES, 'out_phrases': OUT_PHRASES, 'reference_entities': sorted(REFERENCE_ENTITIES)}
ans = [a for a in g.get('atoms', []) if not a.get('group')]           # atom กลุ่มตอบเท่านั้น (กลุ่มอ้างอิงไม่ฝัง)
ids = {a['id'] for a in ans}
atoms = [{'id': a['id'], 'unit_id': a['unit_id'], 'role': a['role'], 'text': a['text'], 'nodes': a.get('nodes', []),
          'refs': [{'ref': r['ref'], 'targets': r['targets']} for r in a.get('refs', []) if r['targets']]} for a in ans]
import synonyms as SYN
data = {'synonyms': SYN.write(), 'scope': scope, 'entities': ENTITIES, 'facts': [{k: f.get(k) for k in keep} for f in g['facts']], 'edges': g['edges'],
        'chain_edges': g.get('chain_edges', []), 'fact_para': g.get('fact_para', {}), 'unit_links': g.get('unit_links', []),
        'atoms': atoms, 'atom_edges': [e for e in g.get('atom_edges', []) if e['a'] in ids and e['b'] in ids]}
tpl = open(os.path.join(HERE, 'standalone_template.html'), encoding='utf-8').read()
core = open(os.path.join(HERE, 'standalone_core.js'), encoding='utf-8').read().split('if (typeof module')[0]
out = tpl.replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('</', '<\\/')).replace('__CORE__', core)
open(os.path.join(HERE, 'graphrag_standalone.html'), 'w', encoding='utf-8').write(out); print('bytes', len(out))

# ---- หน้าถามตอบสำหรับผู้ใช้ (graphrag_chat.html ไฟล์เต็ม + graphrag_chat_artifact.html เฉพาะเนื้อหา สำหรับเผยแพร่เป็นหน้าเว็บ)
from verify_facts import load_units
units_total = sum(1 for u in load_units().values() if u['level'] == 'L1' and u.get('is_current'))
ctpl = open(os.path.join(HERE, 'chat_template.html'), encoding='utf-8').read()
sum_js = open(os.path.join(HERE, 'summary_core.js'), encoding='utf-8').read().split('if (typeof module')[0]
sum_head = open(os.path.join(HERE, 'summary_prompt.md'), encoding='utf-8').read().rstrip('\n') + '\n'      # ต้องตรงกับ compose.build_summary_prompt
frag = ctpl.replace('__SUMMARY_JS__', sum_js).replace('__SUMMARY_HEAD__', json.dumps(sum_head, ensure_ascii=False).replace('</', '<\\/')).replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('</', '<\\/')).replace('__CORE__', core).replace('__UNITS__', str(units_total))
open(os.path.join(HERE, 'graphrag_chat_artifact.html'), 'w', encoding='utf-8').write(frag)
full = '<!doctype html><html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><style>html{color-scheme:light}body{margin:0}[hidden]{display:none!important}</style></head><body>' + frag + '</body></html>'
open(os.path.join(HERE, 'graphrag_chat.html'), 'w', encoding='utf-8').write(full); print('chat bytes', len(full), 'units', units_total)
