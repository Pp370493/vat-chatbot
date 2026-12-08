import json,sys,subprocess
S='/tmp/claude-0/-home-user/50b145ec-8d6c-5baf-a286-1e13248ed4c3/scratchpad/';H='/home/user/vat-chatbot/graphrag/'
sys.path.insert(0,H)
Q=json.load(open(S+'q.json',encoding='utf-8'))['Q']
open(S+'run_det.js','w').write(open(S+'run_js.js').read().replace("res[q]=[r.in_scope,r.facts.map(f=>f.id),r.details?Object.keys(r.details).length:0]","res[q]=[r.in_scope,r.facts.map(f=>f.id),r.details,r.atoms]"))
subprocess.run(['node',S+'run_det.js',S+'data_after.json',S+'q.json',S+'js_det.json',H+'standalone_core.js'],check=True)
js=json.load(open(S+'js_det.json',encoding='utf-8'))
from query import GraphRAG
G=GraphRAG(use_vectors=False); ok=0;nd=0;na=0
for q in Q:
    r=G.ask(q); j=js[q]
    same=json.dumps(r['details'],sort_keys=True,ensure_ascii=False)==json.dumps(j[2],sort_keys=True,ensure_ascii=False)
    ok+=same; nd+=bool(r['details']); na+=bool(r['atoms'])
    if not same: print('ต่าง',q[:40],list(r['details'])[:3],list(j[2])[:3])
print('details Python=JS',ok,'/',len(Q),'| มี details',nd,'| มี fallback atom',na)
