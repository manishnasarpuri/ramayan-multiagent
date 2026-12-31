# Counts for the search as built, with different limits. No language model.
import pickle,json,re,sys
from collections import Counter
from ramayana_rag.config.settings import Settings
from ramayana_rag.retrieval import hierarchical as h
from ramayana_rag.indexing.parent_store import JsonParentStore
sys.path.insert(0,"data/experiments/hierarchical"); from variants import need_ok
S=Settings(); R=pickle.load(open("data/experiments/hierarchical/real.pkl","rb"))
def searcher(words,cap):
    s=object.__new__(h.HierarchicalSearch); s._parents=JsonParentStore(S.index_dir/"parents.json"); s._titles={}; s._words,s._chapter_words=words,cap; return s
def run(words,cap,parts=True):
    s=searcher(words,cap); o={}
    for x in R:
        if x["off"]: continue
        ids={i.chunk_id for i in s.collect(x["looks"] if parts else x["looks"][:1])}; o[x["question"]]=(x["set"],x["type"],[need_ok(p,ids) for p in x["need"]])
    return o
def line(name,o): print(f"{name:38}"," | ".join(f"{st} {sum(all(m) for s,_,m in o.values() if s==st)}/{n} ({sum(sum(m) for s,_,m in o.values() if s==st)}/{sum(len(m) for s,_,m in o.values() if s==st)})" for st,n in Counter(s for s,_,_ in o.values()).items()))
if __name__=="__main__":
    for parts in (True,False):
        for w,c in ((6000,900),(6000,1200),(7000,1200),(8000,900),(8000,1200)): line(f"{w} words, {c} a chapter{'' if parts else ', no parts'}",run(w,c,parts))
    for q,(s,t,m) in run(8000,1200).items():
        if not all(m): print("missing",s,t,q[:90])
    print("seconds per question:",sorted(round(x["seconds"],1) for x in R)[len(R)//2])
    s=searcher(8000,1200); L=[sum(len(i.text)+90 for i in s.collect(x["looks"])) for x in R]; print("longest prompt, tokens at 3 letters each:",max(L)//3)
