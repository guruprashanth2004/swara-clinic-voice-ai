import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Boolean, DateTime, ForeignKey, Text, Integer
)
from sqlalchemy.dialects.postgresql import UUID, TSTZRANGE
from sqlalchemy.orm import relationship
from sqlalchemy.schema import CheckConstraint
from .database import Base


class Branch(Base):
    __tablename__ = "branches"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)          # "HSR Layout"
    address = Column(Text, nullable=False)
    phone = Column(String, nullable=False)
    cliniko_business_id = Column(String, nullable=True)  # link to Cliniko

    practitioners = relationship("Practitioner", back_populates="branch")


class Practitioner(Base):
    __tablename__ = "practitioners"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    name = Column(String, nullable=False)           # "Dr. Jayashree M Biradar"
    specialty = Column(String, nullable=False)       # "Periodontology"
    cliniko_practitioner_id = Column(String, nullable=True)

    branch = relationship("Branch", back_populates="practitioners")

class PractitionerSchedule(Base):
    __tablename__ = "practitioner_schedules"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    practitioner_id = Column(UUID(as_uuid=True), ForeignKey("practitioners.id"), nullable=False)
    day_of_week = Column(Integer, nullable=False)   # 0 = Monday ... 6 = Sunday
    start_time = Column(String, nullable=False)     # "10:00" (24hr, stored as string for simplicity)
    end_time = Column(String, nullable=False)        # "13:00"

class AppointmentType(Base):
    __tablename__ = "appointment_types"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)            # "Root Canal"
    duration_minutes = Column(Integer, nullable=False)
    cliniko_appointment_type_id = Column(String, nullable=True)


class Patient(Base):
    __tablename__ = "patients"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone_number = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    cliniko_patient_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Appointment(Base):
    __tablename__ = "appointments"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id"), nullable=False)
    practitioner_id = Column(UUID(as_uuid=True), ForeignKey("practitioners.id"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    appointment_type_id = Column(UUID(as_uuid=True), ForeignKey("appointment_types.id"), nullable=False)

    time_range = Column(TSTZRANGE, nullable=False)   # <-- the key column, explained below

    status = Column(String, nullable=False, default="confirmed")
    # confirmed | cancelled | completed

    idempotency_key = Column(String, unique=True, nullable=False, index=True)

    pms_sync_status = Column(String, nullable=False, default="pending")
    # pending | synced | failed
    cliniko_appointment_id = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CallSession(Base):
    __tablename__ = "call_sessions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    caller_phone = Column(String, nullable=False, index=True)
    call_id = Column(String, nullable=False)          # Bolna's call id
    status = Column(String, nullable=False, default="active")
    # active | completed | dropped
    state_snapshot = Column(Text, nullable=True)       # JSON string: what was mid-flight
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class OutboundCallAttempt(Base):
    __tablename__ = "outbound_call_attempts"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id"), nullable=False)
    phone_number = Column(String, nullable=False, index=True)
    purpose = Column(Text, nullable=False)             # "reminder to reschedule appt #123"
    related_appointment_id = Column(UUID(as_uuid=True), ForeignKey("appointments.id"), nullable=True)
    status = Column(String, nullable=False, default="attempted")
    # attempted | answered | unanswered
    created_at = Column(DateTime, default=datetime.utcnow)