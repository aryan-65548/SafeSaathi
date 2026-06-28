import httpx

GATEWAY_URL = "http://127.0.0.1:8002"
EMAIL = "test@example.com"
OTP = "836488"
NEW_PASSWORD = "newsecurepassword123"

print("Testing Password Reset Endpoint...")
try:
    res = httpx.post(
        f"{GATEWAY_URL}/auth/reset-password",
        json={
            "email": EMAIL,
            "otp": OTP,
            "new_password": NEW_PASSWORD
        }
    )
    print("Reset Status Code:", res.status_code)
    print("Reset Response:", res.json())
except Exception as e:
    print("Reset Request failed:", e)
