# Which paragraphs today's search (three model calls) puts in the prompt, from the saved searches of 2026-12-23.
import sys; sys.path[:0]=["scratch","src"]
from var_order import *
def look(s,qs,k):
    s._cited,s._ways={}, {}; return [s._look(q,k) for q in qs]
OS._look_all=look; OS._report=lambda *a:None; OS._name=lambda s,p:p
D={x["question"]:sorted(ids(x,"notes first")) for x in C}; json.dump(D,open(sys.argv[1],"w"))
for st in ("gold","holdout","unseen"): m=[all(need_ok(p,set(D[x["question"]])) for p in x["need"]) for x in C if x["set"]==st]; print(st,sum(m),len(m))
