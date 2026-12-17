import hashlib, hmac, secrets, time, os
from fastapi import HTTPException, Request
from db import db
from uuid import uuid4
from datetime import datetime, timezone

def now(): return datetime.now(timezone.utc).isoformat(timespec="milliseconds")
def uid(): return str(uuid4())
def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def hash_password(password):
    salt=secrets.token_bytes(16)
    key=hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=1,maxmem=64*1024*1024)
    return salt.hex()+":"+key.hex()
def verify_password(password, stored):
    salt, key=stored.split(":")
    candidate=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=32768,r=8,p=1,maxmem=64*1024*1024)
    return hmac.compare_digest(candidate,bytes.fromhex(key))
def audit(d,company,actor,action,detail):
    d.execute("INSERT INTO audit VALUES (?,?,?,?,?,?)",(uid(),company,actor,action,detail,now()))
def session_user(request: Request):
    token=request.cookies.get("fs_session","")
    if not token: raise HTTPException(401,"Sign in required")
    with db() as d:
        user=d.one("SELECT u.id,u.email,u.company_id,u.role,s.csrf FROM users u JOIN sessions s ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?",(digest(token),int(time.time())))
    if not user: raise HTTPException(401,"Session expired")
    user=dict(user)
    if request.method not in ("GET","HEAD","OPTIONS") and not hmac.compare_digest(user["csrf"],request.headers.get("X-CSRF-Token","")):
        raise HTTPException(403,"CSRF validation failed")
    return user
def analyst(request: Request):
    user=session_user(request)
    if user["role"]!="analyst" or not user["company_id"]: raise HTTPException(403,"Business analyst role required")
    return user
def administrator(request: Request):
    user=session_user(request)
    if user["role"]!="admin": raise HTTPException(403,"Administrator role required")
    return user
def api_client(request: Request):
    header=request.headers.get("Authorization","")
    if not header.startswith("Bearer fs_") or len(header)>200: raise HTTPException(401,"Invalid API key")
    with db() as d:
        key=d.one("SELECT id,company_id FROM api_keys WHERE token_hash=? AND revoked=0",(digest(header[7:]),))
    if not key: raise HTTPException(401,"Invalid API key")
    return dict(key)
