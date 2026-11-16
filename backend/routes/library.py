import re
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import require, current_principal, Principal, Repo, audit, now_iso, today_str, visible_student, student_scope, db

router = APIRouter(prefix="/library", tags=["library"])
FINE_PER_DAY = 2


class BookIn(BaseModel):
    title: str
    author: str = ""
    isbn: str = ""
    category: str = "General"
    copies: int = 1


class BookEditIn(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None
    isbn: Optional[str] = None
    category: Optional[str] = None
    copies: Optional[int] = None


class IssueIn(BaseModel):
    book_id: str
    student_id: str
    due_date: str


class RenewIn(BaseModel):
    due_date: str


class BookReqIn(BaseModel):
    title: str
    author: str = ""
    student_id: str
    note: str = ""


def _mgr(p: Principal):
    return p.can("library:manage")


def _valid_date(s: str) -> bool:
    try:
        date.fromisoformat(s)
        return True
    except Exception:
        return False


def _fine(due: str) -> int:
    try:
        over = (date.today() - date.fromisoformat(due)).days
        return max(0, over) * FINE_PER_DAY
    except Exception:
        return 0


async def _my_student_ids(r: Repo, p: Principal):
    return [s["id"] for s in await r.find("students", await student_scope(r, p), proj={"id": 1})]


@router.get("/books")
async def books(q: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    f = {}
    if q:
        qq = re.escape(q)
        f = {"$or": [{"title": {"$regex": qq, "$options": "i"}}, {"author": {"$regex": qq, "$options": "i"}}, {"isbn": {"$regex": qq, "$options": "i"}}]}
    return {"books": await r.find("library_books", f, sort=[("title", 1)], limit=1000), "can_manage": _mgr(p)}


@router.post("/books")
async def add_book(body: BookIn, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    if not body.title.strip():
        raise HTTPException(400, "Title is required")
    if body.copies < 1:
        raise HTTPException(400, "Copies must be at least 1")
    doc = await r.insert("library_books", {**body.model_dump(), "available": body.copies})
    await audit(p, "library.book.add", "book", doc["id"], body.title)
    return doc


@router.patch("/books/{bid}")
async def edit_book(bid: str, body: BookEditIn, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    b = await r.get("library_books", bid)
    upd = {k: v for k, v in body.model_dump(exclude_none=True).items() if k != "copies"}
    if body.copies is not None:
        issued = b["copies"] - b.get("available", 0)
        if body.copies < max(1, issued):
            raise HTTPException(400, f"Copies cannot be fewer than the {issued} currently issued")
        upd["copies"] = body.copies
        upd["available"] = body.copies - issued
    await r.update("library_books", {"id": bid}, upd)
    return {"ok": True}


@router.delete("/books/{bid}")
async def del_book(bid: str, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    await r.get("library_books", bid)
    if await r.count("library_loans", {"book_id": bid, "status": "Issued"}):
        raise HTTPException(400, "Return all issued copies before deleting")
    await r.delete("library_books", {"id": bid})
    return {"ok": True}


@router.get("/loans")
async def loans(student_id: Optional[str] = None, status: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if _mgr(p):
        f = {}
    else:
        ids = await _my_student_ids(r, p)
        f = {"student_id": {"$in": ids}}
    if student_id:
        f["student_id"] = student_id if (_mgr(p) or student_id in f.get("student_id", {}).get("$in", [])) else "__none__"
    if status:
        f["status"] = status
    rows = await r.find("library_loans", f, sort=[("created_at", -1)], limit=500)
    for l in rows:
        if l["status"] == "Issued":
            l["fine"] = _fine(l["due_date"])
            l["overdue"] = _fine(l["due_date"]) > 0
    return rows


@router.post("/issue")
async def issue(body: IssueIn, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    b = await r.get("library_books", body.book_id)
    if not _valid_date(body.due_date):
        raise HTTPException(400, "Invalid due date")
    if date.fromisoformat(body.due_date) < date.today():
        raise HTTPException(400, "Due date cannot be in the past")
    s = await visible_student(r, p, body.student_id)
    dec = await db.library_books.find_one_and_update(
        {"id": b["id"], "tenant_id": r.t, "available": {"$gt": 0}}, {"$inc": {"available": -1}})
    if not dec:
        raise HTTPException(400, "No copies available")
    loan = await r.insert("library_loans", {
        "book_id": b["id"], "book_title": b["title"], "student_id": s["id"], "student_name": s["name"],
        "section_id": s["current"]["section_id"], "issued_on": today_str(), "due_date": body.due_date,
        "status": "Issued", "returned_on": "", "fine": 0, "issued_by": p.name, "renewals": []})
    await audit(p, "library.issue", "loan", loan["id"], f"{b['title']} -> {s['name']}")
    return loan


@router.post("/loans/{lid}/return")
async def return_book(lid: str, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    l = await r.get("library_loans", lid)
    if l["status"] != "Issued":
        raise HTTPException(400, "This loan is already returned")
    fine = _fine(l["due_date"])
    await r.update("library_loans", {"id": lid}, {"status": "Returned", "returned_on": today_str(), "fine": fine})
    b = await r.find_one("library_books", {"id": l["book_id"]})
    if b:
        await r.update("library_books", {"id": b["id"]}, {"available": min(b["copies"], b.get("available", 0) + 1)})
    await audit(p, "library.return", "loan", lid, f"fine {fine}")
    return {"ok": True, "fine": fine}


@router.post("/loans/{lid}/renew")
async def renew(lid: str, body: RenewIn, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    l = await r.get("library_loans", lid)
    if l["status"] != "Issued":
        raise HTTPException(400, "Not an active loan")
    if not _valid_date(body.due_date):
        raise HTTPException(400, "Invalid due date")
    if date.fromisoformat(body.due_date) < date.today():
        raise HTTPException(400, "Due date cannot be in the past")
    await r.update("library_loans", {"id": lid}, {"due_date": body.due_date},
                   push={"renewals": {"to": body.due_date, "at": now_iso(), "by": p.name}})
    return {"ok": True}


@router.get("/requests")
async def list_book_requests(p: Principal = Depends(current_principal)):
    r = Repo(p)
    if _mgr(p):
        f = {}
    else:
        f = {"student_id": {"$in": await _my_student_ids(r, p)}}
    return await r.find("library_requests", f, sort=[("created_at", -1)], limit=300)


@router.post("/requests")
async def add_book_request(body: BookReqIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    if not body.title.strip():
        raise HTTPException(400, "Book title is required")
    s = await visible_student(r, p, body.student_id)
    return await r.insert("library_requests", {
        "title": body.title[:200], "author": body.author[:120], "note": body.note[:500],
        "student_id": s["id"], "student_name": s["name"], "status": "Open", "requested_by": p.name})


@router.post("/requests/{rid}/close")
async def close_request(rid: str, p: Principal = Depends(require("library:manage"))):
    r = Repo(p)
    await r.get("library_requests", rid)
    await r.update("library_requests", {"id": rid}, {"status": "Reviewed"})
    return {"ok": True}
