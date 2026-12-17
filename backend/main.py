import json, os, time, secrets, random, threading
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, Request, Response, HTTPException, Depends, Query
from pydantic import BaseModel, Field, ConfigDict
from db import db, init_db
from engine import Transaction, score_transaction, synthetic, trained, FIELDS
from security import (now,uid,digest,hash_password,verify_password,audit,session_user,analyst,administrator,api_client)

@asynccontextmanager
async def lifespan(app):
    init_db()
    trained()
    yield

app=FastAPI(title="FraudShield AI",version="0.1.0",lifespan=lifespan)
# Single-process demo throttles. Use shared rate limits at a trusted gateway in production.
_buckets={}; _lock=threading.Lock()
def throttle(key,limit,window=60):
    t=time.monotonic()
    with _lock:
        if len(_buckets)>10000:
            for k in list(_buckets):
                if not _buckets[k] or _buckets[k][-1]<t-600: del _buckets[k]
            if len(_buckets)>10000 and key not in _buckets: raise HTTPException(429,"Too many requests")
        q=_buckets.setdefault(key,deque())
        while q and q[0]<=t-window: q.popleft()
        if len(q)>=limit: raise HTTPException(429,"Too many requests")
        q.append(t)

@app.middleware("http")
async def headers(request,call_next):
    # Do not trust forwarding headers from arbitrary clients.
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    return response

class StrictModel(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Login(StrictModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=1,max_length=256)
class Simulation(StrictModel):
    count:int=Field(default=25,ge=1,le=100,strict=True)
    suspicious_rate:float=Field(default=.2,ge=0,le=1)
class RuleUpdate(StrictModel):
    threshold:float=Field(ge=0,le=100_000_000,allow_inf_nan=False)
    weight:int=Field(ge=0,le=100,strict=True)
    enabled:bool
class KeyRequest(StrictModel):
    name:str=Field(min_length=1,max_length=80)
class Review(StrictModel):
    status:Literal["cleared","confirmed","open"]
class CompanyRequest(StrictModel):
    name:str=Field(min_length=1,max_length=100)
    email:str=Field(min_length=3,max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password:str=Field(min_length=14,max_length=256)

@app.get("/health")
def health():
    with db() as d: d.one("SELECT 1")
    return {"status":"ok","model":"synthetic-random-forest-v1"}

@app.post("/auth/login")
def login(data:Login,request:Request,response:Response):
    if request.headers.get("X-FraudShield-Client")!="dashboard": raise HTTPException(403,"Missing client header")
    email=data.email.strip().lower()
    throttle("login:ip:"+str(request.client.host if request.client else "unknown"),30)
    throttle("login:email:"+digest(email),8,300)
    with db() as d:
        user=d.one("SELECT * FROM users WHERE email=?",(email,))
        # Perform a comparable password check even for nonexistent accounts.
        stored=user["password"] if user else "00"*16+":"+"00"*64
        valid=verify_password(data.password,stored)
        if not user or not valid: raise HTTPException(401,"Invalid email or password")
        token=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24)
        duration=max(1,min(24,int(os.getenv("SESSION_HOURS","8"))))*3600
        old=request.cookies.get("fs_session")
        if old: d.execute("DELETE FROM sessions WHERE token_hash=?",(digest(old),))
        d.execute("DELETE FROM sessions WHERE expires<=?",(int(time.time()),))
        d.execute("INSERT INTO sessions VALUES (?,?,?,?)",(digest(token),user["id"],csrf,int(time.time())+duration))
        audit(d,user["company_id"],user["id"],"login","Dashboard sign-in")
    response.set_cookie("fs_session",token,max_age=duration,httponly=True,secure=os.getenv("COOKIE_SECURE","false").lower()=="true",samesite="lax",path="/")
    return {"email":user["email"],"role":user["role"],"company_id":user["company_id"],"csrf":csrf}

@app.get("/auth/me")
def me(user=Depends(session_user)): return user
@app.post("/auth/logout")
def logout(request:Request,response:Response,user=Depends(session_user)):
    with db() as d:
        d.execute("DELETE FROM sessions WHERE token_hash=?",(digest(request.cookies["fs_session"]),))
        audit(d,user["company_id"],user["id"],"logout","Dashboard sign-out")
    response.delete_cookie("fs_session",path="/",secure=os.getenv("COOKIE_SECURE","false").lower()=="true",httponly=True,samesite="lax")
    return {"ok":True}

def serialize(row,detail=False):
    out=dict(row)
    out["reasons"]=json.loads(out["reasons"])
    if detail: out["features"]=json.loads(out["features"])
    else: out.pop("features",None)
    return out

def ingest(d,company,actor,t,simulated):
    existing=d.one("SELECT * FROM transactions WHERE company_id=? AND external_id=?",(company,t.external_id))
    canonical=json.dumps(t.model_dump(),sort_keys=True)
    if existing:
        if existing["features"]!=canonical or existing["simulated"]!=int(simulated): raise HTTPException(409,"External ID already used with different data")
        return serialize(existing,True)
    rules=d.all("SELECT * FROM rules WHERE company_id=?",(company,))
    score,ml,reasons,decision=score_transaction(t,rules)
    ident=uid()
    created=now()
    values=(ident,company,t.external_id,created,t.amount_cents,t.currency,t.channel,canonical,score,ml,json.dumps(reasons),decision,"open" if decision!="approve" else "not_required",int(simulated))
    inserted=d.execute("INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(company_id,external_id) DO NOTHING",values)
    if inserted.rowcount:
        audit(d,company,actor,"transaction.scored",ident)
    row=d.one("SELECT * FROM transactions WHERE company_id=? AND external_id=?",(company,t.external_id))
    if row["features"]!=canonical or row["simulated"]!=int(simulated): raise HTTPException(409,"External ID already used with different data")
    return serialize(row,True)

@app.post("/v1/transactions")
def submit(data:Transaction,key=Depends(api_client)):
    throttle("api:"+key["id"],120)
    with db() as d: return ingest(d,key["company_id"],"key:"+key["id"],data,False)

@app.post("/business/simulate")
def simulate(data:Simulation,user=Depends(analyst)):
    throttle("simulate:"+user["id"],6)
    rng=random.Random()
    with db() as d:
        for _ in range(data.count):
            t=synthetic(rng,rng.random()<data.suspicious_rate)
            ingest(d,user["company_id"],user["id"],t,True)
    return {"created":data.count}

@app.get("/business/transactions")
def transactions(decision:Literal["all","approve","review","block"]="all",status:Literal["all","open","cleared","confirmed","not_required"]="all",limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0,le=1000000),user=Depends(analyst)):
    sql="FROM transactions WHERE company_id=?"; args=[user["company_id"]]
    if decision!="all": sql+=" AND decision=?"; args.append(decision)
    if status!="all": sql+=" AND status=?"; args.append(status)
    with db() as d:
        total=d.one("SELECT COUNT(*) AS n "+sql,args)["n"]
        rows=d.all("SELECT * "+sql+" ORDER BY created DESC,id DESC LIMIT ? OFFSET ?",[*args,limit,offset])
        return {"items":[serialize(r) for r in rows],"total":total}

