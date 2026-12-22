#!/usr/bin/env python3
"""Capture real browser screenshots from a disposable local coursework server.
Uses Playwright only for browser mode. --api-only emits genuine HTTP evidence (no PNGs).
"""
import argparse
import functools
import hashlib
import http.server
import json
import pathlib
import platform
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:8080'
API='/api/v1.1'
USER='shcherbatyuk_ip_demo'


def suite(send, password):
    user={'username':USER,'password':password}
    common={'property_type':2,'risk_level':2,'security':1,'months':12}
    direct=dict(common,mode=1,insured_sum=4000000)
    inverse=dict(common,mode=2,budget=11250)
    def near(value, expected): return abs(float(value)-expected)<1e-8
    send('01_health','health','GET','/health',200,check=lambda d:d['status']=='ok')
    send('02_register','register','POST',API+'/auth/register',200,user,check=lambda d:d['message']=='User registered')
    send('03_login','login','POST',API+'/auth/login',200,user,check=lambda d:d['role']=='user' and bool(d['token']))
    send('04_profile','profile','GET',API+'/auth/profile',200,check=lambda d:d['username']==USER and d['role']=='user')
    send('05_direct','calc-ind','POST',API+'/works/calc-individual',200,direct,check=lambda d:near(d['premium'],11250) and near(d['annual_tariff_percent'],.28125))
    send('06_inverse','calc-ind','POST',API+'/works/calc-individual',200,inverse,check=lambda d:d['insured_sum']==4000000 and near(d['premium'],11250))
    send('07_invalid','calc-ind','POST',API+'/works/calc-individual',400,{'mode':1},check=lambda d:d['error']=='Missing field: property_type')
    send('08_history','works-hist-ind','GET',API+'/works/history-individual?limit=10',200,check=lambda d:len(d)==2 and {i['input']['mode'] for i in d}=={1,2})
    send('09_access_denied','run-tests','GET',API+'/admin/run-tests',403)
    send('logout_user','logout','POST',API+'/auth/logout',200,screenshot=False)
    send('login_admin','login','POST',API+'/auth/login',200,{'username':'admin1','password':'admin1'},check=lambda d:d['role']=='admin',screenshot=False)
    send('10_autotests','run-tests','GET',API+'/admin/run-tests',200,check=lambda d:d['total_tests']==40 and d['passed']==40 and d['failed']==0)
    send('logout_admin','logout','POST',API+'/auth/logout',200,screenshot=False)


