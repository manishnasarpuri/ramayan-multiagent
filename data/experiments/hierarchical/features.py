# Search only, no language model: everything a hierarchical search could use, saved for each question.
import json, time, numpy as np, chromadb, sys
from ramayana_rag.config.settings import Settings
from ramayana_rag.indexing.embedder import SentenceTransformerEmbedder
from ramayana_rag.indexing.keyword_index import BM25KeywordIndex
from ramayana_rag.indexing.note_store import NoteStore
from ramayana_rag.retrieval.reranker import CrossEncoderReranker
from ramayana_rag.retrieval.retriever import HybridRetriever
s=Settings(); I=s.index_dir; T0=time.time()
P=json.load(open(I/"parents.json")); titles=BM25KeywordIndex(I/"keywords.pkl").titles(); notes=NoteStore(s.notes_file)
ch=list(P); emb=SentenceTransformerEmbedder(s.embed_model,s.query_prefix); rr=CrossEncoderReranker(s.rerank_model); kw=BM25KeywordIndex(I/"keywords.pkl")
card={c:f"{c.split()[0]} Kanda: {titles.get(c,'')}. "+" ".join(n.text for n in notes.get(c)) for c in ch}
order=sorted(ch,key=lambda c:len(card[c])); V={}
for i in range(0,len(order),32):
    for c,v in zip(order[i:i+32],emb.embed([card[c] for c in order[i:i+32]])): V[c]=v
CV=np.array([V[c] for c in ch],"float32"); np.savez("data/experiments/hierarchical/chapters.npz",vectors=CV); print("chapters",round(time.time()-T0),flush=True)
col=chromadb.PersistentClient(path=str(I/"vectors")).get_collection("ramayana"); g=col.get(include=["embeddings","documents","metadatas"])
SV=np.array(g["embeddings"],"float32"); SI=g["ids"]; SM=g["metadatas"]; ST=[f"{m['kanda']} Kanda, chapter {m['sarga']}: {m['title']}\n{d}" for m,d in zip(SM,g["documents"])]; sc=[f"{m['kanda']} {m['sarga']}" for m in SM]
facts=[(c,n) for c in sorted(ch) for n in notes.get(c)]; NV=np.load(I/"notes.npz")["vectors"]; assert len(NV)==len(facts)
tj=json.load(open(I/"titles.json")); tc=list(tj["titles"]); TV=np.array(tj["vectors"],"float32")
out=[]; path="data/experiments/hierarchical/features.json"
Q=[(st,x) for st in ("gold","holdout","unseen") for x in json.load(open(f"data/eval/{st}.json")) if not x.get("expect_not_in_text")]
for k,(st,x) in enumerate(Q):
    t=time.time(); q=HybridRetriever._book_spelling(x["question"]); v=np.array(emb.embed_query(q),"float32")
    cs=CV@v; ss=SV@v; ns=NV@v; ts=TV@v; K=kw.search(HybridRetriever._expand_names(x["question"]),80,None)
    pos={i:n for n,i in enumerate(SI)}
    r=dict(set=st,question=x["question"],type=x["type"],need=x["supporting_passage_ids"],chapter=[ch[i] for i in np.argsort(-cs)[:60]],section=[sc[i] for i in np.argsort(-ss)[:150]],note=[facts[i][0] for i in np.argsort(-ns)[:100]],title=[tc[i] for i in np.argsort(-ts)[:60]],word=[f"{h.kanda} {h.sarga}" for h in K])
    pool=list(dict.fromkeys(r["chapter"][:30]+list(dict.fromkeys(r["section"]))[:20]+list(dict.fromkeys(r["note"]))[:20]+r["title"][:15]+list(dict.fromkeys(r["word"]))[:15]))
    r["card"]=dict(zip(pool,rr.score(q,[card[c] for c in pool]))); r["search_s"]=time.time()-t
    inside=[i for i in range(len(SI)) if sc[i] in r["card"] and ss[i]>=0]; inside=sorted(inside,key=lambda i:-ss[i])[:150]; keep=set(inside)|{pos[h.chunk_id] for h in K[:40]}
    keep=list(keep); r["sec"]=[(sc[i],SM[i]["para_start"],SM[i]["para_end"],float(z)) for i,z in zip(keep,rr.score(q,[ST[i] for i in keep]))]
    nk=np.argsort(-ns)[:80]; r["fact"]=[(facts[i][0],list(facts[i][1].paragraphs),float(z)) for i,z in zip(nk,rr.score(q,[facts[i][1].text for i in nk]))]
    r["secs"]=time.time()-t; out.append(r); json.dump(out,open(path,"w")); print(k+1,"of",len(Q),st,round(r["secs"],1),round(r["search_s"],1),flush=True)
