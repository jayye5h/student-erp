from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core import current_principal, Principal, Repo, audit, visible_student, now_iso, db

router = APIRouter(tags=["question-papers"])

EXAMS_SCHOOL = ["Unit Test", "Half-Yearly", "Annual", "Board", "Pre-Board"]
EXAMS_INST = ["Mid Semester", "End Semester", "JEE Main", "JEE Advanced", "NEET", "Olympiad", "Mock Test"]


def _can_manage(p: Principal):
    return p.is_office or p.has("teacher", "department_head")


async def _coaching(r: Repo):
    return not await r.find_one("grades", {})


async def _groups(r: Repo):
    if await _coaching(r):
        return [{"id": c["id"], "name": c["name"], "subjects": c.get("subjects", [])} for c in await r.find("courses", sort=[("name", 1)])]
    grades = await r.find("grades", sort=[("order", 1)])
    subs = await r.find("subjects", sort=[("name", 1)])
    return [{"id": g["id"], "name": g["name"], "subjects": [s["name"] for s in subs if g["id"] in s.get("grade_ids", [])]} for g in grades]


async def student_groups(r: Repo, s):
    if s.get("current", {}).get("grade_id"):
        return [s["current"]["grade_id"]]
    batches = await r.find("batches", {"id": {"$in": s.get("batch_ids") or []}})
    return list({b["course_id"] for b in batches})


async def _family_student(r: Repo, p: Principal, student_id):
    if student_id:
        return await visible_student(r, p, student_id)
    q = {"parent_user_ids": p.user_id} if p.has("parent") else {"user_id": p.user_id}
    s = await r.find_one("students", q)
    if not s:
        raise HTTPException(404, "No student linked to this account")
    return s


@router.get("/question-papers")
async def list_papers(group_id: Optional[str] = None, subject: Optional[str] = None, year: Optional[str] = None,
                      exam: Optional[str] = None, student_id: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    groups = await _groups(r)
    family = not _can_manage(p)
    q = {"is_deleted": False}
    practised = set()
    student = None
    if family:
        s = await _family_student(r, p, student_id)
        student = {"id": s["id"], "name": s["name"]}
        mine = await student_groups(r, s)
        q["group_id"] = {"$in": mine}
        groups = [g for g in groups if g["id"] in mine]
        practised = {x["paper_id"] for x in await r.find("paper_practice", {"student_id": s["id"], "done": True})}
    elif group_id:
        q["group_id"] = group_id
    for k, v in (("subject", subject), ("year", year), ("exam", exam)):
        if v:
            q[k] = v
    papers = await r.find("question_papers", q, sort=[("year", -1), ("subject", 1)])
    for x in papers:
        x["practised"] = x["id"] in practised
    base = {"is_deleted": False, **({"group_id": q["group_id"]} if "group_id" in q else {})}
    all_ = await r.find("question_papers", base, proj={"subject": 1, "year": 1, "exam": 1})
    t = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0, "type": 1}) or {}
    exams = EXAMS_SCHOOL if t.get("type", "School") == "School" else EXAMS_INST
    return {"papers": papers, "groups": groups, "student": student, "can_manage": not family,
            "filters": {"subjects": sorted({x["subject"] for x in all_}), "years": sorted({x["year"] for x in all_}, reverse=True),
                        "exams": sorted({x["exam"] for x in all_})},
            "exam_types": exams, "stats": {"total": len(papers), "practised": sum(1 for x in papers if x["practised"])}}


class PaperIn(BaseModel):
    group_id: str
    subject: str = Field(min_length=1, max_length=80)
    year: str = Field(min_length=4, max_length=12)
    exam: str = Field(min_length=2, max_length=40)
    title: str = Field("", max_length=160)
    max_marks: Optional[int] = Field(None, ge=1, le=1000)
    duration_min: Optional[int] = Field(None, ge=5, le=600)
    file_url: str
    file_name: str = ""
    solution_url: str = ""


async def _file_ok(r: Repo, url):
    if not url:
        return
    fid = url.rsplit("/", 1)[-1]
    if not url.startswith("/api/files/") or not await r.find_one("files", {"id": fid, "is_deleted": False}):
        raise HTTPException(400, "Upload the file first")


@router.post("/question-papers")
async def add_paper(body: PaperIn, p: Principal = Depends(current_principal)):
    if not _can_manage(p):
        raise HTTPException(403, "Only staff can upload question papers")
    r = Repo(p)
    g = next((x for x in await _groups(r) if x["id"] == body.group_id), None)
    if not g:
        raise HTTPException(400, "Unknown class / course")
    await _file_ok(r, body.file_url)
    await _file_ok(r, body.solution_url)
    doc = await r.insert("question_papers", {**body.model_dump(), "group_name": g["name"],
                                             "title": body.title or f"{body.subject} — {body.exam} {body.year}",
                                             "uploaded_by": p.user_id, "uploaded_by_name": p.name, "is_deleted": False})
    await audit(p, "paper.add", "question_paper", doc["id"], doc["title"])
    return doc


class SolutionIn(BaseModel):
    solution_url: str


@router.put("/question-papers/{pid}/solution")
async def set_solution(pid: str, body: SolutionIn, p: Principal = Depends(current_principal)):
    if not _can_manage(p):
        raise HTTPException(403, "Only staff can add solutions")
    r = Repo(p)
    await r.get("question_papers", pid, {"is_deleted": False})
    await _file_ok(r, body.solution_url)
    await r.update("question_papers", {"id": pid}, {"solution_url": body.solution_url, "updated_at": now_iso()})
    await audit(p, "paper.solution", "question_paper", pid)
    return {"ok": True}


@router.delete("/question-papers/{pid}")
async def remove_paper(pid: str, p: Principal = Depends(current_principal)):
    if not _can_manage(p):
        raise HTTPException(403, "Only staff can remove papers")
    r = Repo(p)
    await r.get("question_papers", pid, {"is_deleted": False})
    await r.update("question_papers", {"id": pid}, {"is_deleted": True, "deleted_at": now_iso(), "deleted_by": p.user_id})
    await audit(p, "paper.remove", "question_paper", pid)
    return {"ok": True}


class PracticeIn(BaseModel):
    student_id: Optional[str] = None
    done: bool = True


@router.post("/question-papers/{pid}/practised")
async def mark_practised(pid: str, body: PracticeIn, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await _family_student(r, p, body.student_id)
    paper = await r.get("question_papers", pid, {"is_deleted": False})
    if paper["group_id"] not in await student_groups(r, s):
        raise HTTPException(403, "This paper is not for this student")
    q = {"paper_id": pid, "student_id": s["id"]}
    if await r.find_one("paper_practice", q):
        await r.update("paper_practice", q, {"done": body.done, "by": p.user_id, "updated_at": now_iso()})
    else:
        await r.insert("paper_practice", {**q, "done": body.done, "by": p.user_id})
    return {"ok": True, "practised": body.done}
