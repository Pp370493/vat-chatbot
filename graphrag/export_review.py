# -*- coding: utf-8 -*-
"""ส่งออกข้อเท็จจริงเป็น Excel ให้ผู้เชี่ยวชาญตรวจ (ตอบ ถูก/ผิด/แก้ไข ในคอลัมน์ท้าย)"""
import json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
HERE = os.path.dirname(os.path.abspath(__file__))
g = json.load(open(os.path.join(HERE, 'graph.json'), encoding='utf-8'))
wb = Workbook(); ws = wb.active; ws.title = 'ข้อเท็จจริง'
ws.append(['รหัส', 'ประธาน', 'ความสัมพันธ์', 'กรรม', 'ข้อความอ้าง (ต้องตรงตัวบท)', 'ที่มา (หน่วย)', 'กลุ่ม', 'เอนทิตีที่เชื่อม', 'ผู้ตรวจ: ถูกต้องหรือไม่ (ถูก/ผิด/แก้ไข)', 'ข้อความที่แก้ไข/หมายเหตุ'])
for f in g['facts']:
    ws.append([f['id'], f['subject'], f['relation'], f['object'], f['quote'], f['source_label'], 'อ้างอิง (ไม่ใช้ตอบ)' if f.get('group') == 'reference' else 'หลัก (ใช้ตอบ)', ' | '.join(f['entities']), '', ''])
for c in ws[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E78'); c.alignment = Alignment(wrap_text=True)
for col, w in zip('ABCDEFGHI', [8, 42, 26, 50, 70, 24, 40, 24, 36]): ws.column_dimensions[col].width = w
for row in ws.iter_rows(min_row=2):
    for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
ws.freeze_panes = 'B2'
ws2 = wb.create_sheet('เอนทิตี'); ws2.append(['เอนทิตี (โหนด)', 'จำนวนข้อเท็จจริง'])
for n in sorted(g['nodes'], key=lambda n: -n['degree']): ws2.append([n['id'], n['degree']])
ws2.column_dimensions['A'].width = 60
wb.save(os.path.join(HERE, 'ข้อเท็จจริง_สำหรับตรวจ.xlsx')); print('saved', len(g['facts']))
# ชั้น atom (หน่วยย่อยของตัวบท) — ให้ผู้ตรวจดูการแบ่งและบทบาท; ยังเป็นการแบ่งด้วยกฎ ไม่ใช่ข้อเท็จจริงที่ยืนยัน
wb = __import__('openpyxl').load_workbook(os.path.join(HERE, 'ข้อเท็จจริง_สำหรับตรวจ.xlsx'))
ws3 = wb.create_sheet('atom (หน่วยย่อย)')
ws3.append(['atom', 'หน่วย', 'บทบาท', 'ข้อความตรงตัวบท', 'node', 'อ้างอิง', 'กลุ่ม', 'ตรวจ (ถูก/ผิด/แก้ไข)'])
for a in g.get('atoms', []):
    ws3.append([a['id'], a['unit_id'], a['role'], a['text'], '; '.join(a.get('nodes', [])), '; '.join(r['ref'] + ' → ' + (','.join(r['targets']) or r['status']) for r in a.get('refs', [])), 'อ้างอิง (ไม่ใช้ตอบ)' if a.get('group') else 'หลัก', ''])
for c in ws3[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E78')
for col, w in zip('ABCDEFGH', [24, 16, 22, 70, 36, 40, 18, 22]): ws3.column_dimensions[col].width = w
ws3.freeze_panes = 'A2'; wb.save(os.path.join(HERE, 'ข้อเท็จจริง_สำหรับตรวจ.xlsx')); print('atoms', len(g.get('atoms', [])))
