# -*- coding: utf-8 -*-
"""แบ่งตัวบท L0 (ฉบับปัจจุบัน) เป็นหน่วยย่อย "atom" ตามความหมายทางกฎหมาย (เงื่อนไข/ข้อกำหนด/ระยะเวลา/ข้อยกเว้น ฯลฯ)
ใช้กฎรูปแบบภาษา ไม่ใช่โมเดลภาษา; ทุก atom เป็นข้อความย่อยตรงตัวอักษรของ L0 แม่ (ตรวจโดย check())
atom เป็นชั้นรองรับ (reviewed=false) ไม่ใช่ข้อเท็จจริงที่ยืนยันแล้ว
รัน: python graphrag/atoms.py  -> data/atoms.jsonl"""
import sys, os, re, json, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import entities as E
from verify_facts import norm, verify, iter_unit_records
# มาตราที่มีในไฟล์ Word ที่ผู้ใช้ส่ง แต่ยังไม่ได้นำเข้าเป็นหน่วย (ผลตรวจความครบถ้วนรอบก่อน)
MISSING_IN_UNITS = ["1", "3", "38", "4", "40", "77", "77/3", "77/4", "77/5", "78", "78/1", "78/2", "78/3", "81/2", "82", "82/10", "82/11", "82/12", "82/13", "82/17", "82/18", "82/2", "82/5", "82/6", "82/9", "83/1", "83/10", "83/2", "83/3", "83/4", "83/5", "83/6", "83/7", "83/8", "83/9", "84", "84/1", "84/2", "84/3", "84/4", "85/11", "85/12", "85/13", "85/14", "85/15", "85/16", "85/18", "85/4", "85/5", "85/6", "85/7", "85/8", "85/9", "88", "88/1", "88/2", "88/3", "88/4", "88/5", "88/6", "89/2", "90/1", "90/3", "90/4", "90/5"]
U = list(iter_unit_records(ROOT))
L1 = {u['id']: u for u in U if u['level'] == 'L1'}
L0 = [u for u in U if u['level'] == 'L0' and u.get('is_current')]
# หน่วย L1 ปัจจุบันที่ไม่มี L0 เลย (ข้อความก้อนเดียว) ใช้ตัวมันเองเป็นฐาน เพื่อให้ atom คลุมครบทุกหน่วยในฐานข้อมูล
_has0 = {c for u in L0 for c in u.get('chunks', [])}
L0 += [dict(id=u['id'], level='L0', kind='paragraph', label=u['label'], chunks=[u['id']], raw=u['raw'], text=u['raw'], is_current=True)
       for u in U if u['level'] == 'L1' and u.get('is_current') and u['id'] not in _has0]
