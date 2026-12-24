# Does the built search give what the saved test said? A sample, plus the two questions changed by the last rule. No language model.
import sys; sys.path.insert(0,"data/experiments/hierarchical")
import scenes; from score import *
from ramayana_rag.bootstrap import build_search; from ramayana_rag.retrieval.parts import divide
s=build_search(Settings()); Q=[x for x in R if not x["off"]]; new=[x for x in Q if len(divide(x["question"]))==1]
old=scenes.run2(8000,1200,.2,True); same=0
for x in Q[::12]+new:
    ids={h.chunk_id for h in s.collect([s.look(q) for q in [x["question"],*divide(x["question"])]])}; m=[need_ok(p,ids) for p in x["need"]]; o=old[x["question"]][2]; same+=m==o
    if m!=o or x in new: print("rule" if x in new else "DIFF",x["question"][:70],"before",o,"now",m)
print("same",same,"of",len(Q[::12]+new))
