from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")

import os
import logging
from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware
from core import db, client
from routes import auth, platform, config, admissions, students, attendance, exams, dashboard, timetable, engagement, coaching, birthdays, institution, syllabus, staff, learning, comms, uploads, forms, library, transport, helpdesk, health, report_history, crm, adoption, meals, papers, att_calendar, family
from seed import seed_all
from storage import init_storage

app = FastAPI(title="Biglyp ERP")
api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"service": "Biglyp ERP", "status": "ok"}


for m in (auth, platform, config, admissions, students, attendance, exams, dashboard, timetable, engagement, coaching, birthdays, institution, syllabus, staff, learning, comms, uploads, forms, library, transport, helpdesk, health, report_history, crm, adoption, meals, papers, att_calendar, family):
    api.include_router(m.router)
api.include_router(admissions.public)
api.include_router(birthdays.cron)
api.include_router(timetable.msg_router)
api.include_router(institution.files_public)
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=[o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_origin_regex=os.environ.get("CORS_ORIGIN_REGEX") or None,
    allow_methods=["*"],
    allow_headers=["*"],
)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


@app.on_event("startup")
async def startup():
    await init_storage()
    await db.users.create_index("email", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.login_attempts.create_index("identifier")
    for coll in ("students", "leads", "attendance", "marks", "report_cards", "notifications", "audit_logs", "leaves", "sections"):
        await db[coll].create_index([("tenant_id", 1), ("id", 1)])
    await db.attendance.create_index([("tenant_id", 1), ("student_id", 1), ("date", 1)], unique=True)
    await db.marks.create_index([("tenant_id", 1), ("exam_id", 1), ("subject_id", 1), ("student_id", 1)], unique=True)
    await db.timetable_slots.create_index([("tenant_id", 1), ("section_id", 1), ("day", 1), ("period_id", 1)], unique=True)
    await seed_all()


@app.on_event("shutdown")
async def shutdown():
    client.close()
