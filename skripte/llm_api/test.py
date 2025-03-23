from dotenv import load_dotenv
from groq import Groq
import os

# Relativer Pfad zur .env Datei (eine Ebene höher als /skripte)
env_path = os.path.join(os.path.dirname(__file__), "../../.env")
load_dotenv(env_path)


client = Groq(
    # API-KEY aus der .env Datei
    api_key = os.getenv("GROQ_API_KEY"),
)

chat_completion = client.chat.completions.create(
    messages=[
        {
            "role": "user",
            "content": "Explain the importance of fast language models",
        }
    ],
    model="llama-3.3-70b-versatile",
)

print(chat_completion.choices[0].message.content)