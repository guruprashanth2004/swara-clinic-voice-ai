from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models import Branch, AppointmentType
from app.availability import get_available_slots
from app.schemas import FindSlotsRequest, FindSlotsResponse, SlotResult

from sqlalchemy.exc import IntegrityError
from datetime import timedelta
from app.models import Patient, Appointment
from app.schemas import BookAppointmentRequest, BookAppointmentResponse
import uuid

from app.schemas import RescheduleAppointmentRequest, CancelAppointmentRequest, AppointmentActionResponse

from app.cliniko_sync import find_or_create_cliniko_patient, create_cliniko_appointment
from app.models import Branch, Practitioner

from app.models import CallSession
from app.schemas import IdentifyPatientRequest, IdentifyPatientResponse, UpcomingAppointmentInfo
from datetime import datetime as dt, timedelta as td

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


@app.post("/tools/book_appointment", response_model=BookAppointmentResponse)
def book_appointment(req: BookAppointmentRequest, db: Session = Depends(get_db)):
    # 1. Idempotency check FIRST — if this exact key was already used, return the existing result
    existing = db.query(Appointment).filter(
        Appointment.idempotency_key == req.idempotency_key
    ).first()
    if existing:
        return BookAppointmentResponse(
            status="already_booked",
            appointment_id=existing.id,
            message="This booking was already confirmed (idempotent replay).",
        )

    # 2. Resolve appointment type -> duration
    appt_type = db.query(AppointmentType).filter(
        AppointmentType.name.ilike(req.appointment_type)
    ).first()
    if not appt_type:
        raise HTTPException(status_code=400, detail=f"Unknown appointment type: {req.appointment_type}")

    end_time = req.start_time + timedelta(minutes=appt_type.duration_minutes)

    # 3. Find or create the patient by phone number
    patient = db.query(Patient).filter(Patient.phone_number == req.patient_phone).first()
    if not patient:
        patient = Patient(id=uuid.uuid4(), phone_number=req.patient_phone, name=req.patient_name)
        db.add(patient)
        db.flush()  # get patient.id without committing yet
    elif req.patient_name and not patient.name:
        patient.name = req.patient_name

    # 4. Attempt the insert. The DB's EXCLUDE constraint is the real safety net here.
    new_appt = Appointment(
        id=uuid.uuid4(),
        patient_id=patient.id,
        practitioner_id=req.practitioner_id,
        branch_id=req.branch_id,
        appointment_type_id=appt_type.id,
        time_range=f"[{req.start_time.isoformat()},{end_time.isoformat()})",
        status="confirmed",
        idempotency_key=req.idempotency_key,
        pms_sync_status="pending",
    )
    db.add(new_appt)

    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if "no_double_booking" in str(e.orig):
            return BookAppointmentResponse(
                status="conflict",
                message="That slot was just taken. Please choose another time.",
            )
        raise HTTPException(status_code=500, detail="Booking failed unexpectedly.")

    db.refresh(new_appt)
    # Attempt Cliniko sync — best effort, never blocks the booking itself
    try:
        prac = db.query(Practitioner).filter(Practitioner.id == req.practitioner_id).first()
        branch = db.query(Branch).filter(Branch.id == req.branch_id).first()

        if prac.cliniko_practitioner_id and branch.cliniko_business_id and appt_type.cliniko_appointment_type_id:
            cliniko_patient_id = find_or_create_cliniko_patient(patient)
            if cliniko_patient_id:
                cliniko_appt_id = create_cliniko_appointment(
                    cliniko_patient_id=cliniko_patient_id,
                    cliniko_practitioner_id=prac.cliniko_practitioner_id,
                    cliniko_business_id=branch.cliniko_business_id,
                    cliniko_appointment_type_id=appt_type.cliniko_appointment_type_id,
                    starts_at=req.start_time,
                    ends_at=end_time,
                )
                if cliniko_appt_id:
                    new_appt.pms_sync_status = "synced"
                    new_appt.cliniko_appointment_id = cliniko_appt_id
                else:
                    new_appt.pms_sync_status = "failed"
            else:
                new_appt.pms_sync_status = "failed"
        else:
            new_appt.pms_sync_status = "failed"  # missing Cliniko mappings for this doctor/branch

        db.commit()
    except Exception as e:
        print(f"[book_appointment] Cliniko sync error (non-blocking): {e}")
        new_appt.pms_sync_status = "failed"
        db.commit()
    return BookAppointmentResponse(
        status="confirmed",
        appointment_id=new_appt.id,
        message="Appointment confirmed.",
    )





