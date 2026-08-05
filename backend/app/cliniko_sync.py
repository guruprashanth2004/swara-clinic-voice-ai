import os
from dotenv import load_dotenv
load_dotenv()
import requests
from datetime import datetime

API_KEY = os.getenv("CLINIKO_API_KEY")
BASE_URL = os.getenv("CLINIKO_BASE_URL")
HEADERS = {"User-Agent": "SwaraClinicVoiceAI (test@example.com)"}


def _auth():
    return (API_KEY, "")


def find_or_create_cliniko_patient(patient) -> str | None:
    try:
        # Fetch patients and filter client-side by phone number
        # (Cliniko's q[] filter on nested phone number field returns 403 on trial accounts)
        search = requests.get(
            f"{BASE_URL}/patients",
            auth=_auth(),
            headers=HEADERS,
            timeout=10,
        )
        search.raise_for_status()
        results = search.json().get("patients", [])

        for p in results:
            for phone in p.get("patient_phone_numbers", []):
                if phone.get("number", "").replace(" ", "") == patient.phone_number.replace(" ", ""):
                    return p["id"]

        # Not found — create
        name_parts = (patient.name or "Unknown Patient").split(" ", 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else "Patient"

        create = requests.post(
            f"{BASE_URL}/patients",
            auth=_auth(),
            headers=HEADERS,
            json={
                "first_name": first_name,
                "last_name": last_name,
                "patient_phone_numbers": [{"number": patient.phone_number, "phone_type": "Mobile"}],
            },
            timeout=10,
        )
        create.raise_for_status()
        return create.json()["id"]

    except requests.RequestException as e:
        print(f"[cliniko_sync] Failed to find/create patient: {e}")
        return None


def create_cliniko_appointment(cliniko_patient_id, cliniko_practitioner_id, cliniko_business_id,
                                 cliniko_appointment_type_id, starts_at: datetime, ends_at: datetime) -> str | None:
    """
    Returns Cliniko appointment id on success, None on failure.
    """
    try:
        response = requests.post(
            f"{BASE_URL}/individual_appointments",
            auth=_auth(),
            headers=HEADERS,
            json={
                "patient_id": cliniko_patient_id,
                "practitioner_id": cliniko_practitioner_id,
                "business_id": cliniko_business_id,
                "appointment_type_id": cliniko_appointment_type_id,
                "starts_at": starts_at.isoformat(),
                "ends_at": ends_at.isoformat(),
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json()["id"]

    except requests.RequestException as e:
        print(f"[cliniko_sync] Failed to create appointment: {e}")
        return None