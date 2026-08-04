from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models import Branch, AppointmentType
from app.availability import get_available_slots
from app.schemas import FindSlotsRequest, FindSlotsResponse, SlotResult

app = FastAPI(title="Swara Clinic Voice AI Backend")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tools/find_slots", response_model=FindSlotsResponse)
def find_slots(req: FindSlotsRequest, db: Session = Depends(get_db)):
    # Resolve appointment type -> duration
    appt_type = db.query(AppointmentType).filter(
        AppointmentType.name.ilike(req.appointment_type)
    ).first()
    if not appt_type:
        raise HTTPException(status_code=400, detail=f"Unknown appointment type: {req.appointment_type}")

    # Resolve branch_name -> branch_id if given
    branch_id = req.branch_id
    if req.branch_name and not branch_id:
        branch = db.query(Branch).filter(Branch.name.ilike(f"%{req.branch_name}%")).first()
        if not branch:
            raise HTTPException(status_code=400, detail=f"Unknown branch: {req.branch_name}")
        branch_id = branch.id

    time_filter = None
    if req.time_of_day_from and req.time_of_day_to:
        time_filter = (req.time_of_day_from, req.time_of_day_to)

    raw_slots = get_available_slots(
        db,
        date_from=req.date_from,
        date_to=req.date_to,
        duration_minutes=appt_type.duration_minutes,
        branch_id=branch_id,
        practitioner_id=req.practitioner_id,
        specialty=req.specialty,
        day_of_week_filter=req.day_of_week_filter,
        time_of_day_filter=time_filter,
    )

    # attach branch name to each result for the agent to speak naturally
    branch_cache = {}
    results = []
    for s in raw_slots:
        bid = s["branch_id"]
        if bid not in branch_cache:
            branch_cache[bid] = db.query(Branch).filter(Branch.id == bid).first().name
        results.append(SlotResult(
            practitioner_id=s["practitioner_id"],
            practitioner_name=s["practitioner_name"],
            branch_id=bid,
            branch_name=branch_cache[bid],
            start=s["start"],
            end=s["end"],
        ))

    return FindSlotsResponse(slots=results, count=len(results))