@app.post("/tools/reschedule_appointment", response_model=AppointmentActionResponse)
def reschedule_appointment(req: RescheduleAppointmentRequest, db: Session = Depends(get_db)):
    # Idempotency check
    replay = db.query(Appointment).filter(
        Appointment.idempotency_key == req.idempotency_key
    ).first()
    if replay:
        return AppointmentActionResponse(
            status="already_done",
            appointment_id=replay.id,
            message="This reschedule was already processed.",
        )

    appt = db.query(Appointment).filter(Appointment.id == req.appointment_id).first()
    if not appt or appt.status != "confirmed":
        return AppointmentActionResponse(status="not_found", message="Appointment not found or not active.")

    appt_type = db.query(AppointmentType).filter(AppointmentType.id == appt.appointment_type_id).first()
    new_end = req.new_start_time + timedelta(minutes=appt_type.duration_minutes)

    appt.time_range = f"[{req.new_start_time.isoformat()},{new_end.isoformat()})"
    appt.idempotency_key = req.idempotency_key  # move the key onto this action
    appt.pms_sync_status = "pending"  # needs re-sync to Cliniko with new time

    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if "no_double_booking" in str(e.orig):
            return AppointmentActionResponse(status="conflict", message="New time is not available. Choose another.")
        raise HTTPException(status_code=500, detail="Reschedule failed unexpectedly.")

    db.refresh(appt)
    return AppointmentActionResponse(status="confirmed", appointment_id=appt.id, message="Appointment rescheduled.")


@app.post("/tools/cancel_appointment", response_model=AppointmentActionResponse)
def cancel_appointment(req: CancelAppointmentRequest, db: Session = Depends(get_db)):
    existing_cancel = db.query(Appointment).filter(
        Appointment.idempotency_key == req.idempotency_key
    ).first()
    if existing_cancel and existing_cancel.status == "cancelled":
        return AppointmentActionResponse(
            status="already_done",
            appointment_id=existing_cancel.id,
            message="This cancellation was already processed.",
        )

    appt = db.query(Appointment).filter(Appointment.id == req.appointment_id).first()
    if not appt or appt.status != "confirmed":
        return AppointmentActionResponse(status="not_found", message="Appointment not found or already inactive.")

    appt.status = "cancelled"
    appt.idempotency_key = req.idempotency_key
    db.commit()
    db.refresh(appt)

    return AppointmentActionResponse(status="confirmed", appointment_id=appt.id, message="Appointment cancelled.")

@app.post("/tools/identify_patient", response_model=IdentifyPatientResponse)
def identify_patient(req: IdentifyPatientRequest, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.phone_number == req.patient_number if hasattr(req, "patient_phone") else Patient.phone_number == req.phone_number).first()

    if not patient:
        return IdentifyPatientResponse(is_returning_patient=False)

    # Fetch upcoming confirmed appointments
    upcoming = db.query(Appointment).filter(
        Appointment.patient_id == patient.id,
        Appointment.status == "confirmed",
    ).all()

    upcoming_list = []
    for appt in upcoming:
        prac = db.query(Practitioner).filter(Practitioner.id == appt.practitioner_id).first()
        branch = db.query(Branch).filter(Branch.id == appt.branch_id).first()
        # time_range is a Postgres range type; extract the lower bound as start_time
        upcoming_list.append(UpcomingAppointmentInfo(
            appointment_id=appt.id,
            practitioner_name=prac.name if prac else "Unknown",
            branch_name=branch.name if branch else "Unknown",
            start_time=appt.time_range.lower,
            status=appt.status,
        ))

    # Check for a recent dropped/active call session (last 30 minutes)
    recent_cutoff = dt.utcnow() - td(minutes=30)
    session = db.query(CallSession).filter(
        CallSession.caller_phone == req.phone_number,
        CallSession.status.in_(["active", "dropped"]),
        CallSession.updated_at >= recent_cutoff,
    ).order_by(CallSession.updated_at.desc()).first()

    session_context = None
    open_call_session = None
    if session:
        open_call_session = session.status
        session_context = session.state_snapshot

    return IdentifyPatientResponse(
        is_returning_patient=True,
        patient_name=patient.name,
        upcoming_appointments=upcoming_list,
        open_call_session=open_call_session,
        session_context=session_context,
    )