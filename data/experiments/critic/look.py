# How often does the code find a speaker, and is it right? Prints a random sample to be judged by hand.
import json,random
from ramayana_rag.retrieval.speakers import *
from ramayana_rag.retrieval.speakers import _PRONOUN
t=json.load(open("data/index_sections/parents.json")); n=k=0; S=[]
for c,x in t.items():
    for s in speeches(x): n+=1; k+=bool(s.speaker); S.append((c,s,x))
print("speeches",n,"with a speaker",k)
random.seed(11); H=[z for z in S if z[1].speaker and _PRONOUN.search(z[2][max(0,z[1].start-60):z[1].start].rsplit(" said",1)[0]+" ")]
print("by he or she",len(H))
for c,s,x in random.sample(H,min(16,len(H))): print(f"{s.speaker:12} {c:14}"," ".join(x[max(0,s.start-330):s.start+40].split()))
random.seed(8); print("---- any")
for c,s,x in random.sample([z for z in S if z[1].speaker],24): print(f"{s.speaker:12} {c:14}"," ".join(x[max(0,s.start-150):s.start+40].split()))
