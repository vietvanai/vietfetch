"""Verify a real legacy partial download is resumed by the renamed app.
Usage: python tools/verify_upgrade.py /path/to/VietFetch_v0.7 0.7.0
"""
import hashlib, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
from test_engine import Server, DATA, SHA
from flowdown.engine import Engine
legacy=Path(sys.argv[1]).resolve()
legacy_version=sys.argv[2] if len(sys.argv)>2 else "0.3.0"
from flowdown import __version__ as current_version
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp); db=folder/'library'; target=folder/'sample.bin'
    server=Server(); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    url=f'http://127.0.0.1:{server.server_port}/slow'
    try:
        code='''import sys,time; from pathlib import Path; from flowdown import __version__; from flowdown.engine import Engine
assert __version__==sys.argv[5], __version__
e=Engine(Path(sys.argv[1])); id=e.add(sys.argv[2],Path(sys.argv[3]),expected_hash=sys.argv[4],connections=1,speed_limit=1048576)
try:
 end=time.monotonic()+10
 while time.monotonic()<end:
  row=e.list()[0]
  if row['state']=='downloading' and 0<row['downloaded']<row['total']:
   e.pause(id);break
  time.sleep(.02)
 else: raise RuntimeError('No partial progress')
 while id in e.workers and time.monotonic()<end: time.sleep(.02)
 row=e.list()[0];assert row['state']=='paused' and row['downloaded']>0,row
 print(id)
finally:e.close()
'''
        import os
        env=dict(os.environ); env.pop('PYTHONPATH',None)
        result=subprocess.run([sys.executable,'-c',code,str(db),url,str(target),SHA,legacy_version],cwd=legacy,env=env,check=True,capture_output=True,text=True,timeout=30)
        id=result.stdout.strip(); parts=list(folder.glob('.flowdown-*/*.part')); assert parts and sum(p.stat().st_size for p in parts)>0
        print('Legacy',legacy_version,'partial checkpoint exists; ID',id)
        server.requested.clear(); e=Engine(db)
        try:
            row=e.list()[0]; assert row['id']==id and row['state']=='needs_link' and row['expected_hash']==SHA
            e.resume(id,url); end=time.monotonic()+20
            while time.monotonic()<end:
                row=e.list()[0]
                if row['state'] in ('completed','error') and id not in e.workers:break
                time.sleep(.02)
            assert row['state']=='completed',row
            assert hashlib.sha256(target.read_bytes()).hexdigest()==SHA
            assert target.read_bytes()==DATA
            assert any(req[3] and req[1]>0 for req in server.requested),'No resumed byte range'
            print('PASS:',current_version,'retained ID and resumed real',legacy_version,'checkpoint; SHA-256',SHA)
        finally:e.close()
    finally:server.shutdown();server.server_close();thread.join()
