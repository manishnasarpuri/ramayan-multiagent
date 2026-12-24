# Does a chapter deserve points when its neighbours fit? Search only, no language model. Setting chosen on gold, looked at on the other sets.
import sys; sys.path.insert(0,"data/experiments/hierarchical")
from score import *
import dataclasses
ALL=set(json.load(open(S.index_dir/"parents.json")))
def smooth(order,a):
    p={c:1/(10+n) for n,c in enumerate(order[:40])}; q=dict(p)
    for c,v in p.items():
        k,n=c.rsplit(" ",1)
        for d in (-1,1):
            m=f"{k} {int(n)+d}"
            if m in ALL: q[m]=q.get(m,0)+a*v
    return sorted(q,key=lambda c:-q[c])
def run2(words,cap,a,parts):
    s=searcher(words,cap); o={}
    for x in R:
        if x["off"]: continue
        L=[dataclasses.replace(l,chapters=smooth(l.chapters,a)) for l in (x["looks"] if parts else x["looks"][:1])]
        ids={i.chunk_id for i in s.collect(L)}; o[x["question"]]=(x["set"],x["type"],[need_ok(p,ids) for p in x["need"]])
    return o
if __name__=="__main__":
    for parts in (True,False):
        for w,c in ((8000,1200),(8000,900),(7000,900),(6000,900)):
            for a in (0,.2,.35,.5,.7,1): line(f"{w}/{c} scene {a} {'parts' if parts else 'one search'}",run2(w,c,a,parts))
