import sys; sys.path.insert(0,"data/experiments/hierarchical")
from variants import *
D=json.load(open("data/experiments/hierarchical/today.json")); A=dict(chapter=1,card=1,title=.5,sec=1,fact=1,note=.5,section=.5,word=.5)
t={}; h={}
for x in F:
    if x["question"] not in D: print("no baseline",x["question"][:60]); continue
    a=[need_ok(p,set(D[x["question"]])) for p in x["need"]]; o=chapters(x,A); b=[need_ok(p,read(x,o,cap=1200)) for p in x["need"]]
    t.setdefault(x["set"],[]).append(all(a)); h.setdefault(x["set"],[]).append(all(b))
    if all(a)!=all(b): print("today" if all(a) else "HIER ",x["type"],"|",x["question"][:90],"| missing",[(p,o.index(p.split(":")[0])+1 if p.split(":")[0] in o else "-") for p,m in zip(x["need"],b if all(a) else a) if not m][:4])
print({k:(sum(t[k]),sum(h[k]),len(t[k])) for k in t})
