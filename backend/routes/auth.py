from datetime import timedelta
import httpx
from fastapi import APIRouter, Request, Response, HTTPException, Depends
from pydantic import BaseModel
from core import (db, now, now_iso, verify_password, create_access_token, create_refresh_token, decode_token,
                  current_principal, Principal, USER_PROJ)

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE = dict(httponly=True, secure=True, samesite="none", path="/")


class LoginIn(BaseModel):
    email: str
    password: str


class SessionIn(BaseModel):
    session_id: str


async def user_payload(uid):
    u = await db.users.find_one({"user_id": uid}, USER_PROJ)
    t = None
    if u.get("tenant_id"):
        t = await db.tenants.find_one({"id": u["tenant_id"]}, {"_id": 0, "id": 1, "name": 1, "type": 1, "board": 1, "code": 1, "status": 1, "logo": 1, "brand_color": 1, "motto": 1})
    return {k: u.get(k) for k in ("user_id", "email", "name", "picture", "roles", "platform_role", "tenant_id")} | {"tenant": t}


@router.post("/login")
async def login(body: LoginIn, request: Request, response: Response):
    email = body.email.strip().lower()
    ident = f"login:{email}"
    att = await db.login_attempts.find_one({"identifier": ident}, {"_id": 0})
    if att and att.get("locked_until"):
        if att["locked_until"] > now_iso():
            raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
        await db.login_attempts.delete_one({"identifier": ident})
        att = None
    u = await db.users.find_one({"email": email}, {"_id": 0})
    if u and u.get("active") is False and u.get("password_hash") and verify_password(body.password, u["password_hash"]):
        raise HTTPException(403, "This account has been deactivated. Contact your administrator.")
    if not u or not u.get("password_hash") or not verify_password(body.password, u["password_hash"]):
        cnt = (att or {}).get("count", 0) + 1
        upd = {"count": cnt}
        if cnt >= 5:
            upd["locked_until"] = (now() + timedelta(minutes=15)).isoformat()
        await db.login_attempts.update_one({"identifier": ident}, {"$set": upd}, upsert=True)
        raise HTTPException(401, "Invalid email or password")
    await db.login_attempts.delete_one({"identifier": ident})
    await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"last_login": now_iso()}})
    response.set_cookie("access_token", create_access_token(u["user_id"], email), max_age=900, **COOKIE)
    response.set_cookie("refresh_token", create_refresh_token(u["user_id"]), max_age=604800, **COOKIE)
    return await user_payload(u["user_id"])


@router.post("/google/session")
async def google_session(body: SessionIn, response: Response):
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get("https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                        headers={"X-Session-ID": body.session_id})
    if r.status_code != 200:
        raise HTTPException(401, "Google sign-in failed")
    d = r.json()
    email = d["email"].lower()
    u = await db.users.find_one({"email": email}, {"_id": 0})
    if not u or u.get("active") is False:
        raise HTTPException(403, "This Google account is not registered with any institution. Ask your administrator to add you.")
    await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"picture": d.get("picture"), "last_login": now_iso(),
                                                                    "name": u.get("name") or d.get("name")}})
    await db.user_sessions.insert_one({"user_id": u["user_id"], "session_token": d["session_token"],
                                       "expires_at": now() + timedelta(days=7), "created_at": now()})
    response.set_cookie("session_token", d["session_token"], max_age=604800, **COOKIE)
    return await user_payload(u["user_id"])


@router.get("/me")
async def me(p: Principal = Depends(current_principal)):
    return await user_payload(p.user_id)


@router.post("/refresh")
async def refresh(request: Request, response: Response):
    payload = decode_token(request.cookies.get("refresh_token") or "", "refresh")
    if not payload:
        raise HTTPException(401, "Invalid refresh token")
    u = await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0})
    if not u or u.get("active") is False:
        raise HTTPException(401, "Account not active")
    response.set_cookie("access_token", create_access_token(u["user_id"], u["email"]), max_age=900, **COOKIE)
    return {"ok": True}


@router.post("/logout")
async def logout(request: Request, response: Response):
    tok = request.cookies.get("session_token")
    if tok:
        await db.user_sessions.delete_one({"session_token": tok})
    for k in ("session_token", "access_token", "refresh_token"):
        response.delete_cookie(k, path="/", secure=True, samesite="none")
    return {"ok": True}
