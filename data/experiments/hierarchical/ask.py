# Asks the running engine; prints the last event and the time. Usage: ask.py '{"question": "...", "thoughtful": true}'
import sys,json,time,httpx
b=json.loads(sys.argv[1])
if b.get("picture"): import base64; b["picture"]=base64.b64encode(open(b["picture"],"rb").read()).decode()
t=time.time(); name=""; first=None
with httpx.stream("POST","http://127.0.0.1:8001/api/ask",json=b,timeout=200) as r:
    for l in r.iter_lines():
        if l.startswith("event: "): name=l[7:]
        elif l.startswith("data: "):
            if name=="partial" and first is None: first=time.time()-t
            d=json.loads(l[6:])
print(name,"first line",first and round(first,1),"done",round(time.time()-t,1)); print(d.get("seen") or "", d["text"], d.get("subqueries"))
