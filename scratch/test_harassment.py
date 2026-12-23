import httpx
from jose import jwt
from dotenv import load_dotenv
import os

load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = "HS256"

# 1. Generate JWT Access Token
token_payload = {
    "sub": "1",
    "role": "user",
    "type": "access"
}
access_token = jwt.encode(token_payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
print("Generated Token:", access_token[:20] + "...")

# 2. Call analyze endpoint
headers = {
    "Authorization": f"Bearer {access_token}",
    "Content-Type": "application/json"
}

payload = {
    "text": "I will find you and stalk you every day at your home address!"
}

url = "http://127.0.0.1:8005/harassment/analyze"
print("Sending test analysis request to:", url)

try:
    with httpx.Client(timeout=10.0) as client:
        res = client.post(url, headers=headers, json=payload)
        print("Status Code:", res.status_code)
        if res.status_code == 200:
            data = res.json()
            print("\n--- Classifier Output ---")
            print(f"Is Toxic: {data['is_toxic']}")
            print(f"Toxicity Score: {data['toxicity_score']}")
            print("Category Scores:")
            for cat, score in data["categories"].items():
                print(f"  - {cat}: {score}")
            print(f"Explanation: {data['explanation']}")
            print(f"Suggested Action: {data['suggested_action']}")
        else:
            print("Error:", res.text)
except Exception as e:
    print("Request failed:", e)
