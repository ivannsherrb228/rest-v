"""Integration checks against a disposable local classroom server.
Usage: python3 tests/http_checks.py /path/to/rest_server [baseline|insurance] output_dir
"""
import json, os, pathlib, sqlite3, subprocess, sys, tempfile, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

binary, mode, evidence = sys.argv[1:]
if mode not in ("baseline","insurance"): raise SystemExit("Use baseline or insurance")
import socket
with socket.socket() as sock:
    if sock.connect_ex(("127.0.0.1",8080))==0: raise SystemExit("Port 8080 is occupied; stop the server first.")
binary = str(pathlib.Path(binary).resolve())
evidence = pathlib.Path(evidence).resolve()
evidence.mkdir(parents=True, exist_ok=True)
api = "/api/v1.1"
results = []

def request(name, method, path, expected, body=None, token=None, verify=None):
    if isinstance(body, dict): body = json.dumps(body)
    headers = {"Content-Type": "application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    req = Request("http://127.0.0.1:8080" + path, data=body.encode() if body is not None else None, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as r: status, raw = r.status, r.read().decode()
    except HTTPError as e: status, raw = e.code, e.read().decode()
    try: data = json.loads(raw)
    except ValueError: data = raw
    passed = status == expected and (verify is None or verify(data))
    # Do not log current session tokens.
    safe = dict(data) if isinstance(data, dict) else data
    if isinstance(safe, dict) and "token" in safe: safe["token"] = "[redacted]"
    results.append(dict(name=name, method=method, path=path, expected=expected, actual=status, body=safe, passed=bool(passed)))
    print(f"{name}: {expected} -> {status} {'PASS' if passed else 'FAIL'}")
    return data

with tempfile.TemporaryDirectory() as tmp, (evidence / f"{mode}-server.log").open("w") as log:
    p = subprocess.Popen([binary], cwd=tmp, stdout=log, stderr=subprocess.STDOUT)
    try:
        for i in range(60):
            if p.poll() is not None: raise RuntimeError("Server exited")
            try:
                with urlopen("http://127.0.0.1:8080/health",timeout=0.2) as r: break
            except OSError: time.sleep(0.1)
        else: raise RuntimeError("Server did not start")
        request("Health","GET","/health",200,verify=lambda d:d["status"]=="ok")
        request("Counters","GET",api+"/counters",200)
        request("Public history","GET",api+"/history",200)
        request("Register","POST",api+"/auth/register",200,{"username":"course_test","password":"test1234"})
        request("Duplicate registration","POST",api+"/auth/register",409,{"username":"course_test","password":"test1234"})
        request("Wrong login","POST",api+"/auth/login",401,{"username":"user1","password":"wrong"})
        tokens={n:request("Login "+n,"POST",api+"/auth/login",200,{"username":n,"password":n})["token"] for n in ("user1","admin1","owner1")}
        u,a,o=(tokens[n] for n in ("user1","admin1","owner1"))
        request("Profile guest","GET",api+"/auth/profile",401)
        request("Profile user","GET",api+"/auth/profile",200,token=u,verify=lambda d:d["role"]=="user")
        request("Refresh","POST",api+"/auth/refresh",200,token=u)
        request("Users guest","GET",api+"/auth/users",401)
        request("Users user","GET",api+"/auth/users",403,token=u)
        request("Users admin","GET",api+"/auth/users",200,token=a)
        request("Users owner","GET",api+"/auth/users",200,token=o)
        request("Stats guest","GET",api+"/admin/stats",401)
        request("Stats user","GET",api+"/admin/stats",403,token=u)
        request("Stats admin","GET",api+"/admin/stats",200,token=a)
        request("Run tests user","GET",api+"/admin/run-tests",403,token=u)
        request("Run tests admin","GET",api+"/admin/run-tests",200,token=a,verify=lambda d:d["total_tests"]==(20 if mode=="baseline" else 40) and d["failed"]==0)
        request("Example calculation","POST",api+"/works/calc",200,{"data":[1,2,3]},u,lambda d:d["mean"]==2)
        request("Example history","GET",api+"/works/history",200,token=u)
        if mode=="baseline":
            calc={"marketing_spend":10000,"attributed_revenue":25000,"agency_fee":1500,"production_cost":500,"period_days":30}
            bad=dict(calc,marketing_spend=0)
            checker=lambda d:abs(d["romi_percentage"]-108.333)<0.001
        else:
            calc={"mode":1,"property_type":2,"risk_level":2,"security":1,"months":12,"insured_sum":4000000}
            bad=dict(calc,months=0)
            checker=lambda d:abs(d["premium"]-11250)<1e-8 and d["insured_sum"]==4000000
        route=api+"/works/calc-individual"
        request("Individual guest","POST",route,401,calc)
        request("Individual valid","POST",route,200,calc,u,checker)
        request("Individual invalid","POST",route,400,bad,u,lambda d:d.get("error") not in (None,"Request failed"))
        if mode=="insurance":
            inverse=dict(calc,mode=2,budget=11250); del inverse["insured_sum"]
            request("Inverse valid","POST",route,200,inverse,u,lambda d:d["insured_sum"]==4000000 and abs(d["premium"]-11250)<1e-8)
            request("JSON invalid","POST",route,400,'{"mode":1,}',u,lambda d:d.get("error") not in (None,"Request failed"))
        request("Individual history","GET",api+"/works/history-individual",200,token=u,verify=lambda d:len(d)>0)
        request("Own password","PUT",api+"/auth/users/password",200,{"username":"user1","new_password":"user1"},u)
        request("User changes other","PUT",api+"/auth/users/password",403,{"username":"course_test","new_password":"newpass"},u)
        request("Admin changes user","PUT",api+"/auth/users/password",200,{"username":"course_test","new_password":"newpass"},a)
        request("Admin changes owner","PUT",api+"/auth/users/password",403,{"username":"owner1","new_password":"owner1"},a)
        request("Password nonexistent user","PUT",api+"/auth/users/password",404,{"username":"missing_course_user","new_password":"newpass"},o)
        request("Delete missing","DELETE",api+"/auth/users",404,{"username":"missing_course_user"},a)
        request("Delete owner protected","DELETE",api+"/auth/users",400,{"username":"owner1"},o)
        request("Delete test account","DELETE",api+"/auth/users",200,{"username":"course_test"},a)
        request("Logout","POST",api+"/auth/logout",200,token=u)
        request("Profile after logout","GET",api+"/auth/profile",401,token=u)
        with sqlite3.connect(pathlib.Path(tmp)/"data/rest.db") as db:
            rows=db.execute("SELECT input_json,result_json FROM works ORDER BY id").fetchall()
            (evidence/f"{mode}-works.json").write_text(json.dumps([{"input":json.loads(i),"result":json.loads(r)} for i,r in rows],indent=2),encoding="utf-8")
    finally:
        p.terminate()
        p.wait(timeout=10)
        (evidence/f"{mode}-http.json").write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding="utf-8")
print(f"{sum(r['passed'] for r in results)}/{len(results)} checks match expectations")
