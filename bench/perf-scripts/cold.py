import subprocess,time,urllib.request,os,sys,signal
OP=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def run(cmd,cwd,port,path):
    t=time.perf_counter()
    p=subprocess.Popen(cmd+['--port',str(port)],cwd=cwd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,preexec_fn=os.setsid)
    while True:
        try:
            r=OP.open(f'http://127.0.0.1:{port}{path}',timeout=1); r.read(); break
        except Exception: time.sleep(0.0005)
    ms=(time.perf_counter()-t)*1000
    time.sleep(0.3)
    rss=0
    for l in subprocess.run(['ps','-o','rss=','-g',str(p.pid)],capture_output=True,text=True).stdout.split(): rss+=int(l)
    os.killpg(p.pid,signal.SIGTERM)
    return ms,rss
D=os.path.expanduser('~/.cache/bs-perf/site/.ssr/dist'); S=os.path.expanduser('~/.cache/bs-perf/solo')
for name,cmd,cwd in (('server+dir',['./server','--shards','1'],D),('compiled app',['./app','--shards','1'],S)):
    r=[run(cmd,cwd,4503+k,'/_bs/0872b56a1d.css') for k in range(7)]
    ms=sorted(x[0] for x in r); print(name,flush=True);print(name,'cold start to first 200 ms: min %.1f median %.1f'%(ms[0],ms[3]),'idle RSS total KB (all procs, 1 worker):',r[3][1])
