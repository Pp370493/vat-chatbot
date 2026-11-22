# โครงสร้างข้อมูล VAT chatbot (ร่าง schema_version 1)

ข้อมูลทุกไฟล์เป็น UTF-8 และแก้ด้วยมือได้เฉพาะ `statute/`, `qa/`, `communities.json`, `term_variants.json`, `pointers.json`, `manifest.json`
โฟลเดอร์ `embeddings/` และ `units.jsonl` สร้างด้วยสคริปต์เท่านั้น

## statute/*.jsonl — ตัวบท 1 บรรทัดต่อ 1 มาตรา/ข้อ
| ฟิลด์ | ชนิด | บังคับ | คำอธิบาย |
|---|---|---|---|
| id | string | ใช่ | ไม่ซ้ำทั้งชุด เช่น `RC_S81_3`, `VAT57_ART_04` |
| kind | string | ใช่ | `statute` (ประมวลรัษฎากร) หรือ `announcement` (ประกาศอธิบดีฯ) |
| law | string | ใช่ | ชื่อกฎหมาย/ประกาศ |
| section | string | ใช่ | เลขมาตรา/ข้อ เช่น `81/3` |
| title | string | ใช่ | หัวข้อสั้นที่แสดงให้คนอ่าน |
| text | string | ใช่ | ข้อความทางการ ห้ามมีบรรทัดอ้างอิง ("ดูประกาศ/ดูคำสั่ง/แก้ไขเพิ่มเติมโดย") |
| notes | list[string] | ใช่ (อาจว่าง) | บรรทัดอ้างอิงที่ถูกตัดออกจาก `text` เก็บไว้ดูอ้างอิงเท่านั้น |
| source | string | ใช่ | ไฟล์หรือแหล่งที่มา |
| is_current | bool | ใช่ | `false` ถ้าถูกแก้ไขหรือยกเลิกแล้ว |
| focus | string | ใช่ | `หลัก` หรือ `อ้างอิง` |
| keywords | list[string] | ใช่ (อาจว่าง) | คำค้นเสริม |
| amends | list[string] | ไม่บังคับ | id ของข้อที่ฉบับนี้แก้ไข/ยกเลิก (สำหรับประกาศ) |
| superseded_by | string หรือ null | ไม่บังคับ | id ของข้อที่มาแทนที่ ถ้ามีต้องให้ `is_current` เป็น false |

## qa/*.jsonl — คู่คำถาม-คำตอบ 1 บรรทัดต่อ 1 คำถาม
| ฟิลด์ | ชนิด | บังคับ | คำอธิบาย |
|---|---|---|---|
| id | string | ใช่ | ไม่ซ้ำ เช่น `QA_0001` |
| question | string | ใช่ | คำถามตัวอย่าง |
| answer | string | ใช่ | คำตอบ (ต้องมี `reviewed: true` จึงใช้เป็นคำตอบจริงได้) |
| refs | list[string] | ใช่ | `id` ของตัวบทที่ต้องอ้าง ทุกค่าต้องมีอยู่ใน `statute/` |
| source | string | ใช่ | เลขที่ FAQ หรือแหล่งอื่น |
| reviewed | bool | ใช่ | `false` = ยังไม่มีผู้เชี่ยวชาญตรวจ ไม่นำไปวัดผลหรือแสดงเป็นคำตอบจริง |

## manifest.json
- `schema_version`, `version`, `created`, `status` (เช่น "ฉบับทดลอง")
- `files`: รายการไฟล์ทั้งหมดพร้อม `sha256` และ `records` (จำนวนบรรทัด)
- ตัวสร้างตรวจทุกครั้งว่า sha256 และจำนวนตรงกับไฟล์จริง

## กติกาที่ตัวสร้างตรวจ
1. `id` ไม่ซ้ำในทั้ง `statute/` และ `qa/`
2. ทุก `refs` ต้องอยู่ในตัวบท
3. `text` ห้ามมีบรรทัดอ้างอิง
4. `manifest.json` ตรงกับไฟล์จริงทุกไฟล์
5. คู่คำถามที่ `reviewed: false` ไม่ถูกนับเป็นคำตอบจริง
6. `amends` และ `superseded_by` ต้องอ้างถึง id ที่มีอยู่จริง และ `superseded_by` ที่ไม่เป็น null ต้องทำให้ `is_current` เป็น false

## ฐานเวกเตอร์ (ที่ตัดสินใจแล้ว: Vector DB)
- เก็บในโฟลเดอร์ `data/vectordb/` สร้างโดยสคริปต์เท่านั้น ไม่ commit (ระบุใน .gitignore)
- collection `statute` (ทุกชิ้นที่ `is_current` จริงและฉบับที่ถูกแทนที่แยกด้วย metadata) และ `qa` (เฉพาะ `reviewed: true`)
- ข้อความที่ฝังใช้ prefix `passage: ` และคำถามใช้ `query: ` ตามโมเดล e5
- metadata ต่อชิ้น: id, kind, section, is_current, focus, source
