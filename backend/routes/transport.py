from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import require, current_principal, Principal, Repo, audit, visible_student

router = APIRouter(prefix="/transport", tags=["transport"])


class Stop(BaseModel):
    name: str
    time: str = ""


class RouteIn(BaseModel):
    name: str
    vehicle_no: str = ""
    driver_name: str = ""
    driver_phone: str = ""
    helper_name: str = ""
    helper_phone: str = ""
    stops: List[Stop] = []


class AssignIn(BaseModel):
    student_id: str
    route_id: str
    stop: str = ""


@router.get("/routes")
async def routes(p: Principal = Depends(current_principal)):
    r = Repo(p)
    rows = await r.find("transport_routes", sort=[("name", 1)])
    if p.can("transport:manage"):
        for x in rows:
            x["assigned_count"] = await r.count("transport_assignments", {"route_id": x["id"]})
    return {"routes": rows, "can_manage": p.can("transport:manage")}


@router.post("/routes")
async def add_route(body: RouteIn, p: Principal = Depends(require("transport:manage"))):
    r = Repo(p)
    if not body.name.strip():
        raise HTTPException(400, "Route name is required")
    doc = await r.insert("transport_routes", body.model_dump())
    await audit(p, "transport.route.add", "route", doc["id"], body.name)
    return doc


@router.patch("/routes/{rid}")
async def edit_route(rid: str, body: RouteIn, p: Principal = Depends(require("transport:manage"))):
    r = Repo(p)
    await r.get("transport_routes", rid)
    await r.update("transport_routes", {"id": rid}, body.model_dump())
    return {"ok": True}


@router.delete("/routes/{rid}")
async def del_route(rid: str, p: Principal = Depends(require("transport:manage"))):
    r = Repo(p)
    await r.get("transport_routes", rid)
    if await r.count("transport_assignments", {"route_id": rid}):
        raise HTTPException(400, "Unassign students from this route first")
    await r.delete("transport_routes", {"id": rid})
    return {"ok": True}


@router.post("/assign")
async def assign(body: AssignIn, p: Principal = Depends(require("transport:manage"))):
    r = Repo(p)
    route = await r.get("transport_routes", body.route_id)
    s = await visible_student(r, p, body.student_id)
    await r.update("transport_assignments", {"student_id": s["id"]},
                   {"route_id": route["id"], "route_name": route["name"], "stop": body.stop,
                    "student_name": s["name"], "section_id": s["current"]["section_id"]}, upsert=True)
    await audit(p, "transport.assign", "student", s["id"], route["name"])
    return {"ok": True}


@router.delete("/assign/{sid}")
async def unassign(sid: str, p: Principal = Depends(require("transport:manage"))):
    r = Repo(p)
    await r.delete("transport_assignments", {"student_id": sid})
    return {"ok": True}


@router.get("/assignments")
async def assignments(p: Principal = Depends(require("transport:manage"))):
    r = Repo(p)
    return await r.find("transport_assignments", sort=[("route_name", 1)], limit=2000)


@router.get("/student/{sid}")
async def student_transport(sid: str, p: Principal = Depends(current_principal)):
    r = Repo(p)
    await visible_student(r, p, sid)
    a = await r.find_one("transport_assignments", {"student_id": sid})
    if not a:
        return {"assigned": False}
    route = await r.find_one("transport_routes", {"id": a["route_id"]})
    return {"assigned": True, "stop": a.get("stop", ""), "route": route}
