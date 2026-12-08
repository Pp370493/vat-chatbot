# สคริปต์วิเคราะห์ (คัดลอกจาก scratchpad ของเซสชันเดิม)
เป็นสคริปต์ครั้งเดียวที่ใช้ตรวจ/ทำตาราง ไม่ใช่โค้ดของระบบ ใช้ python ของ venv ทดสอบ (`/tmp/apptest_venv/bin/python`) ถ้ามี แต่ละไฟล์ใส่ `sys.path` ชี้ `/home/user/vat-chatbot/graphrag` และบางไฟล์ชี้ scratchpad เดิม
(`/tmp/claude-0/.../scratchpad`) ถ้า scratchpad ไม่มีแล้ว ให้ลบบรรทัดนั้นแล้วรันจากโฟลเดอร์นี้ (evalsets.py, q60.py อยู่ที่นี่)
**ข้อควรระวัง:** อย่าวางสำเนา `query.py` `entities.py` `standalone_core.js` `atoms.py` `build_graph.py` ไว้ในโฟลเดอร์ที่รันสคริปต์ จะบังโค้ดจริงและทำให้ผลวัดผิด (เคยเกิดแล้ว)
- ตรวจฐาน: audit_db.py → mk_audit_xlsx.py (ผล: audit_out.json → ตรวจฐานข้อมูลใหม่_รายข้อ.xlsx)
- ตรวจ chunk: chunk_audit.py → chunk_kw.py → mk_chunk_xlsx.py, mk_allchunks.py
- ทดสอบคำตอบ: runall.py / runall_vec.py (ตัวแปร VEC=1 เปิด e5, HW=น้ำหนักผสม), gate_eval*.py (ด่าน), par_ans.py / par_det.py (Python เทียบ JS ต้อง 784/784)
- ทดลอง e5: recall_vec.py, hyb_sweep.py, hyb_an.py ; ทดลองเกณฑ์: sweepK.py, covdist.py
- ชุดคำถามทองคำ: mkgold.py (ผลสุ่ม: outputs/gold_rows.json)
- outputs/: ผลกลางที่บันทึกไว้ (JSON)
