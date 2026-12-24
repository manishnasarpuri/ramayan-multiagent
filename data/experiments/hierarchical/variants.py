# Search only: chapter -> section or fact -> paragraph, in several forms. Counts questions whose needed text is all in the prompt.
import json, re, itertools
P={k:v.split("\n\n") for k,v in json.load(open("data/index_sections/parents.json")).items()}; F=json.load(open("data/experiments/hierarchical/features.json"))
def need_ok(p,ids):
    c,pp=p.rsplit(":",1); a=[int(v) for v in re.findall(r"\d+",pp)]; return any(f"{c}:{n}" in ids for n in range(a[0],a[-1]+1))
uniq=lambda L:list(dict.fromkeys(L)); by=lambda d:[k for k,_ in sorted(d.items(),key=lambda x:-x[1])]
def ranks(x):
    best={}; [best.__setitem__(c,max(best.get(c,-9),z)) for c,_,_,z in x["sec"]]; fb={}; [fb.__setitem__(c,max(fb.get(c,-9),z)) for c,_,z in x["fact"]]
    return dict(chapter=x["chapter"],card=by(x["card"]),title=x["title"],sec=by(best),fact=by(fb),section=uniq(x["section"]),note=uniq(x["note"]),word=uniq(x["word"]))
def chapters(x,w,damp=10,most=15):
    r=ranks(x); pts={}
    for k,v in w.items():
        for n,c in enumerate(r[k][:most]): pts[c]=pts.get(c,0)+v/(damp+n)
    return by(pts)
def read(x,order,words=6000,cap=900,how="fact"):
    ids,left=set(),words; sec=sorted(x["sec"],key=lambda s:-s[3]); fac=sorted(x["fact"],key=lambda s:-s[2])
    for c in order:
        t=P[c]; L=[len(p.split()) for p in t]; s=[n for k,a,b,_ in sec if k==c for n in range(a,b+1)]; f=[n for k,ps,_ in fac if k==c for n in ps]
        o=[] if sum(L)<=cap else (f+s if how=="fact" else s+f if how=="sec" else s[:3]+f+s); used=0; got=[]
        for n in uniq([*o,*range(1,len(t)+1)]):
            if 1<=n<=len(t) and used+L[n-1]<=cap: got.append(n); used+=L[n-1]
        if used<=left: left-=used; ids|={f"{c}:{n}" for n in got}
        if left<150: break
    return ids
def test(name,w,show=True,**k):
    o={}
    for x in F:
        i=read(x,chapters(x,w),**k); o.setdefault(x["set"],[]).append([need_ok(p,i) for p in x["need"]])
    if show: print(f"{name:44}"," | ".join(f"{s} {sum(map(all,m))}/{len(m)} ({sum(map(sum,m))}/{sum(map(len,m))})" for s,m in o.items()),"| gold+unseen",sum(sum(map(all,o[s])) for s in o if s!="holdout"),flush=True)
    return o
if __name__=="__main__":
    print("today, 3 model calls: gold 28/42 (85/105) | holdout 30/31 (62/65) | unseen 40/43 (92/96) | gold+unseen 68")
    A=dict(chapter=1,card=1)
    V={"strict: chapter vector only":dict(chapter=1),"strict: chapter vector + reranker":A,"strict + titles":{**A,"title":.5},
       "children vote: + sections":{**A,"title":.5,"sec":1},"children vote: + facts":{**A,"title":.5,"fact":1},"children vote: sections + facts":{**A,"title":.5,"sec":1,"fact":1},
       "all levels":{**A,"title":.5,"sec":1,"fact":1,"note":.5,"section":.5,"word":.5},"children only":dict(sec=1,fact=1),"reranked only":dict(card=1,sec=1,fact=1)}
    for n,w in V.items(): test(n,w)
    print("-- how much of each chapter")
    for cap,how in itertools.product((500,700,900,1200),("fact","sec","mix")): test(f"sections + facts, {cap} words, {how} first",V["children vote: sections + facts"],cap=cap,how=how)