# พจนานุกรมชื่อเอกสาร/ชนิดคำ (ใช้ชุดเดียวกับการสกัด NER รอบก่อน)
DICT={
'ผู้กระทำ/หน่วยงาน':['อธิบดีกรมสรรพากร','อธิบดี','เจ้าพนักงานสรรพากร','สรรพากรพื้นที่','สำนักงานสรรพากรพื้นที่สาขา','สำนักงานสรรพากรพื้นที่','สำนักบริหารภาษีธุรกิจขนาดใหญ่','กองบริหารภาษีธุรกิจขนาดใหญ่','กรมพัฒนาธุรกิจการค้า','กรมสรรพากร','กรมศุลกากร','กรมสรรพสามิต','รัฐมนตรี','คณะกรรมการวินิจฉัยภาษีอากร','ผู้จัดการนิติบุคคลอาคารชุด','นายทะเบียนนิติบุคคล','ผู้จัดการมรดก','ทายาท','ผู้ทอดตลาด','ตัวแทน','ผู้ซื้อสินค้า','ผู้รับบริการ','ผู้นำเข้า','ผู้ส่งออก','ผู้รับโอน','ผู้โอน','สถานทูต','สถานกงสุล','องค์การสหประชาชาติ','อิเล็กทรอนิกส์แพลตฟอร์ม'],
'ประเภทผู้ประกอบการ/ผู้ยื่น':['บุคคลธรรมดา','คณะบุคคลที่มิใช่นิติบุคคล','ห้างหุ้นส่วนสามัญ','ห้างหุ้นส่วนนิติบุคคล','บริษัท','นิติบุคคล','องค์การของรัฐบาล','สหกรณ์','มูลนิธิ','สมาคม','กิจการร่วมค้า','คนต่างด้าว','คู่สมรส','ผู้ประกอบการจดทะเบียน','ผู้ประกอบการ','กองมรดก','ผู้ประกอบการที่อยู่นอกราชอาณาจักร','สัญชาติไทย'],
'แบบ/เอกสาร':['ใบทะเบียนภาษีมูลค่าเพิ่ม','ใบทะเบียน','ใบกำกับภาษีอย่างย่อ','ใบกำกับภาษี','ใบเพิ่มหนี้','ใบลดหนี้','ใบแทนใบกำกับภาษี','ใบเสร็จรับเงิน','คำขอจดทะเบียน','แบบคำขอ','สัญญาเช่า','หนังสือยินยอม','หนังสือมอบอำนาจ','หนังสือรับรอง','หนังสือเดินทาง','ใบอนุญาตประกอบธุรกิจของคนต่างด้าว','ใบสำคัญประจำตัวคนต่างด้าว','ใบทะเบียนสมรส','ใบทะเบียนพาณิชย์','หนังสือการจัดตั้งคณะบุคคล','หนังสือตั้งตัวแทน','ทะเบียนบ้าน','แผนที่','ภาพถ่าย','เอกสารตัวจริง','บัตรประจำตัวประชาชน','รายงานภาษีซื้อ','รายงานภาษีขาย','รายงานสินค้าและวัตถุดิบ','แบบแสดงรายการภาษี','ป้ายแสดงชื่อผู้ประกอบการ'],
'สถานที่/พื้นที่':['ราชอาณาจักร','กรุงเทพมหานคร','อาคารชุด','ห้องชุด','ที่ว่าการอำเภอ','สถานประกอบการ','สำนักงานใหญ่','ที่อยู่อาศัย','เขตปลอดอากร','คลังสินค้าทัณฑ์บน','ต่างประเทศ','เว็บไซต์'],
'สถานะ/เหตุการณ์ทะเบียน':['จดทะเบียนภาษีมูลค่าเพิ่ม','ผู้ประกอบการจดทะเบียน','จดทะเบียนชั่วคราว','ถอนทะเบียน','เพิกถอน','ขีดชื่อ','เลิกประกอบกิจการ','ขอคืนภาษี','เครดิตภาษี','ภาษีขาย','ภาษีซื้อ','เดือนภาษี','วันเริ่มประกอบการ','วันที่ออกใบทะเบียน','ขายสินค้า','ให้บริการ','นำเข้า','ส่งออก','กิจการขนาดย่อม','ได้รับยกเว้น'],
}
PATTERNS={
'แบบ/เอกสาร':[(r'ภ\.?\s?พ\.?\s?\d+(?:\.\d+)?',lambda m:re.sub(r'\s','',m.group(0)).replace('ภพ','ภ.พ.') )],
'อ้างอิงกฎหมาย':[(r'มาตรา\s?\d+(?:/\d+)?(?:\s?\([^)]{1,8}\))*',lambda m:re.sub(r'\s+',' ',m.group(0)).strip()),(r'ฉบับที่\s?\d+',lambda m:re.sub(r'\s+',' ',m.group(0))),(r'ข้อ\s?\d+(?:/\d+)?',lambda m:re.sub(r'\s+',' ',m.group(0))),(r'ส่วน\s?\d+',lambda m:m.group(0))],
'ระยะเวลา':[(r'(?:หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|สิบห้า|สามสิบ|หกสิบ|เก้าสิบ|\d+)\s?(?:วันทำการ|วัน|เดือน|ปี)(?:\s?(?:นับแต่|ภายใน|ก่อน|ติดต่อกัน))?',lambda m:re.sub(r'\s+',' ',m.group(0)).strip())],
'จำนวนเงิน/อัตรา':[(r'ร้อยละ\s?[\d.]+',lambda m:re.sub(r'\s+',' ',m.group(0))),(r'[\d,]+(?:\.\d+)?\s?บาท(?:ต่อปี)?',lambda m:re.sub(r'\s+',' ',m.group(0))),(r'(?:หนึ่งพัน|สองพัน|ห้าพัน|หนึ่งหมื่น|หนึ่งแสน|หนึ่งล้าน)\s?บาท',lambda m:m.group(0))],
}

