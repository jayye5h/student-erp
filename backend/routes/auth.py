from datetime import timedelta
import os
import re
from fastapi import APIRouter, Request, Response, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from core import (db, now, now_iso, verify_password, hash_password, create_access_token, create_refresh_token, decode_token,
                  current_principal, Principal, USER_PROJ, new_id)

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "true").lower() != "false"
COOKIE_SAMESITE = os.environ.get("COOKIE_SAMESITE") or ("none" if COOKIE_SECURE else "lax")
COOKIE = dict(httponly=True, secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE, path="/")


def _device(request: Request):
    ua = request.headers.get("user-agent", "")
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")

    def pick(opts):
        for k, v in opts:
            if k in ua:
                return v
        return "Unknown"
    browser = pick([("Edg", "Edge"), ("OPR", "Opera"), ("Chrome", "Chrome"), ("Firefox", "Firefox"), ("Safari", "Safari")])
    osn = pick([("Windows", "Windows"), ("Mac OS", "macOS"), ("Android", "Android"), ("iPhone", "iOS"), ("iPad", "iPadOS"), ("Linux", "Linux")])
    return {"label": f"{browser} on {osn}", "ua": ua[:300], "ip": ip}


def _current_sid(request: Request):
    tok = request.cookies.get("access_token") or ""
    if not tok:
        h = request.headers.get("Authorization", "")
        if h.startswith("Bearer "):
            tok = h[7:]
    return (decode_token(tok, "access") or {}).get("sid")


def password_policy_error(pw: str):
    if len(pw) < 8:
        return "Password must be at least 8 characters"
    if not re.search(r"[A-Z]", pw):
        return "Password must contain an uppercase letter"
    if not re.search(r"[a-z]", pw):
        return "Password must contain a lowercase letter"
    if not re.search(r"\d", pw):
        return "Password must contain a number"
    return None


class LoginIn(BaseModel):
    email: str
    password: str


class RefreshIn(BaseModel):
    refresh_token: Optional[str] = None


async def user_payload(uid):
    u = await db.users.find_one({"user_id": uid}, USER_PROJ)
    t = None
    if u.get("tenant_id"):
        t = await db.tenants.find_one({"id": u["tenant_id"]}, {"_id": 0, "id": 1, "name": 1, "type": 1, "board": 1, "code": 1, "status": 1, "logo": 1, "brand_color": 1, "motto": 1})
    return {k: u.get(k) for k in ("user_id", "email", "name", "picture", "roles", "platform_role", "tenant_id")} | {"tenant": t}


@router.post("/login")
async def login(body: LoginIn, request: Request, response: Response):
    email = body.email.strip().lower()
    u = await db.users.find_one({"email": email}, {"_id": 0})
    if u and u.get("active") is False and u.get("password_hash") and verify_password(body.password, u["password_hash"]):
        if u.get("merged_into"):
            raise HTTPException(403, "This student login was merged into the parent account. Please sign in with the parent's email.")
        raise HTTPException(403, "This account has been deactivated. Contact your administrator.")
    if not u or not u.get("password_hash") or not verify_password(body.password, u["password_hash"]):
        raise HTTPException(401, "Invalid email or password")
    await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"last_login": now_iso()}})
    sid = new_id("sess_")
    dev = _device(request)
    await db.login_sessions.insert_one({"id": sid, "user_id": u["user_id"], "kind": "password", "revoked": False,
                                        "device": dev["label"], "ua": dev["ua"], "ip": dev["ip"],
                                        "created_at": now_iso(), "last_seen": now_iso()})
    access_tok = create_access_token(u["user_id"], email, sid)
    refresh_tok = create_refresh_token(u["user_id"], sid)
    response.set_cookie("access_token", access_tok, max_age=900, **COOKIE)
    response.set_cookie("refresh_token", refresh_tok, max_age=604800, **COOKIE)
    return {**(await user_payload(u["user_id"])), "access_token": access_tok, "refresh_token": refresh_tok}


@router.get("/me")
async def me(p: Principal = Depends(current_principal)):
    return await user_payload(p.user_id)


@router.post("/refresh")
async def refresh(request: Request, response: Response, body: Optional[RefreshIn] = None):
    raw_refresh = request.cookies.get("refresh_token") or (body.refresh_token if body else None) or ""
    payload = decode_token(raw_refresh, "refresh")
    if not payload:
        raise HTTPException(401, "Invalid refresh token")
    sid = payload.get("sid")
    if sid:
        s = await db.login_sessions.find_one({"id": sid}, {"_id": 0})
        if not s or s.get("revoked"):
            raise HTTPException(401, "This session was signed out")
        await db.login_sessions.update_one({"id": sid}, {"$set": {"last_seen": now_iso()}})
    u = await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0})
    if not u or u.get("active") is False:
        raise HTTPException(401, "Account not active")
    access_tok = create_access_token(u["user_id"], u["email"], sid)
    response.set_cookie("access_token", access_tok, max_age=900, **COOKIE)
    return {"ok": True, "access_token": access_tok}


@router.post("/logout")
async def logout(request: Request, response: Response):
    tok = request.cookies.get("session_token")
    if tok:
        await db.user_sessions.delete_one({"session_token": tok})
    sid = _current_sid(request) or (decode_token(request.cookies.get("refresh_token") or "", "refresh") or {}).get("sid")
    if sid:
        await db.login_sessions.update_one({"id": sid}, {"$set": {"revoked": True}})
    for k in ("session_token", "access_token", "refresh_token"):
        response.delete_cookie(k, path="/", secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)
    return {"ok": True}


@router.get("/sessions")
async def list_sessions(request: Request, p: Principal = Depends(current_principal)):
    cur = _current_sid(request)
    cutoff = (now() - timedelta(days=7)).isoformat()
    rows = await db.login_sessions.find({"user_id": p.user_id, "revoked": {"$ne": True}, "last_seen": {"$gte": cutoff}}, {"_id": 0}).sort("last_seen", -1).to_list(100)
    for s in rows:
        s["current"] = s["id"] == cur
    return rows


@router.post("/sessions/{sid}/revoke")
async def revoke_session(sid: str, p: Principal = Depends(current_principal)):
    res = await db.login_sessions.update_one({"id": sid, "user_id": p.user_id}, {"$set": {"revoked": True}})
    if not res.matched_count:
        raise HTTPException(404, "Session not found")
    return {"ok": True}


@router.post("/sessions/revoke-others")
async def revoke_others(request: Request, p: Principal = Depends(current_principal)):
    cur = _current_sid(request)
    await db.login_sessions.update_many({"user_id": p.user_id, "id": {"$ne": cur}}, {"$set": {"revoked": True}})
    return {"ok": True}


class ChangePwdIn(BaseModel):
    current: str
    new: str


@router.post("/change-password")
async def change_password(body: ChangePwdIn, request: Request, p: Principal = Depends(current_principal)):
    u = await db.users.find_one({"user_id": p.user_id}, {"_id": 0})
    if not u.get("password_hash") or not verify_password(body.current, u["password_hash"]):
        raise HTTPException(400, "Current password is incorrect")
    err = password_policy_error(body.new)
    if err:
        raise HTTPException(400, err)
    await db.users.update_one({"user_id": p.user_id}, {"$set": {"password_hash": hash_password(body.new)}})
    cur = _current_sid(request)
    await db.login_sessions.update_many({"user_id": p.user_id, "id": {"$ne": cur}}, {"$set": {"revoked": True}})
    return {"ok": True}
