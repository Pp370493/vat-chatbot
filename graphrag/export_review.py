# -*- coding: utf-8 -*-
"""ส่งออกข้อเท็จจริงเป็น Excel ให้ผู้เชี่ยวชาญตรวจ (ตอบ ถูก/ผิด/แก้ไข ในคอลัมน์ท้าย)"""
import json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
HERE = os.path.dirname(os.path.abspath(__file__))
g = json.load(open(os.path.join(HERE, 'graph.json'), encoding='utf-8'))
wb = Workbook(); ws = wb.active; ws.title = 'ข้อเท็จจริง'
ws.append(['รหัส', 'ประธาน', 'ความสัมพันธ์', 'กรรม', 'ข้อความอ้าง (ต้องตรงตัวบท)', 'ที่มา (หน่วย)', 'เอนทิตีที่เชื่อม', 'ผู้ตรวจ: ถูกต้องหรือไม่ (ถูก/ผิด/แก้ไข)', 'ข้อความที่แก้ไข/หมายเหตุ'])
for f in g['facts']:
    ws.append([f['id'], f['subject'], f['relation'], f['object'], f['quote'], f['source_label'], ' | '.join(f['entities']), '', ''])
for c in ws[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E78'); c.alignment = Alignment(wrap_text=True)
for col, w in zip('ABCDEFGHI', [8, 42, 26, 50, 70, 24, 40, 24, 36]): ws.column_dimensions[col].width = w
for row in ws.iter_rows(min_row=2):
    for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
ws.freeze_panes = 'B2'
ws2 = wb.create_sheet('เอนทิตี'); ws2.append(['เอนทิตี (โหนด)', 'จำนวนข้อเท็จจริง'])
for n in sorted(g['nodes'], key=lambda n: -n['degree']): ws2.append([n['id'], n['degree']])
ws2.column_dimensions['A'].width = 60
wb.save(os.path.join(HERE, 'ข้อเท็จจริง_สำหรับตรวจ.xlsx')); print('saved', len(g['facts']))
