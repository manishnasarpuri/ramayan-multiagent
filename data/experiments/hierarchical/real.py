# The new search as built, on every test question: which of the needed paragraphs would Gemma read? No language model.
import json,time,pickle,sys
from pathlib import Path
from ramayana_rag.bootstrap import build_search
from ramayana_rag.config.settings import Settings
from ramayana_rag.retrieval.parts import divide
D=Path("data/experiments/hierarchical"); s=build_search(Settings()); out=[]; print("ready",flush=True)
Q=[(st,x) for st in ("gold","holdout","unseen") for x in json.load(open(f"data/eval/{st}.json"))]
for k,(st,x) in enumerate(Q):
    t=time.time(); looks=[s.look(q) for q in [x["question"],*divide(x["question"])]]
    out.append(dict(set=st,question=x["question"],type=x["type"],need=x["supporting_passage_ids"],off=bool(x.get("expect_not_in_text")),looks=looks,seconds=time.time()-t))
    if k%10==9 or k==len(Q)-1: pickle.dump(out,open(D/"real.pkl","wb")); print(k+1,"of",len(Q),st,round(out[-1]["seconds"],1),flush=True)
