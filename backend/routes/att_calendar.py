from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from core import current_principal, Principal, Repo, visible_student, today_str

router = APIRouter(tags=["attendance-calendar"])

BATCH = {"P": "Present", "A": "Absent", "L": "Late"}


def _pct(c):
    attended = c["Present"] + c["Late"] + 0.5 * c["Half-Day"]
    eligible = c["total"] - c["Leave"] - c["Excused"]
    return round(100 * attended / eligible, 1) if eligible else None


@router.get("/attendance-calendar/{sid}")
async def calendar(sid: str, month: Optional[str] = None, p: Principal = Depends(current_principal)):
    r = Repo(p)
    s = await visible_student(r, p, sid)
    month = month or today_str()[:7]
    try:
        date.fromisoformat(f"{month}-01")
    except ValueError:
        raise HTTPException(400, "Month must be YYYY-MM")
    rows = []
    if s.get("current", {}).get("academic_year_id"):
        ay = await r.find_one("academic_years", {"id": s["current"]["academic_year_id"]}) or {}
        start = ay.get("start_date", "0000")
        rows = [{"date": a["date"], "status": a["status"], "note": a.get("note", "")}
                for a in await r.find("attendance", {"student_id": sid, "date": {"$gte": start, "$lte": today_str()}}, proj={"date": 1, "status": 1, "note": 1})]
        label = (await r.find_one("grades", {"id": s["current"].get("grade_id")}) or {}).get("name", "")
        sec = await r.find_one("sections", {"id": s["current"].get("section_id")})
        label = f"{label}-{sec['name']}" if sec else label
    else:
        batches = await r.find("batches", {"id": {"$in": s.get("batch_ids") or []}})
        start = min([b.get("start_date", "9999") for b in batches] or ["0000"])
        seen = {}
        for b in await r.find("batch_attendance", {"batch_id": {"$in": [b["id"] for b in batches]}, f"records.{sid}": {"$exists": True}}):
            st = BATCH.get(b["records"][sid], "Present")
            if b["date"] not in seen or st == "Absent":
                seen[b["date"]] = st
        rows = [{"date": d, "status": v, "note": ""} for d, v in seen.items()]
        label = ", ".join(b["name"] for b in batches)
    rows.sort(key=lambda x: x["date"])
    months = {}
    for x in rows:
        m = months.setdefault(x["date"][:7], {"Present": 0, "Absent": 0, "Late": 0, "Leave": 0, "Half-Day": 0, "Excused": 0, "total": 0})
        m[x["status"]] = m.get(x["status"], 0) + 1
        m["total"] += 1
    summary = [{"month": k, "present": v["Present"], "absent": v["Absent"], "late": v["Late"], "leave": v["Leave"],
                "half_day": v["Half-Day"], "total": v["total"], "pct": _pct(v)} for k, v in sorted(months.items())]
    tot = {"Present": 0, "Absent": 0, "Late": 0, "Leave": 0, "Half-Day": 0, "Excused": 0, "total": 0}
    for v in months.values():
        for k in tot:
            tot[k] += v.get(k, 0)
    return {"student": {"id": s["id"], "name": s["name"], "class": label, "admission_no": s.get("admission_no", "")},
            "month": month, "days": [x for x in rows if x["date"].startswith(month)], "months": summary,
            "overall_pct": _pct(tot), "range": {"start": start, "end": today_str()}}