# ---------- เครื่องหมายบทบาท ----------
TH=r'[฀-๿]'
MARK=[ # (role, regex)  — เรียงตามความสำคัญเมื่อซ้อนกัน
 ('ข้อยกเว้น', r'เว้นแต่|ทั้งนี้\s?ไม่รวมถึง|ไม่รวมถึง'),
 ('เงื่อนไข',  r'(?:ในกรณีที่|กรณีที่|ในกรณี|กรณี|ถ้า|หากว่า|หาก|ในเมื่อ|เมื่อ)(?!ไร)'),
 ('ผล/สถานะ', r'ให้ถือว่า|ให้ถือเป็น|ให้ถือ|ถือว่า|ไม่ออกใบทะเบียน|ไม่ให้เจ้าพนักงาน|(?<!ที่)ได้รับยกเว้น|ให้ได้รับยกเว้น'),
 ('ข้อกำหนด', r'(?<!ผู้)(?<!บังคับ)(?<!ที่)(?<!ซึ่ง)(?<!ได้)(?:ต้อง|มีสิทธิ|ห้ามมิให้|ห้าม|ไม่ให้)|(?<!ผู้)(?<!การ)(?<!ซึ่ง)(?<!ที่)ให้(?!บริการ|เช่า|ความ|หมาย|แก่|กับ|คำปรึกษา|ใช้|ไว้|สิทธิ(?!ยื่น)|ยืม|กู้)'),
 ('ระยะเวลา',  r'(?:ภายใน|นับแต่|ตั้งแต่วันที่|ไม่เกิน|ไม่น้อยกว่า|เป็นเวลา)(?=.{0,22}?(?:วัน|เดือน|ปี|ทำการ))|ก่อน(?=วัน|การ|ที่|ออก|เริ่ม)|ภายหลัง|ในวันที่'),
 ('สถานที่/ช่องทาง', r'(?<![ก-๙])ณ\s?(?=[ก-๙])|ที่ว่าการอำเภอ|ผ่านระบบ|ผ่านทาง|ผ่านกรม|ผ่านเว็บไซต์'),
]
VERBS=r'แนบ|ยื่น|ติด|ออก|จัดทำ|อัปโหลด|แสดง|ส่งมอบ|เก็บ|แจ้ง|คืน|เสีย|ชำระ|เรียกเก็บ|มี|ได้|เป็น|ถอน|เพิกถอน|ขีดชื่อ|พิมพ์|ลงรายการ|คำนวณ|นำส่ง|ตรวจสอบ|รับ|ถือ'
SUBJ=r'^(?:ผู้ประกอบการจดทะเบียน|ผู้ประกอบการ|เจ้าพนักงาน[ก-๙]{0,8}|อธิบดี[ก-๙]{0,6}|บุคคล[ก-๙]{0,8}|นิติบุคคล|ตัวแทน|ผู้[ก-๙]{2,14})'
ENUM=r'^\s*(?:(?:ข้อ|มาตรา)\s?\d+(?:/\d+)?\s*)?(?:\(\d+(?:/\d+)?\)|\([ก-ฮ]\))?\s*(?:\((?:\d+|[ก-ฮ])\)\s*)?'
def refs_in(t):
    out=[]
    for m in re.finditer(r'(?:ตาม)?มาตรา\s?(\d+(?:/\d+)?)(?:\s?\(([^)]{1,6})\))?',t): out.append(('มาตรา',m.group(1),m.group(0)))
    for m in re.finditer(r'ม\.\s?(\d+(?:/\d+)?)',t): out.append(('มาตรา',m.group(1),m.group(0)))
    for m in re.finditer(r'(?:ตาม)?ข้อ\s?(\d+(?:/\d+)?)(?:\s?\(([^)]{1,6})\))?',t): out.append(('ข้อ',m.group(1),m.group(0)))
    for m in re.finditer(r'ตาม\s?\((\d+|[ก-ฮ])\)(?:\s?ถึง\s?\((\d+|[ก-ฮ])\))?',t): out.append(('อนุข้อ',m.group(1)+('-'+m.group(2) if m.group(2) else ''),m.group(0)))
    for m in re.finditer(r'วรรค(?:หนึ่ง|สอง|สาม|สี่|ท้าย)',t): out.append(('วรรค',m.group(0),m.group(0)))
    return out
