from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def read_settings() -> dict:
    with (ROOT / "config" / "settings.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def slugify(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9-]+", "-", value.strip().lower())
    return value.strip("-")[:70] or "short"


def choose_topic(settings: dict) -> dict:
    queue_path = ROOT / settings["content"]["topic_queue"]
    topics = json.loads(queue_path.read_text(encoding="utf-8"))
    queued = [item for item in topics if item.get("status") == "queued"]
    if not queued:
        raise RuntimeError("No queued topics available. Add topics to content/topics/topics.json.")
    return queued[0]


def create_script(topic: dict, settings: dict) -> dict:
    # Safe deterministic starter script. Replace with reviewed LLM generation when configured.
    title = f"{topic['topic']} 😱 | Amazing Facts #Shorts"
    narration = (
        f"Kya aap jaante hain? {topic['topic']}. "
        f"{topic.get('angle', 'Iske peeche ki science kaafi interesting hai.')} "
        "Aise hi verified facts ke liye The Unknown Files Hindi ko follow karein!"
    )
    return {
        "title": title[:100],
        "description": (
            f"{topic['topic']}\n\n"
            "More amazing facts in Hindi. Subscribe to The Unknown Files Hindi.\n"
            "#Shorts #HindiFacts #AmazingFacts"
        ),
        "tags": settings["publishing"]["tags"],
        "narration": narration,
        "source_urls": topic.get("source_urls", []),
        "fact_check_required": True,
    }


def write_script(topic: dict, script: dict, settings: dict) -> Path:
    out = ROOT / settings["content"]["scripts_dir"]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{slugify(topic['id'])}.json"
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def render_placeholder_video(topic: dict, script: dict, settings: dict) -> Path:
    """Render an honest text-card placeholder; replace with licensed/generated visuals for production."""
    out_dir = ROOT / settings["content"]["rendered_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / f"{slugify(topic['id'])}.mp4"
    width = int(settings["channel"]["width"])
    height = int(settings["channel"]["height"])
    duration = int(settings["channel"]["target_duration_seconds"])
    drawtext = (
        "drawtext=text='THE UNKNOWN FILES':fontcolor=yellow:fontsize=58:"
        "x=(w-text_w)/2:y=h*0.18,"
        "drawtext=text='FACT CHECK REQUIRED':fontcolor=white:fontsize=46:"
        "x=(w-text_w)/2:y=h*0.42,"
        "drawtext=text='See narration script in repository':fontcolor=white:fontsize=32:"
        "x=(w-text_w)/2:y=h*0.55"
    )
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i",
        f"color=c=0x111827:s={width}x{height}:r={settings['channel']['fps']}:d={duration}",
        "-vf", drawtext, "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("FFmpeg is not installed or not on PATH.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"FFmpeg render failed: {exc.stderr[-1500:]}") from exc
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="The Unknown Files Hindi content pipeline")
    parser.add_argument("--dry-run", action="store_true", help="Never upload to YouTube")
    parser.add_argument("--topic-id", help="Use a specific topic id from the topic queue")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = read_settings()
    topic = choose_topic(settings)
    if args.topic_id:
        queue = json.loads((ROOT / settings["content"]["topic_queue"]).read_text(encoding="utf-8"))
        topic = next((x for x in queue if x["id"] == args.topic_id), None)
        if topic is None:
            raise SystemExit(f"Unknown topic id: {args.topic_id}")

    script = create_script(topic, settings)
    script_path = write_script(topic, script, settings)
    video_path = render_placeholder_video(topic, script, settings)
    logging.info("Script: %s", script_path.relative_to(ROOT))
    logging.info("Rendered placeholder: %s", video_path.relative_to(ROOT))
    logging.info("Topic sources: %s", ", ".join(script["source_urls"]) or "none supplied")

    publishing_enabled = os.getenv("ENABLE_YOUTUBE_PUBLISH", "false").lower() == "true"
    if not args.dry_run and publishing_enabled:
        from app.youtube_publisher import upload_video
        upload_video(video_path, script, settings)
    else:
        logging.info("Upload skipped. Dry-run or publishing disabled.")


if __name__ == "__main__":
    main()
