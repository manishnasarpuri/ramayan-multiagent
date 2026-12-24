# The same pairs for the reranker: search by search, or all searches together, with different batch sizes. No language model.
import time,torch
from ramayana_rag.bootstrap import build_search
from ramayana_rag.config.settings import Settings
from ramayana_rag.retrieval.parts import divide
s=build_search(Settings()); m=s._reranker._model; calls=[]; f=s._reranker.score
def rec(q,t): calls.append([(q,x) for x in t]); return f(q,t)
s._reranker.score=rec; q="How do Sita and Lakshmana each persuade Rama to let them go into exile with him?"
for x in [q,*divide(q)]: s.look(x)
P=[p for c in calls for p in c]; print(len(calls),"calls",[len(c) for c in calls],"pairs",len(P))
def run(name,groups,b):
    torch.mps.synchronize(); t=time.time(); r=[float(z) for g in groups for z in m.predict(g,batch_size=b)]; d=time.time()-t; print(f"{name:26} batch {b:3} {d:5.2f} s",flush=True); return r
base=run("one search after another",calls,32)
for b in (8,16,32,64,128):
    for n,g in (("one after another",calls),("all together",[P])):
        r=run(n,g,b); 
    print("   largest difference in a score",round(max(abs(x-y) for x,y in zip(r,base)),4))
