import sys,json,collections,os;sys.path.insert(0,'/home/user/vat-chatbot/graphrag');sys.path.insert(0,'/tmp/claude-0/-home-user/50b145ec-8d6c-5baf-a286-1e13248ed4c3/scratchpad')
import evalsets as E
import query as _q, os as _o
_q.HYBRID_E5_WEIGHT=float(_o.environ.get('HW','0'))
for _k in ('ANN_MARGIN','WEAK_SCORE'):
    if _o.environ.get(_k): setattr(_q,_k,float(_o.environ[_k]))
from query import GraphRAG
E.G=GraphRAG(use_vectors=os.environ.get('VEC')=='1')
print('vectors',E.G.emb is not None)
T='/home/user/vat-chatbot/graphrag/tests/'
out={}
out['dev60']=[dict(x,set='dev60') for x in E.sets60()]
out['r2']=[dict(x,set='r2') for x in E.setsR2()]
out['held30']=E.heldout()
for f,n in (('paraphrase_cases.json','P40'),('paraphrase_heldout.json','PH20'),('paraphrase_heldout2.json','PH2')):
    rs=[]
    for c in json.load(open(T+f,encoding='utf-8'))['cases']:
        cat=c['cat'] if c['cat'] in '14' else '2'
        r=E.run(c['q'],c['ch'],c['keys'],cat); r['set']=n; rs.append(r)
    out[n]=rs
json.dump(out,open(sys.argv[1],'w',encoding='utf-8'),ensure_ascii=False)
for k,rs in out.items():
    sc=[x for x in rs if x['ok'] is not None]
    print(k,'ผ่าน',sum(1 for x in sc if x['ok']),'/',len(sc), {c:f"{sum(1 for x in sc if x['cat'][0]==c and x['ok'])}/{sum(1 for x in sc if x['cat'][0]==c)}" for c in sorted({x['cat'][0] for x in sc})},flush=True)
