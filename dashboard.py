# dashboard.py
import gradio as gr
import asyncio

from publisher import UI_QUEUE

async def fetch_latest():
    """Fetch a single latest item from the queue."""
    try:
        item = await asyncio.wait_for(UI_QUEUE.get(), timeout=1.0)
        text = item.get("text", "")
        audio = item.get("audio", None)
        return text, audio
    except asyncio.TimeoutError:
        return "No new updates.", None

def get_latest_sync():
    """Convert async fetch to sync for Gradio."""
    return asyncio.get_event_loop().run_until_complete(fetch_latest())

with gr.Blocks() as demo:
    gr.Markdown("# 🔍 Sachbol Ai Agent")
    
    text_out = gr.Textbox(label="Latest Update", lines=12)
    audio_out = gr.Audio(label="Audio (if any)", type="filepath")

    refresh_btn = gr.Button("Refresh")

    refresh_btn.click(get_latest_sync, None, [text_out, audio_out])

demo.launch(server_port=7862)

