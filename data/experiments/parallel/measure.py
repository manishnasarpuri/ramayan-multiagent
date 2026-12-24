# Where does a two-sided search spend its time, and what do threads bring? No language model.
import time,threading
from concurrent.futures import ThreadPoolExecutor
from ramayana_rag.bootstrap import build_search
from ramayana_rag.config.settings import Settings
from ramayana_rag.retrieval.parts import divide
s=build_search(Settings()); spent={}; lock=threading.Lock()
def timed(o,name):
    f=getattr(o,name)
    def g(*a,**k):
        with lock:
            t=time.time(); r=f(*a,**k); spent[name]=spent.get(name,0)+time.time()-t; return r
    setattr(o,name,g)
timed(s._embedder,"embed"); timed(s._reranker,"score")
Q=["How do Sita and Lakshmana each persuade Rama to let them go into exile with him?","How do Lakshmana and Bharata each react to Rama's exile?","What does Ravana promise Maricha for his help, and what does he threaten if Maricha refuses?"]
s.look("Who is Rama?")
for q in Q:
    qs=[q,*divide(q)]; spent.clear(); t=time.time(); a=[s.look(x) for x in qs]; one=time.time()-t; d=dict(spent)
    t=time.time()
    with ThreadPoolExecutor(3) as p: b=list(p.map(s.look,qs))
    par=time.time()-t; print(len(qs),"searches | one after the other",round(one,2),{k:round(v,2) for k,v in d.items()},"| threads, models locked",round(par,2),"| same result",[x.chapters for x in a]==[x.chapters for x in b])
