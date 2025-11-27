# human_dashboard.py
import gradio as gr
import asyncio
import threading

from publisher import UI_QUEUE, HUMAN_QUEUE

# store the latest message to show in UI
latest_update = {"text": "", "audio": None, "meta": None}

async def forward_updates():
    """
    Continuously pulls updates from UI_QUEUE and HUMAN_QUEUE.
    Updates the global variable 'latest_update'.
    """
    while True:
        # Check UI queue
        try:
            item = await asyncio.wait_for(UI_QUEUE.get(), timeout=0.5)
            latest_update.update(item)
        except asyncio.TimeoutError:
            pass

        # Check Human queue (escalations)
        try:
            item = await asyncio.wait_for(HUMAN_QUEUE.get(), timeout=0.5)
            latest_update.update(item)
        except asyncio.TimeoutError:
            pass

        await asyncio.sleep(0.1)

def start_background_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(forward_updates())

def get_latest():
    """Function polled by Gradio every second to update UI."""
    return (
        latest_update.get("text", ""),
        latest_update.get("audio"),
    )

def launch_dashboard():
    threading.Thread(target=start_background_loop, daemon=True).start()

    with gr.Blocks() as demo:
        gr.Markdown("# 🛡️ Agentic Fake-News Human Review Dashboard")

        gr.Markdown("### Latest Update (Auto-Refreshed Every 1s)")

        text_box = gr.Textbox(
            label="Incoming Update",
            value="",
            lines=15
        )

        audio_box = gr.Audio(
            label="Generated Alert Audio (if available)",
            type="filepath"
        )

        approve_btn = gr.Button("Approve")
        reject_btn = gr.Button("Reject")

        def approve():
            return "Approved ✔"

        def reject():
            return "Rejected ✘"

        # Poll new updates
        text_box.load(get_latest, None, text_box, every=1)
        audio_box.load(get_latest, None, audio_box, every=1)

        approve_btn.click(approve, None, text_box)
        reject_btn.click(reject, None, text_box)

        demo.launch(server_port=7861, share=False)

if __name__ == "__main__":
    launch_dashboard()