@app.get("/business/transactions/{ident}")
def transaction(ident:str,user=Depends(analyst)):
    with db() as d:
        row=d.one("SELECT * FROM transactions WHERE id=? AND company_id=?",(ident,user["company_id"]))
        if not row: raise HTTPException(404,"Transaction not found")
        return serialize(row,True)

@app.patch("/business/transactions/{ident}/review")
def review(ident:str,data:Review,user=Depends(analyst)):
    with db() as d:
        row=d.one("SELECT * FROM transactions WHERE id=? AND company_id=?",(ident,user["company_id"]))
        if not row: raise HTTPException(404,"Transaction not found")
        if row["decision"]=="approve": raise HTTPException(409,"Approved transactions have no review case")
        d.execute("UPDATE transactions SET status=? WHERE id=? AND company_id=?",(data.status,ident,user["company_id"]))
        audit(d,user["company_id"],user["id"],"case."+data.status,ident)
    return {"ok":True}

@app.get("/business/summary")
def summary(user=Depends(analyst)):
    company=user["company_id"]
    with db() as d:
        company_name=d.one("SELECT name FROM companies WHERE id=?",(company,))["name"]
        counts=d.all("SELECT decision,COUNT(*) AS n FROM transactions WHERE company_id=? GROUP BY decision",(company,))
        volume=d.all("SELECT currency,SUM(amount_cents) AS cents FROM transactions WHERE company_id=? GROUP BY currency",(company,))
        trend=d.all("SELECT substr(created,1,10) AS day,decision,COUNT(*) AS n FROM transactions WHERE company_id=? GROUP BY substr(created,1,10),decision ORDER BY day DESC LIMIT 90",(company,))
        open_count=d.one("SELECT COUNT(*) AS n FROM transactions WHERE company_id=? AND status='open'",(company,))["n"]
        sim=d.one("SELECT COUNT(*) AS n FROM transactions WHERE company_id=? AND simulated=1",(company,))["n"]
    return {"company":company_name,"counts":{r["decision"]:r["n"] for r in counts},"volume":[dict(r) for r in volume],"trend":[dict(r) for r in trend],"open_cases":open_count,"simulated":sim}

