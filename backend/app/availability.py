from datetime import datetime, date, time, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models import Practitioner, PractitionerSchedule, Appointment, AppointmentType


def get_available_slots(
    db: Session,
    date_from: date,
    date_to: date,
    duration_minutes: int,
    branch_id=None,
    practitioner_id=None,
    specialty=None,
    day_of_week_filter=None,      # e.g. [0, 2] for Mon+Wed
    time_of_day_filter=None,      # e.g. ("11:00", "18:00") for "afternoon"
):
    """
    Returns a list of dicts:
    [{"practitioner_id": ..., "practitioner_name": ..., "branch_id": ...,
      "branch_name": ..., "start": datetime, "end": datetime}, ...]
    Always computed live against current appointments — never cached.
    """

    # Step 1: find matching practitioners
    query = db.query(Practitioner)
    if branch_id:
        query = query.filter(Practitioner.branch_id == branch_id)
    if practitioner_id:
        query = query.filter(Practitioner.id == practitioner_id)
    if specialty:
        query = query.filter(Practitioner.specialty.ilike(f"%{specialty}%"))
    practitioners = query.all()

    results = []

    for prac in practitioners:
        # Step 2: walk each day in the requested range
        current_day = date_from
        while current_day <= date_to:
            dow = current_day.weekday()  # 0=Mon ... 6=Sun

            if day_of_week_filter and dow not in day_of_week_filter:
                current_day += timedelta(days=1)
                continue

            # Step 3: get this practitioner's schedule for this day of week
            schedules = db.query(PractitionerSchedule).filter(
                PractitionerSchedule.practitioner_id == prac.id,
                PractitionerSchedule.day_of_week == dow,
            ).all()

            for sched in schedules:
                work_start = datetime.combine(current_day, time.fromisoformat(sched.start_time))
                work_end = datetime.combine(current_day, time.fromisoformat(sched.end_time))

                # apply time-of-day filter (e.g. "afternoon after 4:30")
                if time_of_day_filter:
                    filt_start = datetime.combine(current_day, time.fromisoformat(time_of_day_filter[0]))
                    filt_end = datetime.combine(current_day, time.fromisoformat(time_of_day_filter[1]))
                    work_start = max(work_start, filt_start)
                    work_end = min(work_end, filt_end)
                    if work_start >= work_end:
                        continue

                # Step 4: break into slot-sized chunks
                slot_start = work_start
                while slot_start + timedelta(minutes=duration_minutes) <= work_end:
                    slot_end = slot_start + timedelta(minutes=duration_minutes)

                    # Step 5: check against existing confirmed appointments (LIVE query, no caching)
                    conflict = db.query(Appointment).filter(
                        Appointment.practitioner_id == prac.id,
                        Appointment.status == "confirmed",
                        Appointment.time_range.op("&&")(
                            f"[{slot_start.isoformat()},{slot_end.isoformat()})"
                        ),
                    ).first()

                    if not conflict:
                        results.append({
                            "practitioner_id": str(prac.id),
                            "practitioner_name": prac.name,
                            "branch_id": str(prac.branch_id),
                            "start": slot_start,
                            "end": slot_end,
                        })

                    slot_start += timedelta(minutes=duration_minutes)

            current_day += timedelta(days=1)

    # Step 6: sort earliest first — this is what makes "earliest slot across branches" work correctly
    results.sort(key=lambda r: r["start"])
    return results