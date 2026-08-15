from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional, List
from uuid import UUID


class FindSlotsRequest(BaseModel):
    date_from: date
    date_to: date
    appointment_type: str          # e.g. "Consultation" — we look up duration from this
    branch_id: Optional[UUID] = None
    branch_name: Optional[str] = None     # allow lookup by name too, easier for the agent
    practitioner_id: Optional[UUID] = None
    specialty: Optional[str] = None
    day_of_week_filter: Optional[List[int]] = None   # 0=Mon ... 6=Sun
    time_of_day_from: Optional[str] = None            # "16:00"
    time_of_day_to: Optional[str] = None              # "20:00"


class SlotResult(BaseModel):
    practitioner_id: UUID
    practitioner_name: str
    branch_id: UUID
    branch_name: str
    start: datetime
    end: datetime


class FindSlotsResponse(BaseModel):
    slots: List[SlotResult]
    count: int

class BookAppointmentRequest(BaseModel):
    patient_phone: str
    patient_name: Optional[str] = None
    practitioner_id: UUID
    branch_id: UUID
    appointment_type: str
    start_time: datetime
    idempotency_key: str


class BookAppointmentResponse(BaseModel):
    status: str          # "confirmed" | "already_booked" | "conflict"
    appointment_id: Optional[UUID] = None
    message: str

class RescheduleAppointmentRequest(BaseModel):
    appointment_id: UUID
    new_start_time: datetime
    idempotency_key: str


class CancelAppointmentRequest(BaseModel):
    appointment_id: UUID
    idempotency_key: str


class AppointmentActionResponse(BaseModel):
    status: str        # "confirmed" | "already_done" | "conflict" | "not_found"
    appointment_id: Optional[UUID] = None
    message: str

class IdentifyPatientRequest(BaseModel):
    phone_number: str


class UpcomingAppointmentInfo(BaseModel):
    appointment_id: UUID
    practitioner_name: str
    branch_name: str
    start_time: datetime
    status: str


class IdentifyPatientResponse(BaseModel):
    is_returning_patient: bool
    patient_name: Optional[str] = None
    upcoming_appointments: List[UpcomingAppointmentInfo] = []
    open_call_session: Optional[str] = None   # e.g. "dropped" if there's a recent incomplete call
    session_context: Optional[str] = None      # human-readable summary for the agent to use