@app.get("/business/rules")
def rules(user=Depends(analyst)):
    with db() as d: return [dict(r) for r in d.all("SELECT * FROM rules WHERE company_id=? ORDER BY field",(user["company_id"],))]
@app.patch("/business/rules/{ident}")
def update_rule(ident:str,data:RuleUpdate,user=Depends(analyst)):
    with db() as d:
        rule=d.one("SELECT * FROM rules WHERE id=? AND company_id=?",(ident,user["company_id"]))
        if not rule: raise HTTPException(404,"Rule not found")
        field=rule["field"]
        if field in ("new_device","country_mismatch") and data.threshold!=1: raise HTTPException(422,"Boolean rules must have threshold 1")
        if data.threshold!=int(data.threshold): raise HTTPException(422,"Threshold must be a whole number")
        d.execute("UPDATE rules SET threshold=?,weight=?,enabled=? WHERE id=? AND company_id=?",(data.threshold,data.weight,int(data.enabled),ident,user["company_id"]))
        audit(d,user["company_id"],user["id"],"rule.updated",field)
    return {"ok":True}

@app.get("/business/keys")
def keys(user=Depends(analyst)):
    with db() as d: return [dict(r) for r in d.all("SELECT id,name,created,revoked FROM api_keys WHERE company_id=? ORDER BY created DESC",(user["company_id"],))]
@app.post("/business/keys")
def create_key(data:KeyRequest,user=Depends(analyst)):
    token="fs_"+secrets.token_urlsafe(32); ident=uid()
    with db() as d:
        d.execute("INSERT INTO api_keys VALUES (?,?,?,?,?,?)",(ident,user["company_id"],data.name,digest(token),now(),0))
        audit(d,user["company_id"],user["id"],"key.created",ident)
    return {"id":ident,"token":token}
@app.delete("/business/keys/{ident}")
def revoke_key(ident:str,user=Depends(analyst)):
    with db() as d:
        if not d.execute("UPDATE api_keys SET revoked=1 WHERE id=? AND company_id=?",(ident,user["company_id"])).rowcount: raise HTTPException(404,"Key not found")
        audit(d,user["company_id"],user["id"],"key.revoked",ident)
    return {"ok":True}

@app.get("/business/audit")
def business_audit(user=Depends(analyst)):
    with db() as d: return [dict(r) for r in d.all("SELECT * FROM audit WHERE company_id=? ORDER BY created DESC LIMIT 100",(user["company_id"],))]
@app.get("/model")
def model(user=Depends(session_user)): return trained()[1]

@app.get("/admin/summary")
def admin_summary(user=Depends(administrator)):
    with db() as d:
        rows=d.all("SELECT c.id,c.name,(SELECT COUNT(*) FROM users u WHERE u.company_id=c.id) AS users,(SELECT COUNT(*) FROM transactions t WHERE t.company_id=c.id) AS transactions FROM companies c ORDER BY c.name")
        return {"companies":[dict(r) for r in rows],"users":d.one("SELECT COUNT(*) AS n FROM users")["n"],"transactions":d.one("SELECT COUNT(*) AS n FROM transactions")["n"],"audit":[dict(r) for r in d.all("SELECT * FROM audit ORDER BY created DESC LIMIT 100")]}
@app.post("/admin/companies")
def create_company(data:CompanyRequest,user=Depends(administrator)):
    from setup_demo import create_tenant
    with db() as d:
        if d.one("SELECT id FROM users WHERE email=?",(data.email.strip().lower(),)): raise HTTPException(409,"Email already in use")
        company=create_tenant(d,data.name.strip(),data.email.strip().lower(),data.password)
        audit(d,company,user["id"],"company.created",company)
    return {"id":company}
from benchmark import router as benchmark_router

app.include_router(benchmark_router)