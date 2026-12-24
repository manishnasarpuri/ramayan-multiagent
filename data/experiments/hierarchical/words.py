import sys; sys.path.insert(0,"data/experiments/hierarchical")
from variants import *
W={"all levels":dict(chapter=1,card=1,title=.5,sec=1,fact=1,note=.5,section=.5,word=.5),"card, sections, facts":dict(chapter=.5,card=1,sec=1,fact=1),"strict":dict(chapter=1,card=1)}
for n,w in W.items():
    for words,cap in ((6000,900),(6000,1200),(7000,900),(8000,900),(8000,1200)): test(f"{n}, {words} words, {cap} a chapter",w,words=words,cap=cap,how="fact")
