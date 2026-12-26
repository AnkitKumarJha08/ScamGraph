import os
import requests
from dotenv import load_dotenv

load_dotenv()


def send_otp_email(to_email: str, otp: str) -> bool:
    """Send a 6-digit OTP email via Resend API."""
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("RESEND_FROM", "ScamGraph <onboarding@resend.dev>").strip()

    if not api_key:
        print(f"\n[DEV MODE EMAIL] To: {to_email} | Code: {otp} (expires in 10 min)\n")
        return False

    url = "https://api.resend.com/emails"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "from": sender,
        "to": [to_email],
        "subject": "Your ScamGraph Verification Code",
        "html": f"""
            <div style="font-family: sans-serif; padding: 16px;">
                <h2>ScamGraph Verification</h2>
                <p>Your 6-digit OTP code is:</p>
                <h1 style="letter-spacing: 4px; color: #0f172a;">{otp}</h1>
                <p>This code expires in <strong>10 minutes</strong>.</p>
            </div>
        """,
    }

    response = requests.post(url, json=payload, headers=headers, timeout=15)
    response.raise_for_status()
    print(f"[OTP EMAIL SENT] To: {to_email}")
    return True