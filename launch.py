"""Start the two local services and open the demo in the default browser."""
import sys, subprocess, time, webbrowser, os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
if not Path("frontend/dist/index.html").exists():
    raise SystemExit("Build frontend first: cd frontend && npm ci && npm run build")
commands=[["backend.bureau:app","8001"],["backend.main:app","8000"]]
processes=[]
try:
    for app,port in commands:processes.append(subprocess.Popen([sys.executable,"-m","uvicorn",app,"--host","127.0.0.1","--port",port]))
    time.sleep(3)
    webbrowser.open("http://127.0.0.1:8000")
    print("CreditFlow: http://127.0.0.1:8000 — Ctrl+C to stop")
    while all(p.poll() is None for p in processes):time.sleep(1)
finally:
    for p in processes:
        if p.poll() is None:p.terminate()
    for p in processes:p.wait()
