from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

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
        raise RuntimeError("No queued topics available. Add researched topics to content/topics/topics.json.")

    timezone_name = settings["schedule"].get("timezone", "Asia/Kolkata")
    now = datetime.now(ZoneInfo(timezone_name))
    slot = os.getenv("PIPELINE_SLOT")
    if slot not in {"1", "2"}:
        slot = "1" if now.hour < 16 else "2"

    # Consecutive daily slots select different queued topics when at least two exist.
    # Two consecutive indices per day prevent the second slot from repeating tomorrow's first.
    index = (now.date().toordinal() * 2 + int(slot) - 1) % len(queued)
    return queued[index]


def create_dry_run_script(topic: dict, settings: dict) -> dict:
    return {
        "title": f"{topic['topic']} 😱 | Amazing Facts #Shorts"[:100],
        "description": (
            f"{topic['topic']}\n\n"
            "Sample dry-run only. Review all claims and sources before publishing.\n"
            "#Shorts #HindiFacts #AmazingFacts"
        ),
        "tags": settings["publishing"]["tags"],
        "narration": f"Kya aap jaante hain? {topic['topic']}. "
                     f"{topic.get('angle', 'Iske peeche ki science interesting hai.')} "
                     "Aise hi facts ke liye The Unknown Files Hindi ko follow karein!",
        "source_urls": topic.get("source_urls", []),
        "fact_check_required": True,
        "dry_run_sample": True,
    }


def write_script(topic: dict, script: dict, settings: dict) -> Path:
    out = ROOT / settings["content"]["scripts_dir"]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{slugify(topic['id'])}-{os.getenv('GITHUB_RUN_NUMBER', 'local')}.json"
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def render_placeholder_video(topic: dict, settings: dict) -> Path:
    """Render a labelled placeholder for safe testing; never treat it as production content."""
    out_dir = ROOT / settings["content"]["rendered_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / f"{slugify(topic['id'])}-dry-run.mp4"
    width = int(settings["channel"]["width"])
    height = int(settings["channel"]["height"])
    duration = int(settings["channel"]["target_duration_seconds"])
    drawtext = (
        "drawtext=text='THE UNKNOWN FILES':fontcolor=yellow:fontsize=58:"
        "x=(w-text_w)/2:y=h*0.18,"
        "drawtext=text='DRY RUN — NOT FOR PUBLISHING':fontcolor=white:fontsize=38:"
        "x=(w-text_w)/2:y=h*0.42"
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
    parser.add_argument("--dry-run", action="store_true", help="Create a labelled placeholder; never upload")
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

    if args.dry_run:
        script = create_dry_run_script(topic, settings)
        video_path = render_placeholder_video(topic, settings)
    else:
        from app.ai_pipeline import generate_script, generate_visual, generate_voice
        from app.media import render_short

        script = generate_script(topic, settings)
        base = slugify(topic["id"]) + "-" + os.getenv("GITHUB_RUN_NUMBER", "local")
        images_dir = ROOT / settings["content"]["images_dir"]
        audio_dir = ROOT / settings["content"]["audio_dir"]
        images_dir.mkdir(parents=True, exist_ok=True)
        audio_dir.mkdir(parents=True, exist_ok=True)
        image_path = generate_visual(script, settings, images_dir / f"{base}.png")
        audio_path = generate_voice(script, settings, audio_dir / f"{base}.mp3")
        video_path = render_short(
            image_path, audio_path, script["narration"], settings,
            ROOT / settings["content"]["rendered_dir"] / f"{base}.mp4",
        )

    script_path = write_script(topic, script, settings)
    logging.info("Script: %s", script_path.relative_to(ROOT))
    logging.info("Video: %s", video_path.relative_to(ROOT))
    logging.info("Source URLs: %s", ", ".join(script.get("source_urls", [])) or "none")
    logging.warning("Generated factual content must be reviewed before public release.")

    publishing_enabled = os.getenv("ENABLE_YOUTUBE_PUBLISH", "false").lower() == "true"
    if args.dry_run and publishing_enabled:
        raise RuntimeError("Refusing to publish from a --dry-run execution.")
    if not args.dry_run and publishing_enabled:
        from app.youtube_publisher import upload_video
        video_id = upload_video(video_path, script, settings)
        logging.info("Uploaded to YouTube: https://www.youtube.com/watch?v=%s", video_id)
    else:
        logging.info("YouTube upload skipped. Set ENABLE_YOUTUBE_PUBLISH=true only after validation.")


if __name__ == "__main__":
    main()
