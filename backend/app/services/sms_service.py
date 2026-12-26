import os
import requests
from dotenv import load_dotenv

load_dotenv()


def send_otp_sms(phone_number: str, otp: str) -> bool:
    """Send a 6-digit OTP via SmsHorizon."""
    user = os.getenv("SMSHORIZON_USER", "").strip()
    api_key = os.getenv("SMSHORIZON_API_KEY", "").strip()
    sender_id = os.getenv("SMSHORIZON_SENDER_ID", "HORIZN").strip()

    if not user or not api_key:
        print(f"\n[DEV MODE SMS] To: {phone_number} | Code: {otp} (expires in 10 min)\n")
        return False

    message = (
        f"OTP for your new user account registration is: {otp}\n\n"
        f"- SmsHorizon"
    )

    url = "https://smshorizon.co.in/api/sendsms.php"
    params = {
        "user": user,
        "apikey": api_key,
        "mobile": phone_number,
        "message": message,
        "senderid": sender_id,
        "type": "txt",
    }

    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()
    print(f"[SMSHORIZON RESPONSE] {response.text.strip()}")
    return True