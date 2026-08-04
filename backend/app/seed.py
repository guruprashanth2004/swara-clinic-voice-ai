import uuid
from datetime import datetime, timedelta, time
from app.database import SessionLocal
from app.models import Branch, Practitioner, AppointmentType, Appointment

db = SessionLocal()

# ---------- 1. Branches ----------
hsr = Branch(
    id=uuid.uuid4(),
    name="HSR Layout",
    address="2341, 17th Cross Rd, Vanganahalli, 1st Sector, HSR Layout, Bengaluru 560102",
    phone="080-22585950",
)
btm = Branch(
    id=uuid.uuid4(),
    name="BTM Layout",
    address="Om Plaza, 7/8, 20th Main Rd, near Life Care Hospital, Old Madiwala, BTM 1st Stage, Bengaluru 560029",
    phone="8296383999",
)
db.add_all([hsr, btm])
db.commit()

# ---------- 2. Practitioners ----------
# Resident doctors
jayashree = Practitioner(id=uuid.uuid4(), branch_id=hsr.id, name="Dr. Jayashree M Biradar", specialty="Periodontology & Oral Implantology")
ekta = Practitioner(id=uuid.uuid4(), branch_id=hsr.id, name="Dr. Ekta Suman", specialty="General Dentistry")
puja = Practitioner(id=uuid.uuid4(), branch_id=btm.id, name="Dr. Puja Chatterjee", specialty="Oral & Maxillofacial Surgery")

# Floating specialists — we assign each a fixed branch presence for simplicity.
# Real clinics do this via a rota; we're hardcoding a simple weekly pattern for now.
anand_hsr = Practitioner(id=uuid.uuid4(), branch_id=hsr.id, name="Dr. Anand M", specialty="Orthodontics")
anand_btm = Practitioner(id=uuid.uuid4(), branch_id=btm.id, name="Dr. Anand M", specialty="Orthodontics")
parixeet_hsr = Practitioner(id=uuid.uuid4(), branch_id=hsr.id, name="Dr. Parixeet Patel", specialty="Pedodontics")
parixeet_btm = Practitioner(id=uuid.uuid4(), branch_id=btm.id, name="Dr. Parixeet Patel", specialty="Pedodontics")

practitioners = [jayashree, ekta, puja, anand_hsr, anand_btm, parixeet_hsr, parixeet_btm]
db.add_all(practitioners)
db.commit()

# ---------- 3. Appointment types ----------
types = {
    "Consultation": 20,
    "Scaling & Polishing": 30,
    "Root Canal": 60,
    "Braces Consultation": 30,
    "Child Dental Checkup": 20,
    "Implant Consultation": 30,
}
appt_types = {}
for name, mins in types.items():
    t = AppointmentType(id=uuid.uuid4(), name=name, duration_minutes=mins)
    db.add(t)
    appt_types[name] = t
db.commit()

print("Seed complete:")
print(f"  Branches: {db.query(Branch).count()}")
print(f"  Practitioners: {db.query(Practitioner).count()}")
print(f"  Appointment types: {db.query(AppointmentType).count()}")

# ---------- 4. Practitioner weekly schedules ----------
# day_of_week: 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
from app.models import PractitionerSchedule

schedules = [
    # Dr. Jayashree — HSR resident, works most days, split shift
    (jayashree.id, 0, "10:00", "13:00"), (jayashree.id, 0, "16:00", "20:00"),
    (jayashree.id, 1, "10:00", "13:00"), (jayashree.id, 1, "16:00", "20:00"),
    (jayashree.id, 2, "10:00", "13:00"), (jayashree.id, 2, "16:00", "20:00"),
    (jayashree.id, 3, "10:00", "13:00"), (jayashree.id, 3, "16:00", "20:00"),
    (jayashree.id, 4, "10:00", "13:00"), (jayashree.id, 4, "16:00", "20:00"),
    (jayashree.id, 5, "10:00", "14:00"),

    # Dr. Ekta — HSR resident, full days
    (ekta.id, 0, "10:00", "20:00"), (ekta.id, 1, "10:00", "20:00"),
    (ekta.id, 2, "10:00", "20:00"), (ekta.id, 3, "10:00", "20:00"),
    (ekta.id, 4, "10:00", "20:00"), (ekta.id, 5, "10:00", "18:00"),

    # Dr. Puja — BTM resident, full days
    (puja.id, 0, "10:00", "20:00"), (puja.id, 1, "10:00", "20:00"),
    (puja.id, 2, "10:00", "20:00"), (puja.id, 3, "10:00", "20:00"),
    (puja.id, 4, "10:00", "20:00"), (puja.id, 5, "10:00", "18:00"),

    # Dr. Anand M (Orthodontist) — Tue/Thu at HSR, Mon/Wed/Fri at BTM
    (anand_hsr.id, 1, "11:00", "17:00"), (anand_hsr.id, 3, "11:00", "17:00"),
    (anand_btm.id, 0, "11:00", "17:00"), (anand_btm.id, 2, "11:00", "17:00"), (anand_btm.id, 4, "11:00", "17:00"),

    # Dr. Parixeet Patel (Pedodontist) — Mon/Wed/Fri at HSR, Tue/Thu at BTM
    (parixeet_hsr.id, 0, "10:00", "14:00"), (parixeet_hsr.id, 2, "10:00", "14:00"), (parixeet_hsr.id, 4, "10:00", "14:00"),
    (parixeet_btm.id, 1, "10:00", "14:00"), (parixeet_btm.id, 3, "10:00", "14:00"),
]

for practitioner_id, dow, start, end in schedules:
    db.add(PractitionerSchedule(id=uuid.uuid4(), practitioner_id=practitioner_id, day_of_week=dow, start_time=start, end_time=end))

db.commit()
print(f"  Schedules: {db.query(PractitionerSchedule).count()}")

db.close()