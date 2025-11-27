# multimodal_analyzer.py
# Extract candidate claims from any text, analyze images via your vision LLM, transcribe audio via your STT helper.
# Uses: brain_of_doctor.encode_image / analyze_image_with_query and voice_of_patient.transcribe_with_groq. :contentReference[oaicite:3]{index=3}:contentReference[oaicite:4]{index=4}

import os
import re
from typing import List, Dict
import asyncio

from brain_of_doctor import encode_image, analyze_image_with_query   # :contentReference[oaicite:5]{index=5}
from voice_of_patient import transcribe_with_groq                   # :contentReference[oaicite:6]{index=6}

# Broad claim keywords for general fake-news detection
CLAIM_KEYWORDS = [
    "claims", "claim", "reported", "report", "says", "saying", "announced", "announces",
    "confirms", "conflict", "fake", "hoax", "debunk", "false", "misleading", "viral",
    "breaking", "exclusive", "sources say", "leaked", "study", "research", "evidence", "proves"
]

def _split_sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', (text or "").strip()) if s.strip()]

def extract_claims_from_text(text: str) -> List[str]:
    claims = []
    for s in _split_sentences(text):
        if len(s.split()) < 5:
            continue
        low = s.lower()
        if any(k in low for k in CLAIM_KEYWORDS):
            claims.append(s)
    return claims

async def analyze_text_item(item: Dict) -> List[str]:
    text = ((item.get("title") or "") + ". " + (item.get("text") or "")).strip()
    return extract_claims_from_text(text)

async def analyze_image_url(image_url: str) -> List[str]:
    try:
        b64 = encode_image(image_url)  # uses your helper to base64 encode local path or URL. :contentReference[oaicite:7]{index=7}
        prompt = "List any assertive claims, headlines, or textual assertions visible in this image (one per line)."
        resp = analyze_image_with_query(prompt, model="meta-llama/llama-4-scout-17b-16e-instruct", encode_image=b64)
        return extract_claims_from_text(resp)
    except Exception as e:
        print("analyze_image_url error:", e)
        return []

async def analyze_audio_file(filepath: str) -> List[str]:
    try:
        txt = transcribe_with_groq(GROQ_API_KEY=os.getenv("GROQ_API_KEY"), stt_model="whisper-large-v3", audio_filepath=filepath)
        return extract_claims_from_text(txt)
    except Exception as e:
        print("analyze_audio_file error:", e)
        return []