def safe(data):
    if isinstance(data,dict):return {k:('[hidden]' if k in ('token','password') else safe(v)) for k,v in data.items()}
    if isinstance(data,list):return [safe(v) for v in data]
    return data


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--binary',type=pathlib.Path,help='Path to already compiled server; default compiles on macOS')
    ap.add_argument('--api-only',action='store_true',help='Only HTTP checks; no screenshots')
    ap.add_argument('--output',type=pathlib.Path,default=ROOT/'screenshots')
    ap.add_argument('--chrome',type=pathlib.Path,help='Optional path to installed Chrome/Edge')
    args=ap.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):raise SystemExit('Output directory must be empty; choose --output NEW_FOLDER to avoid mixing runs.')
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',8080))==0:raise SystemExit('Port 8080 is already occupied. Stop the other server first.')
    results=[]; metadata={'os':platform.platform(),'architecture':platform.machine(),'python':platform.python_version(),'mode':'HTTP only' if args.api_only else 'Actual Chromium screenshots','account':USER,'timestamp':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'source_main_sha256':hashlib.sha256((ROOT/'main.cpp').read_bytes()).hexdigest(),'source_variant_sha256':hashlib.sha256((ROOT/'src/modules/individual/variant_mine.hpp').read_bytes()).hexdigest()}
    password='demo_'+secrets.token_hex(7)
    with tempfile.TemporaryDirectory(prefix='insurance-course-') as tmp:
        tmp=pathlib.Path(tmp);(tmp/'data').mkdir()
        binary=args.binary.resolve() if args.binary else tmp/'rest_server'
        if not args.binary:
            if platform.system()!='Darwin':raise SystemExit('On Windows/Linux compile the server first and pass --binary PATH.')
            compiler=shutil.which('clang++');
            if not compiler:raise SystemExit('Install Xcode Command Line Tools: xcode-select --install')
            cmd=[compiler,'-std=c++17','-pthread',str(ROOT/'main.cpp'),'-lsqlite3','-o',str(binary)]
            metadata['build_command']=cmd
            metadata['compiler']=subprocess.check_output([compiler,'--version'],text=True)
            with (out/'build.log').open('w',encoding='utf-8') as log:subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
        metadata['binary_sha256']=hashlib.sha256(binary.read_bytes()).hexdigest()
        with (out/'server.log').open('w',encoding='utf-8') as log:
            proc=subprocess.Popen([str(binary)],cwd=tmp,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    if proc.poll() is not None:raise RuntimeError(f'Server exited with code {proc.returncode} (0x{proc.returncode & 0xFFFFFFFF:08X}). See server.log.')
                    try:
                        with urlopen(BASE+'/health',timeout=.3) as r:
                            if r.status==200:break
                    except OSError:time.sleep(.1)
                else:raise RuntimeError('Server healthcheck timed out.')
                def record(name,method,path,expected,status,data,check,screenshot=None):
                    ok=(status==expected and (check is None or bool(check(data))))
                    results.append({'name':name,'method':method,'path':path,'expected':expected,'actual':status,'passed':ok,'response':safe(data),'screenshot':screenshot})
                    print(f'{name}: {status}, '+('PASS' if ok else 'FAIL'),flush=True)
                    if not ok:raise RuntimeError(f'{name}: unexpected result; see checks.json')
                if args.api_only:
                    token=None
                    def send(name,preset,method,path,expected,body=None,check=None,screenshot=True):
                        nonlocal token
                        headers={'Content-Type':'application/json'}
                        if token:headers['Authorization']='Bearer '+token
                        req=Request(BASE+path,method=method,headers=headers,data=json.dumps(body).encode() if body is not None else None)
                        try:
                            with urlopen(req,timeout=10) as r:status,raw=r.status,r.read()
                        except HTTPError as e:status,raw=e.code,e.read()
                        data=json.loads(raw);record(name,method,path,expected,status,data,check)
                        if name.endswith('login') or name=='login_admin':token=data['token']
                        if name.startswith('logout'):token=None
                    suite(send,password)
                else:
                    from playwright.sync_api import sync_playwright
                    class Quiet(http.server.SimpleHTTPRequestHandler):
                        def log_message(self,*a):pass
                    frontend=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT/'frontend')))
                    threading.Thread(target=frontend.serve_forever,daemon=True).start()
                    try:
                        with sync_playwright() as pw:
                            opts={'headless':True}
                            if args.chrome:opts['executable_path']=str(args.chrome.resolve())
                            browser=pw.chromium.launch(**opts)
                            metadata['browser_version']=browser.version
                            page=browser.new_page(viewport={'width':1180,'height':1000},device_scale_factor=2)
                            page.goto('http://127.0.0.1:'+str(frontend.server_port)+'/index.html')
                            page.locator('#body').evaluate("el=>el.style.height='175px'") # expand existing field for readability
                            def send(name,preset,method,path,expected,body=None,check=None,screenshot=True):
                                selector=page.locator(f'button[onclick="loadPreset(\'{preset}\')"]')
                                section=selector.locator('xpath=../..')
                                if 'open' not in (section.get_attribute('class') or '').split():section.locator('header').click()
                                selector.click();page.locator('#body').fill(json.dumps(body,indent=2) if body is not None else '')
                                # Match actual response (exclude CORS preflight), not a simulated result.
                                with page.expect_response(lambda r:r.url.endswith(path) and r.request.method==method,timeout=10000) as hit:
                                    page.get_by_role('button',name='Отправить',exact=True).click()
                                res=hit.value;data=res.json()
                                page.wait_for_function("document.querySelector('#response').textContent !== 'Ожидание…' && document.querySelector('#status-box .status')?.textContent.trim().startsWith("+json.dumps(str(res.status))+")")
                                name_png=None
                                if screenshot:
                                    page.locator('main').evaluate('el=>el.scrollTop=0')
                                    masks=[]
                                    if preset not in ('health','register'):masks.append(page.locator('#token-display'))
                                    if preset in ('register','login'):masks.append(page.locator('#body'))
                                    if preset=='login':masks.append(page.locator('#response'))
                                    # Demo login password/session token are obscured; all other content is genuine.
                                    name_png=name+'.png'
                                    page.screenshot(path=str(out/name_png),mask=masks,mask_color='#d5d9de',animations='disabled')
                                record(name,method,path,expected,res.status,data,check,name_png)
                            suite(send,password);browser.close()
                    finally:frontend.shutdown();frontend.server_close()
            finally:
                proc.terminate();proc.wait(timeout=10)
                metadata['checks_passed']=sum(r['passed'] for r in results);metadata['checks_total']=len(results)
                metadata['screenshots']=[r['screenshot'] for r in results if r['screenshot']]
                (out/'checks.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
                (out/'environment.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f"Done: {out} ({metadata['checks_passed']}/{metadata['checks_total']} checks).")

if __name__=='__main__':main()
