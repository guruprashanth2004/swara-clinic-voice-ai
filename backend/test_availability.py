from datetime import date, timedelta
from app.database import SessionLocal
from app.availability import get_available_slots

db = SessionLocal()

today = date.today()
slots = get_available_slots(
    db,
    date_from=today,
    date_to=today + timedelta(days=3),
    duration_minutes=20,
)

print(f"Found {len(slots)} slots. First 10:")
for s in slots[:10]:
    print(f"  {s['practitioner_name']} — {s['start']} to {s['end']}")


db.close()