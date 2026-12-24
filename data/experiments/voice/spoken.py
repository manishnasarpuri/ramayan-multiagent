# Twelve questions spoken by the Mac's Indian voices, through the running engine: what is understood, and how fast.
import base64,httpx,time,sys
from pathlib import Path
V="scratch/voice/"
Q=["Why did Vibhishana leave Ravana and join Rama?","How does Kumbhakarna's advice to Ravana differ from Vibhishana's?","Why did Kaikeyi demand Rama's exile?","Who were Mainaka and Surasa?"]*3
for i,q in enumerate(Q,1):
    t=time.time(); r=httpx.post("http://127.0.0.1:8001/api/hear",json={"recording":base64.b64encode(Path(f"{V}r{i}.wav").read_bytes()).decode()},timeout=100); print(round(time.time()-t,2),"s |",q,"|",r.json())
