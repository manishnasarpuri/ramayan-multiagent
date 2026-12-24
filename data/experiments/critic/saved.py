# The critic on every answer saved on 2026-12-23 and today: what would it change? To be judged by hand against the book.
import json,re,glob
from ramayana_rag.agents.critic import CriticAgent,_QUOTATION,_SAYS,_SENTENCE
t=json.load(open("data/index_sections/parents.json")); c=CriticAgent(t.get); T={}
for f in glob.glob("../Ramayan RAG system/data/experiments/2026-12-23/*/ans_*.json"):
    for q,v in json.load(open(f)).items():
        for k,x in v.items():
            if isinstance(x,dict) and x.get("text"): T[x["text"]]=q
for f in glob.glob("data/experiments/parallel/*.txt"): T[open(f).read()]=f
known=quoted=0; seen=set()
for a in T:
    for l in a.splitlines():
        for s in _SENTENCE.split(l):
            m=_QUOTATION.search(s)
            if m and _SAYS.search(s[:m.start()]) and s not in seen:
                seen.add(s); quoted+=1; known+=any(c._speaker(g,m[1]) for g in re.findall(r"\[([A-Z]\w+ \d+:\d+)\]",s))
print(len(T),"answers;",quoted,"sentences in which somebody speaks;",known,"with a speaker the book names plainly")
done=set()
for a,q in T.items():
    n,ch=c.review(a)
    for x in ch:
        if x not in done:
            done.add(x); print("-",x,"|",q[:60]); print("    was:",next((s for l in a.splitlines() for s in _SENTENCE.split(l) if (x.split('"')[1] if '"' in x else x.split(': ',1)[1])[:40] in s),"")[:330])
