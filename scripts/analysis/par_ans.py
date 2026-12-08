import json,sys,re,subprocess
H='/home/user/vat-chatbot/graphrag/';S='/tmp/claude-0/-home-user/50b145ec-8d6c-5baf-a286-1e13248ed4c3/scratchpad/'
sys.path.insert(0,H); sys.path.insert(0,S)
C=json.load(open(H+'tests/scope_cases.json',encoding='utf-8'))
import q40, q40r2, q60
Q40=[q for v in q40.Q.values() for q in v]+[q for _,q,_ in q40r2.CAT3]+[q for _,_,q in q40r2.CAT4]+[d['q'] for L in (q60.C1,q60.C2,q60.C3,q60.C4) for d in L]
Q=Q40+C['in_scope']+C['out_of_scope'][:10]+["ถ้าประกอบกิจการขายปุ๋ย ต้องยื่นคำขอจดทะเบียนอะไรบ้าง และเงื่อนไขในการยื่น","ขายพืชผลทางการเกษตรต้องจดทะเบียนไหม","ผู้ประกอบการหมายความว่าอย่างไร","จดทะเบียนผ่านอินเทอร์เน็ตต้องแนบเอกสารอะไร"]
HQ=[c['q'] for c in json.load(open(H+'tests/heldout_cases.json',encoding='utf-8'))['cases']]
Q=Q+HQ
CH=[None,'57','159','234']
html=open(H+'graphrag_standalone.html',encoding='utf-8').read()
open(S+'data_ans.json','w',encoding='utf-8').write(re.search(r'DATA=(\{.*?\});\s*\n',html,re.S).group(1))
open(S+'run_ans.js','w').write("""const fs=require('fs');const core=fs.readFileSync(process.argv[4],'utf8').split('if (typeof module')[0];
const G=new Function(core+';return GraphRAGCore;')();const C=G(JSON.parse(fs.readFileSync(process.argv[2],'utf8')));
const job=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));const o=job.map(([q,c])=>{const p=C.answer(q,c);return [p.status,p.mode,p.steps.map(s=>s.facts.map(f=>f.id)),p.text]});
fs.writeFileSync(process.argv[5],JSON.stringify(o));""")
job=[[q,c] for q in Q for c in CH]
json.dump(job,open(S+'job.json','w',encoding='utf-8'),ensure_ascii=False)
subprocess.run(['node',S+'run_ans.js',S+'data_ans.json',S+'job.json',H+'standalone_core.js',S+'js_ans.json'],check=True)
js=json.load(open(S+'js_ans.json',encoding='utf-8'))
from query import GraphRAG
G=GraphRAG(use_vectors=False);bad=0;cnt=collections=__import__('collections').Counter()
for (q,c),j in zip(job,js):
    p=G.answer(q,c); py=[p['status'],p['mode'],[[f['id'] for f in s['facts']] for s in p['steps']],p['text']]
    cnt[(p['status'],p['mode'])]+=1
    if py!=j: bad+=1; print('ต่าง',q[:35],c,py[:3],j[:3])
print('Python=JS',len(job)-bad,'/',len(job)); print(cnt)
