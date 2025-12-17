import requests
import re
from config import GROQ_API_KEY

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

HEADERS = {
    "Authorization": f"Bearer {GROQ_API_KEY}",
    "Content-Type": "application/json"
}

def extract_number(pattern, text):
    m = re.search(pattern, text)
    return int(m.group(1)) if m else 0

def analyze_food_text(food_text):
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a calorie estimator.\n"
                    "Reply ONLY in this format:\n"
                    "Calories: <number>\n"
                    "Protein: <number>\n"
                    "Carbs: <number>\n"
                    "Fat: <number>"
                )
            },
            {
                "role": "user",
                "content": food_text
            }
        ],
        "temperature": 0.1
    }

    r = requests.post(GROQ_URL, headers=HEADERS, json=payload, timeout=20)

    data = r.json()["choices"][0]["message"]["content"]

    return {
        "cal": extract_number(r"Calories[:\-]?\s*(\d+)", data),
        "protein": extract_number(r"Protein[:\-]?\s*(\d+)", data),
        "carbs": extract_number(r"Carbs[:\-]?\s*(\d+)", data),
        "fat": extract_number(r"Fat[:\-]?\s*(\d+)", data),
    }
