# gradio_app.py
"""
Updated Gradio interface for the multimodal fake-news agent project.
- Allows: upload image and/or audio, run local analysis pipeline (claims -> verify -> publish)
- Shows: STT result, extracted claims, verification summary, and playback TTS if available.
This file uses functions from multimodal_analyzer, verifier, publisher modules. It avoids startup network calls.
"""

import os
import asyncio
import gradio as gr

from multimodal_analyzer import analyze_text_item, analyze_image_url, analyze_audio_file
from verifier import verify_claim
from publisher import publish, UI_QUEUE  # publish uses TTS wrapper internally

# Async helper to run async functions from sync Gradio handlers
def run_async(coro):
    return asyncio.get_event_loop().run_until_complete(coro)

def process_inputs(audio, image, text_input):
    """
    audio: filepath or None
    image: filepath or None (local)
    text_input: optional manual text to analyze
    Returns: stt_text, claims_list, verification_text, tts_path (or None)
    """
    stt_text = ""
    if audio:
        try:
            stt_claims = run_async(analyze_audio_file(audio))
            stt_text = " ".join(stt_claims) if stt_claims else ""
        except Exception as e:
            stt_text = f"STT error: {e}"
    else:
        stt_text = "No audio provided."

    # build a combined text to extract claims from
    combined_text = (text_input or "")
    if stt_text and not stt_text.startswith("STT error"):
        combined_text += " " + stt_text

    claims = []
    try:
        if image:
            img_claims = run_async(analyze_image_url(image))
            claims.extend(img_claims)
    except Exception as e:
        claims.append(f"Image analysis error: {e}")

    if combined_text.strip():
        text_item = {"title": "User input", "text": combined_text}
        try:
            text_claims = run_async(analyze_text_item(text_item))
            claims.extend(text_claims)
        except Exception as e:
            claims.append(f"Text analysis error: {e}")

    # dedupe and keep short list
    unique_claims = []
    seen = set()
    for c in claims:
        if c and c not in seen:
            seen.add(c)
            unique_claims.append(c)

    # verify first claim for demo (or loop through all)
    verification_summary = ""
    tts_path = None
    if unique_claims:
        try:
            verification = run_async(verify_claim(unique_claims[0]))
            # publish synchronously to queue (publisher.publish will handle TTS)
            run_async(publish(verification, origin="gradio_manual", synthesize_audio=True))
            verification_summary = f"Claim: {verification.get('claim')}\nVerdict: {verification.get('severity')} (score={verification.get('score'):.2f})"
            # try to pull latest from UI_QUEUE for the audio created by publisher
            try:
                # non-blocking get: UI_QUEUE is asyncio.Queue; access via loop
                q_item = asyncio.get_event_loop().run_until_complete(UI_QUEUE.get())
                tts_path = q_item.get("audio")
                # Put it back? For demo we consume it. In production track published items.
            except Exception:
                tts_path = None
        except Exception as e:
            verification_summary = f"Verification error: {e}"
    else:
        verification_summary = "No claims detected."

    return stt_text, "\n".join(unique_claims[:5]), verification_summary, tts_path

# Build Gradio interface
with gr.Blocks() as demo:
    gr.Markdown("# Multimodal Fake-News Quick Analyzer")
    with gr.Row():
        with gr.Column():
            audio_in = gr.Audio(label="Upload audio (speech)", source="upload", type="filepath")
            image_in = gr.Image(label="Upload image (meme / screenshot)", type="filepath")
            text_in = gr.Textbox(label="Optional text input (article or claim)", lines=4)
            run_btn = gr.Button("Analyze")
        with gr.Column():
            stt_out = gr.Textbox(label="Speech to text", lines=4)
            claims_out = gr.Textbox(label="Extracted claims", lines=6)
            ver_out = gr.Textbox(label="Verification summary", lines=6)
            audio_player = gr.Audio(label="Generated TTS (if any)", type="filepath")

    run_btn.click(process_inputs, inputs=[audio_in, image_in, text_in], outputs=[stt_out, claims_out, ver_out, audio_player])

if __name__ == "__main__":
    demo.launch(debug=True)