def segment(raw):
    t=raw
    m=re.match(ENUM,t); s0=m.end() if m else 0
    marks=[]
    for role,rx in MARK:
        for mm in re.finditer(rx,t):
            if mm.start()>=s0: marks.append((mm.start(),mm.end(),role))
    marks.sort(key=lambda x:(x[0],-(x[1]-x[0])))
    # ตัดเครื่องหมายที่ทับกัน
    keep=[];last_end=-1
    for a,b,r in marks:
        if a<last_end: continue
        keep.append((a,b,r)); last_end=b
    k2=[]
    for i,(a,b,r) in enumerate(keep):
        if r=='ข้อกำหนด' and t[a:b]=='ให้' and i+1<len(keep) and keep[i+1][2]=='ข้อกำหนด' and keep[i+1][0]-a<60: continue
        k2.append((a,b,r))
    keep=k2
    cuts=[(a,r) for a,b,r in keep]
    segs=[];pos=s0;role='ผู้กระทำ/บริบท'
    for a,r in cuts:
        if a>pos and t[pos:a].strip(): segs.append([pos,a,role])
        elif a>pos: pass
        pos=a; role=r
    if len(t)>pos and t[pos:].strip(): segs.append([pos,len(t),role])
    out=[list(x) for x in segs]
    # รวมช่วงติดกันที่บทบาทเดียวกัน และลบช่วงว่าง
    res=[]
    for a,b,r in out:
        if not t[a:b].strip(): continue
        if res and res[-1][2]==r and res[-1][1]==a: res[-1][1]=b
        else: res.append([a,b,r])
    return res
def modality(text):
    for k,v in [('ห้ามมิให้','ข้อห้าม'),('ไม่ให้','ข้อห้าม'),('ห้าม','ข้อห้าม'),('มีสิทธิ','สิทธิ'),('ต้อง','ภาระผูกพัน'),('ให้','คำสั่ง/หน้าที่')]:
        if text.strip().startswith(k): return v
    return ''
# ---------- ผูก L0 -> L1 ----------
def parent_unit(u):
    rn=norm(u['raw'])
    ch=[c for c in u['chunks'] if c in L1]
    for c in ch:
        if rn[:60] in norm(L1[c]['text']): return c
    return ch[0] if ch else u.get('parent')
# ---------- แปลงอ้างอิงเป็นรหัสหน่วย ----------
rc_ids=[i for i in L1 if i.startswith('RC_S') and L1[i].get('is_current')]
ann_ids=[i for i in L1 if i.startswith('VAT') and L1[i].get('is_current')]
miss_src=set(MISSING_IN_UNITS)
def resolve(kind,num,ctx_ann):
    if kind=='มาตรา':
        pre='RC_S'+num.replace('/','_')
        hit=[i for i in rc_ids if i==pre or i.startswith(pre+'_') and (len(i)==len(pre)+2)]
        hit=[i for i in rc_ids if i==pre or re.fullmatch(re.escape(pre)+r'_[A-D]',i)]
        if hit: return hit,''
        return [],('มีในไฟล์ Word แต่ยังไม่มีหน่วย' if num in miss_src else 'ไม่พบในฐานข้อมูลและไฟล์ที่ส่งมา')
    if kind=='ข้อ' and ctx_ann:
        n=num.split('/')
        key=f'VAT{ctx_ann}_ART_'+(n[0].zfill(2)+('_'+n[1] if len(n)>1 else ''))
        hit=[i for i in ann_ids if i==key or re.fullmatch(re.escape(key)+r'_[A-D]',i)]
        return hit,('' if hit else 'ไม่พบหน่วย')
    return [],''
def ann_of(uid):
    m=re.match(r'VAT(\d+)',uid); return m.group(1) if m else None
