import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("CLINIKO_API_KEY")
BASE_URL = os.getenv("CLINIKO_BASE_URL")

headers = {
    "User-Agent": "SwaraClinicVoiceAI (test@example.com)",  # Cliniko requires a User-Agent identifying your app
}

response = requests.get(
    f"{BASE_URL}/businesses",
    auth=(API_KEY, ""),   # API key as username, blank password — this is Cliniko's auth method
    headers=headers,
)

print("Status code:", response.status_code)
print("Response:", response.json())