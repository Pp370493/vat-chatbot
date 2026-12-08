import sys,json;sys.path.insert(0,'/tmp/claude-0/-home-user/50b145ec-8d6c-5baf-a286-1e13248ed4c3/scratchpad')
import q60,q40r2,q40
T='/home/user/vat-chatbot/graphrag/tests/'
L=lambda f:json.load(open(T+f,encoding='utf-8'))
def uniq(xs):
    seen=set();out=[]
    for x in xs:
        if x['q'] in seen: continue
        seen.add(x['q']); out.append(x)
    return out
extra_oos=["ขายปุ๋ยเสียภาษีเงินได้เท่าไร","คลินิกต้องยื่น ภ.ง.ด.หักภาษี ณ ที่จ่ายไหม","ปล่อยเช่าห้องเสียอากรแสตมป์ไหม","หนังสือพิมพ์ฉบับวันนี้ราคาเท่าไร","รถบรรทุกต้องต่อภาษีรถประจำปีไหม","ซื้อกิจการแล้วต้องจดทะเบียนพาณิชย์ไหม","ขายผักที่ตลาดนัดต้องมีใบอนุญาตไหม","บริษัทควบรวมแล้วต้องจดทะเบียนบริษัทใหม่ไหม","เปลี่ยนชื่อร้านต้องแจ้งแก้ใบแวทไหม","ปิดกิจการแล้วจะคืนใบแวทยังไง","ขอภาษีขายคืนตอนส่งออกได้ไหม","ย้ายร้านไปจังหวัดอื่น ต้องแจ้ง vat ด้วยภพ09 ไหม","ภาษีเงินได้บุคคลธรรมดาคำนวณอย่างไร","ถอนทะเบียนภาษีมูลค่าเพิ่มทำอย่างไร"]
oos=[dict(q=d['q'],ch=None) for d in q60.C1]+[dict(q=q,ch=None) for q in q40.Q['1 นอกขอบเขต']]+[dict(q=q,ch=None) for q in L('scope_cases.json')['out_of_scope']]
for f in ('paraphrase_cases.json','paraphrase_heldout.json','paraphrase_heldout2.json'):
    oos+=[dict(q=c['q'],ch=c.get('ch')) for c in L(f)['cases'] if c['cat']=='1']
oos+=[dict(q=q,ch=None) for q in extra_oos]
ans=[dict(q=d['q'],ch=d.get('ch')) for d in q60.C2+q60.C3]+[dict(q=q,ch=None) for q in q40r2.CAT2]+[dict(q=c['q'],ch=c.get('ch')) for c in L('heldout_cases.json')['cases'] if c['cat'] in ('2','3')]
for f in ('paraphrase_cases.json','paraphrase_heldout.json','paraphrase_heldout2.json'):
    ans+=[dict(q=c['q'],ch=c.get('ch')) for c in L(f)['cases'] if c['cat'] in ('2/3',)]
exp=[dict(q=d['q'],ch=None) for d in q60.C4]+[dict(q=t[2],ch=None) for t in q40r2.CAT4]+[dict(q=c['q'],ch=None) for c in L('heldout_cases.json')['cases'] if c['cat']=='4']+[dict(q=c['q'],ch=None) for c in L('paraphrase_cases.json')['cases'] if c['cat']=='4']
held=["ยกเลิกคำขอจดทะเบียนที่ยื่นไปแล้วต้องทำอย่างไร","ขอเลื่อนวันยื่นคำขอจดทะเบียนภาษีมูลค่าเพิ่มได้ไหม","ผู้ประกอบการที่ล้มละลายต้องจดทะเบียนภาษีมูลค่าเพิ่มอย่างไร","ทายาทรับมรดกกิจการต่อต้องจดทะเบียนภาษีมูลค่าเพิ่มใหม่ไหม","อุทธรณ์กรณีเจ้าพนักงานไม่ออกใบทะเบียนต้องยื่นที่ไหน","ผู้ประกอบการที่ขายของบนเรือสำราญในน่านน้ำต่างประเทศ ต้องจดทะเบียนภาษีมูลค่าเพิ่มหรือไม่","ร้านค้าในตลาดนัดที่ย้ายแผงทุกสัปดาห์ จะระบุสถานประกอบการในคำขอจดทะเบียนอย่างไร","ผู้ประกอบการที่กำลังถูกฟ้องคดีอยู่ ยื่นคำขอจดทะเบียนภาษีมูลค่าเพิ่มได้ไหม","ผู้ประกอบการที่ใช้นามแฝงในการขายสินค้า ต้องใช้ชื่ออะไรในคำขอจดทะเบียนภาษีมูลค่าเพิ่ม","ใบทะเบียนภาษีมูลค่าเพิ่มหายต้องขอใหม่อย่างไร","จดทะเบียนภาษีมูลค่าเพิ่มแล้วต้องเปิดบัญชีธนาคารแยกต่างหากไหม","ผู้ประกอบการชาวต่างชาติที่ไม่มีหนังสือเดินทางจดทะเบียนภาษีมูลค่าเพิ่มได้ไหม","ขอโอนใบทะเบียนภาษีมูลค่าเพิ่มให้ผู้ซื้อกิจการได้ไหม","ขอแก้ไขข้อมูลที่ยื่นในคำขอจดทะเบียนหลังยื่นไปแล้วทำอย่างไร"]
json.dump({'note':'ด่านตรวจนอกสโคป: ห้ามหลุด (ต้อง out_of_scope แม้ต่อท้ายคำพูด)','cases':uniq(oos)},open(T+'gate_oos.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'note':'ตอบได้: ต้องได้สถานะ ok/needs_channel และไม่เปลี่ยนเมื่อต่อท้ายคำพูด (เมื่อไหร่/ใช่ไหม/ครับ/ยังไง/นะ)','cases':uniq(ans)},open(T+'gate_answerable.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'note':'ในสโคปแต่ข้อมูลไม่พอ: ต้อง needs_expert และไม่หลุดไปตอบเมื่อต่อท้ายคำพูด','cases':uniq(exp)},open(T+'gate_expert.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'note':'ชุด held-out ในสโคปแต่ข้อมูลไม่พอ เขียนก่อนแก้ด่าน ห้ามใช้ปรับรายการคำกริยา (ต้องถูกกัน: needs_expert หรือ out_of_scope)','cases':[dict(q=q,ch=None) for q in held]},open(T+'gate_expert_heldout.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(uniq(oos)),len(uniq(ans)),len(uniq(exp)),len(held))
