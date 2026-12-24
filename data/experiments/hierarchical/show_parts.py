import json
from ramayana_rag.retrieval.parts import divide
for s in ("gold","holdout","unseen"):
    for x in json.load(open(f"data/eval/{s}.json")):
        p=divide(x["question"])
        if p: print(s[0],x["question"][:60],"=>",p)
