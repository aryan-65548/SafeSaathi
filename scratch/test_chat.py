import sys
import os
import httpx
from jose import jwt
from dotenv import load_dotenv

load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET")
# Load settings from root .env file
JWT_ALGORITHM = "HS256"

# 1. Generate a mock access JWT
token_payload = {
    "sub": "1",
    "role": "user",
    "type": "access"
}
access_token = jwt.encode(token_payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
print("Generated Access Token:", access_token[:20] + "...")

# 2. Make chat request to legal-ai-service
headers = {
    "Authorization": f"Bearer {access_token}",
    "Content-Type": "application/json"
}

payload = {
    "message": "What constitutes stalking under BNS?",
    "history": []
}

url = "http://127.0.0.1:8004/legal/chat"

print("Sending chat request to:", url)
try:
    with httpx.Client(timeout=10.0) as client:
        res = client.post(url, headers=headers, json=payload)
        print("Status Code:", res.status_code)
        if res.status_code == 200:
            data = res.json()
            print("\n--- Assistant Answer ---")
            print(data["answer"])
            print("\n--- Citations Match ---")
            for cit in data["citations"]:
                print(f"- {cit['section_code']} | Score: {cit['relevance_score']} | Category: {cit['category']}")
        else:
            print("Error Details:", res.text)
except Exception as e:
    print("Request failed:", e)
