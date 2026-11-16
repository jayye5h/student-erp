import re
from fastapi import APIRouter, Depends, HTTPException
from core import require, current_principal, Principal, Repo, audit, clean, db

router = APIRouter(prefix="/config", tags=["config"])
KINDS = {
    "campuses": ["name", "address", "phone"],
    "academic_years": ["name", "start_date", "end_date", "is_current", "status"],
    "grades": ["name", "order", "band"],
    "sections": ["grade_id", "name", "campus_id", "class_teacher_id", "capacity"],
    "subjects": ["name", "code", "type", "grade_ids"],
    "assignments": ["section_id", "subject_id", "teacher_id"],
}
TENANT_FIELDS = ["name", "legal_name", "registration_no", "board", "city", "address", "phone", "email",
                 "website", "motto", "code", "admission_no_format", "logo", "brand_color", "trust_name", "accreditation", "year_pattern"]
YEAR_PATTERNS = ["April-March", "June-May", "January-December", "Custom"]


def _check_brand(upd):
    if upd.get("logo"):
        v = str(upd["logo"])
        if not (v.startswith("data:image/") or v.startswith("http://") or v.startswith("https://")) or len(v) > 400_000:
            raise HTTPException(400, "Logo must be an image under 300 KB")
    if upd.get("brand_color") and not re.fullmatch(r"#[0-9a-fA-F]{6}", upd["brand_color"]):
        raise HTTPException(400, "Brand colour must be a hex code like #4f46e5")
    if upd.get("year_pattern") and upd["year_pattern"] not in YEAR_PATTERNS:
        raise HTTPException(400, "Unknown academic year pattern")
    if upd.get("board"):
        from core import BOARDS
        if upd["board"] not in BOARDS:
            raise HTTPException(400, "Unknown board")


@router.get("/all")
async def get_all(p: Principal = Depends(current_principal)):
    r = Repo(p)
    tenant = await db.tenants.find_one({"id": p.tenant_id}, {"_id": 0})
    data = {"tenant": tenant}
    for k in KINDS:
        data[k] = await r.find(k, sort=[("order", 1), ("name", 1)] if k == "grades" else [("name", 1)])
    data["teachers"] = await r.find("users", {"roles": "teacher"}, proj={"user_id": 1, "name": 1, "email": 1})
    return data


@router.put("/tenant")
async def update_tenant(body: dict, p: Principal = Depends(require("config:manage"))):
    upd = clean(body, TENANT_FIELDS)
    _check_brand(upd)
    if "logo" in upd and not upd["logo"]:
        await db.files.update_many({"tenant_id": p.tenant_id, "kind": "logo", "is_deleted": False}, {"$set": {"is_deleted": True}})
    if "attendance_threshold" in body:
        upd["settings.attendance_threshold"] = int(body["attendance_threshold"])
    await db.tenants.update_one({"id": p.tenant_id}, {"$set": upd})
    await audit(p, "config.tenant.update", "tenant", p.tenant_id, ", ".join(upd))
    return {"ok": True}


async def _check_year(r, kind, doc, id_=None):
    if kind != "academic_years":
        return
    if doc.get("is_current"):
        doc["status"] = "Active"
    if doc.get("status") and doc["status"] not in ("Planned", "Active", "Closed"):
        raise HTTPException(400, "Status must be Planned, Active or Closed")
    if doc.get("status") == "Active" and await r.count("academic_years", {"status": "Active", "id": {"$ne": id_}}) >= 2:
        raise HTTPException(400, "At most two academic years can run in parallel")
    if doc.get("is_current"):
        await r.update_many("academic_years", {}, {"is_current": False})


def _kind(kind):
    if kind not in KINDS:
        raise HTTPException(404, "Unknown configuration type")
    return KINDS[kind]


@router.post("/{kind}")
async def create(kind: str, body: dict, p: Principal = Depends(require("config:manage"))):
    r = Repo(p)
    doc = clean(body, _kind(kind))
    required = ["section_id", "subject_id", "teacher_id"] if kind == "assignments" else (["name", "grade_id"] if kind == "sections" else ["name"])
    if any(not doc.get(k) for k in required):
        raise HTTPException(400, f"Required: {', '.join(required)}")
    await _check_year(r, kind, doc)
    if kind == "assignments":
        await r.delete("assignments", {"section_id": doc.get("section_id"), "subject_id": doc.get("subject_id")})
    out = await r.insert(kind, doc)
    await audit(p, f"config.{kind}.create", kind, out["id"], doc.get("name", ""))
    return out


@router.put("/{kind}/{id_}")
async def update(kind: str, id_: str, body: dict, p: Principal = Depends(require("config:manage"))):
    r = Repo(p)
    doc = clean(body, _kind(kind))
    await r.get(kind, id_)
    await _check_year(r, kind, doc, id_)
    await r.update(kind, {"id": id_}, doc)
    await audit(p, f"config.{kind}.update", kind, id_)
    return await r.get(kind, id_)


@router.delete("/{kind}/{id_}")
async def delete(kind: str, id_: str, p: Principal = Depends(require("config:manage"))):
    r = Repo(p)
    _kind(kind)
    await r.get(kind, id_)
    if kind == "sections" and await r.count("students", {"current.section_id": id_}):
        raise HTTPException(400, "Section has students; move them first")
    if kind == "grades" and await r.count("sections", {"grade_id": id_}):
        raise HTTPException(400, "Grade has sections; delete them first")
    if kind == "subjects":
        await db.assignments.delete_many({"tenant_id": p.tenant_id, "subject_id": id_})
    if kind == "sections":
        await db.assignments.delete_many({"tenant_id": p.tenant_id, "section_id": id_})
    await r.delete(kind, {"id": id_})
    await audit(p, f"config.{kind}.delete", kind, id_)
    return {"ok": True}