# ---------- สร้าง atoms ----------
def ner(text):
    tn=norm(text); out={}
    for typ,terms in DICT.items():
        vs=[t for t in sorted(terms,key=len,reverse=True) if norm(t) in tn]
        vs=[v for v in vs if not any(v!=w and v in w for w in vs)]
        if vs: out[typ]=vs
    for typ,pats in PATTERNS.items():
        for rx,fn in pats:
            for m in re.finditer(rx,text):
                v=fn(m)
                if v and v not in out.setdefault(typ,[]): out[typ].append(v)
    return {k:v for k,v in out.items() if v}

# ---------- ลิงก์ลงข้อย่อย: "มาตรา 81 (1) (ก) ถึง (ฉ)" -> L0 RC/81/1/ก..ฉ ----------
TH_ORDER = 'กขคงจฉชซฌญฎฏฐฑฒณดตถทธน'
L0IDS = {u['id'] for u in L0}
def sub_targets(text):
    out = {}
    for m in re.finditer(r'มาตรา\s?(\d+(?:/\d+)?)\s?\((\d+)\)\s?\(([ก-ฮ])\)(?:\s?ถึง\s?\(([ก-ฮ])\))?', text):
        num, item, a, b = m.group(1), m.group(2), m.group(3), m.group(4)
        if a not in TH_ORDER or (b and b not in TH_ORDER): continue
        letters = TH_ORDER[TH_ORDER.index(a):TH_ORDER.index(b) + 1] if b else a
        pre = 'RC/' + num.replace('/', '_') + '/' + item + '/'
        ids = [pre + c for c in letters if pre + c in L0IDS]
        if ids: out.setdefault(num, []).extend(ids)
    return out
ROLE_NODE={'วัตถุ/เอกสาร':'เอกสารหลักฐานที่ใช้ยื่นคำขอ','ระยะเวลา':'กำหนดเวลายื่นคำขอจดทะเบียน'}

# เอกสารภาษี/รายงาน ไม่ใช่หลักฐานประกอบคำขอจดทะเบียน -> ไม่ให้ node 'เอกสารหลักฐานที่ใช้ยื่นคำขอ'
NON_REG_DOCS = ('ใบกำกับภาษี', 'ใบเพิ่มหนี้', 'ใบลดหนี้', 'ใบแทนใบกำกับภาษี', 'ใบเสร็จรับเงิน', 'รายงานภาษีซื้อ', 'รายงานภาษีขาย', 'รายงานสินค้าและวัตถุดิบ', 'แบบแสดงรายการภาษี')

