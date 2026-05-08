import google.generativeai as genai
import os
from dotenv import load_dotenv

# Load your .env file
load_dotenv()

# Get the key from your environment
api_key = os.getenv("GOOGLE_API_KEY") 
genai.configure(api_key=api_key)

print("Fetching your available models...\n")

try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"✅ {m.name}")
except Exception as e:
    print(f"❌ Error: {e}")