def build(reg_units):
    """reg_units = dict หน่วย L1 -> เซตเอนทิตีของข้อเท็จจริงกลุ่มตอบในหน่วยนั้น (หรือ set ของหน่วย: ไม่ตรวจเอนทิตี); คืน (atoms, relations)
    node ตามบทบาท (ระยะเวลา/เอกสาร) ใส่เฉพาะเมื่อหน่วยแม่มีข้อเท็จจริงเรื่องนั้นจริง"""
    atoms = []; rels = []
    unit_ents = reg_units if isinstance(reg_units, dict) else None
    def has(pu, ent): return pu in reg_units and (unit_ents is None or ent in unit_ents[pu])
    for u in sorted(L0,key=lambda x:x['id']):
        raw=u['raw']; pu=parent_unit(u); ctx=ann_of(pu or '')
        segs=segment(raw)
        ids=[]
        if len(segs)==1 and segs[0][2]=='ผู้กระทำ/บริบท' and u['kind'] in ('item','clause'): segs[0][2]='รายการ (ข้อย่อยของข้อแม่)'
        for i,(a,b,role) in enumerate(segs,1):
            text=raw[a:b].strip()
            if not text: continue
            aid=f"{u['id']}.a{i}"; ids.append((aid,role,a,b))
            nodes=sorted(n for n in E.ENTITIES if any(norm(x) in norm(text) for x in E.tag_aliases(n) if x not in E.QUERY_IGNORE_ALIASES))
            if role in ROLE_NODE and has(pu, ROLE_NODE[role]) and ROLE_NODE[role] not in nodes and (role!='ระยะเวลา' or re.search(r'วัน|เดือน|ปี',text)): nodes.append(ROLE_NODE[role]); basis='บทบาท'
            refs=[]
            for kind,num,txt in refs_in(text):
                tgt,why=resolve(kind,num,ctx); refs.append(dict(kind=kind,ref=txt,number=num,targets=tgt,status=('พบ' if tgt else why)))
            st=sub_targets(text)
            for r in refs:
                if r['kind']=='มาตรา' and r['number'] in st: r['atom_targets']=st[r['number']]
            atoms.append(dict(atom_id=aid,l0=u['id'],l1=pu,label=u['label'],kind=u['kind'],role=role,modality=modality(text) if role=='ข้อกำหนด' else '',text=text,start=a,end=b,nodes=nodes,ner=ner(text),refs=refs))
            # ชั้นย่อยสุด: ชื่อเอกสาร/แบบ ในข้อความ (ข้อความย่อยตรงตัวอักษร)
            if role in ('ข้อกำหนด','เงื่อนไข','รายการ (ข้อย่อยของข้อแม่)'):
                used=[];dn=0
                terms=[t for t in DICT['แบบ/เอกสาร'] if t!='ภาพถ่าย']
                for term in sorted(terms,key=len,reverse=True):
                    for mm in re.finditer(re.escape(term),text):
                        if any(not(mm.end()<=x or mm.start()>=y) for x,y in used): continue
                        st=mm.start()
                        pm=re.search(r'ภาพถ่าย\s?$',text[:st])
                        if pm: st=pm.start()
                        used.append((st,mm.end()))
                for mm in re.finditer(r'ภ\.?\s?พ\.?\s?\d+(?:\.\d+)?',text):
                    if not any(not(mm.end()<=x or mm.start()>=y) for x,y in used): used.append((mm.start(),mm.end()))
                for x,y in sorted(used):
                    dn+=1; cid=f"{aid}.d{dn}"; sub=text[x:y]
                    atoms.append(dict(atom_id=cid,l0=u['id'],l1=pu,label=u['label'],kind=u['kind'],role='เอกสาร/แบบ (ระดับชื่อ)',modality='',text=sub,start=a+(len(raw[a:b])-len(raw[a:b].lstrip()))+x,end=a+(len(raw[a:b])-len(raw[a:b].lstrip()))+y,nodes=sorted({ROLE_NODE['วัตถุ/เอกสาร']} if pu in reg_units and not sub.startswith(NON_REG_DOCS) else set()),ner={'แบบ/เอกสาร':[sub]},refs=[],parent_atom=aid))
                    rels.append((cid,'part_of',aid,''))
        for j,(aid,role,a,b) in enumerate(ids):
            # ความสัมพันธ์ภายใน
            if role=='เงื่อนไข':
                nxt=[x for x in ids[j+1:] if x[1] in ('ข้อกำหนด','ผล/สถานะ')]
                if nxt: rels.append((aid,'condition_of',nxt[0][0],''))
                else:
                    prv=[x for x in ids[:j] if x[1] in ('ข้อกำหนด','ผล/สถานะ')]
                    if prv: rels.append((aid,'condition_of',prv[-1][0],''))
            elif role=='ข้อยกเว้น':
                prv=[x for x in ids[:j] if x[1] in ('ข้อกำหนด','ผล/สถานะ')]
                if prv: rels.append((aid,'exception_of',prv[-1][0],''))
            elif role in ('วัตถุ/เอกสาร',):
                prv=[x for x in ids[:j] if x[1]=='ข้อกำหนด']
                if prv: rels.append((aid,'object_of',prv[-1][0],''))
            elif role in ('ระยะเวลา','สถานที่/ช่องทาง'):
                prv=[x for x in ids[:j] if x[1]=='ข้อกำหนด']
                if prv: rels.append((aid,'modifies',prv[-1][0],''))
        if u['kind']=='item' or u['kind']=='clause':
            par=u['id'].rsplit('/',1)[0]
            rels.append((u['id'],'item_of',par,''))
    for a in atoms:
        for r in a['refs']:
            rels.append((a['atom_id'],'refers_to',','.join(r['targets']) if r['targets'] else r['ref'],r['status']))
    return finalize(atoms, rels, reg_units)

def finalize(atoms, rels, reg_units):
    # ชื่อเอกสารระดับชื่อที่ซ้อนอยู่ในอีกชื่อหนึ่งของ atom แม่เดียวกัน -> ตัดทิ้ง
    byp = collections.defaultdict(list)
    for a in atoms:
        if a.get('parent_atom'): byp[a['parent_atom']].append(a)
    drop = set()
    for ch in byp.values():
        for a in ch:
            if any(b is not a and a['text'] in b['text'] and (len(b['text']) > len(a['text']) or b['atom_id'] < a['atom_id']) for b in ch): drop.add(a['atom_id'])
    atoms = [a for a in atoms if a['atom_id'] not in drop]
    rels = [r for r in rels if r[0] not in drop and r[2] not in drop]
    for a in atoms:                      # ตัดคำเชื่อมท้าย atom
        if a.get('parent_atom'): continue
        t = re.sub(r'\s*(และ|หรือ|,|;)\s*$', '', a['text']).strip()
        if t != a['text']: a['text'] = t; a['end'] = a['start'] + len(t)
    for a in atoms:
        a['id'] = a['atom_id']; a['unit_id'] = a['l1']; a['reviewed'] = False
        a['group'] = '' if a['l1'] in reg_units else 'reference'     # หน่วยที่ไม่มีข้อเท็จจริงกลุ่มตอบ = อ้างอิง (ไม่ใช้ตอบ)
    return atoms, rels

def check(atoms):
    """คืนรายการข้อผิดพลาด: atom ต้องเป็นข้อความย่อยของ L0 แม่, รหัสไม่ซ้ำ"""
    L0by = {u['id']: norm(u['raw']) for u in L0}; errs = []; seen = set()
    for a in atoms:
        if a['atom_id'] in seen: errs.append('รหัสซ้ำ ' + a['atom_id'])
        seen.add(a['atom_id'])
        if a['l0'] not in L0by or norm(a['text']) not in L0by[a['l0']]: errs.append('ไม่ตรงตัวบท ' + a['atom_id'])
    return errs

def coverage(atoms):
    """สัดส่วนเนื้อหาของแต่ละ L0 ที่ atom ชั้นบนคลุม (ไม่นับเลขลำดับ ข้อ/มาตรา/(1)/(ก) และคำเชื่อม และ/หรือ)"""
    out = {}
    for u in L0:
        raw = u['raw']; m = [0] * len(raw)
        for a in atoms:
            if a['l0'] == u['id'] and not a.get('parent_atom'):
                for i in range(a['start'], min(a['end'], len(m))): m[i] = 1
        unc = ''.join(c for c, x in zip(raw, m) if not x)
        unc = re.sub(r'(?:ข้อ|มาตรา)\s?\d+(?:/\d+)?|\((?:\d+(?:/\d+)?|[ก-ฮ])\)|และ|หรือ', '', unc)
        out[u['id']] = 1 - len(norm(unc)) / max(1, len(norm(raw)))
    return out

def entity_hits_of(f):
    t = norm(f['subject'] + f['relation'] + f['object'])
    return [n for n in E.ENTITIES if any(norm(a) in t for a in E.tag_aliases(n))]

def load_or_build(reg_units=None):
    """ใช้ในการสร้างกราฟ: อ่านข้อเท็จจริงจากไฟล์ facts ผ่าน verify() เพื่อหา reg_units แล้วสร้าง atom"""
    if reg_units is None:
        facts, errs = verify()
        reg_units = collections.defaultdict(set)
        for f in facts:
            if f.get('group') != 'reference': reg_units[f['unit_id']].update(entity_hits_of(f))
    return build(reg_units)

def write(atoms, path=None):
    path = path or os.path.join(ROOT, 'data', 'atoms.jsonl')
    with open(path, 'w', encoding='utf-8') as f:
        for a in atoms: f.write(json.dumps({k: v for k, v in a.items()}, ensure_ascii=False) + '\n')
    return path

if __name__ == '__main__':
    atoms, rels = load_or_build()
    errs = check(atoms); cov = coverage(atoms)
    if errs: raise SystemExit('atom ไม่ผ่านการตรวจ:\n' + '\n'.join(errs[:10]))
    write(atoms)
    print(f'atom {len(atoms)} · ความสัมพันธ์ {len(rels)} · คลุม≥99%: {sum(1 for c in cov.values() if c >= 0.99)}/{len(cov)}', dict(collections.Counter(a['role'] for a in atoms)))
