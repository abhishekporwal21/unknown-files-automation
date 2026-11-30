from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path

import requests

OPENAI_BASE = "https://api.openai.com/v1"


def _extract_text(response: dict) -> tuple[str, list[str]]:
    pieces: list[str] = []
    sources: list[str] = []
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "output_text" and part.get("text"):
                pieces.append(part["text"])
            for annotation in part.get("annotations", []):
                citation = annotation.get("url_citation", annotation)
                url = citation.get("url")
                if url and url not in sources:
                    sources.append(url)
    return "\n".join(pieces).strip(), sources


def generate_script(topic: dict, settings: dict) -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required for scheduled production runs.")

    model = os.getenv("OPENAI_TEXT_MODEL", "gpt-5.4-mini")
    prompt = f"""
Research this topic using the web search tool and prepare one accurate YouTube Short
for a Hindi/Hinglish channel called The Unknown Files Hindi.

Topic: {topic['topic']}
Angle: {topic.get('angle', '')}
Seed sources (verify them; do not assume they support every claim):
{json.dumps(topic.get('source_urls', []))}

Return ONLY a valid JSON object with these keys:
title (<=100 characters, Hindi/Hinglish hook, no misleading claim),
description (include a concise source note and #Shorts #HindiFacts #AmazingFacts),
tags (array of up to 15 strings),
narration (natural spoken Hinglish, 75-105 words, energetic, designed for 30-45 seconds),
visual_prompt (one detailed cinematic vertical 9:16 image prompt; no typography, no words, no logo),
fact_check_notes (2-4 specific claims with their source URLs).

Accuracy rules:
- Use reliable primary sources where possible (NASA, government, universities, peer-reviewed journals).
- Do not invent numbers, quotes, source titles, or causal explanations.
- Do not use a claim unless a source found by web search supports it.
- Distinguish an Earth day, solar day, sidereal day, year, and other definitions where relevant.
- If reliable evidence is weak or conflicting, return a JSON object with "reject": true and an explanation.
- Do not describe a generated illustration as authentic documentary footage.
- Use natural, easy-to-understand Hindi/Hinglish; avoid awkward literal translations.
"""

    result = requests.post(
        f"{OPENAI_BASE}/responses",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "tools": [{"type": "web_search"}],
            "input": prompt,
            "max_output_tokens": 2200,
            "text": {"format": {"type": "json_object"}},
        },
        timeout=150,
    )
    result.raise_for_status()
    text, cited_urls = _extract_text(result.json())
    if not text:
        raise RuntimeError("OpenAI returned no script text.")

    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.I)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"AI response was not valid JSON: {text[:600]}") from exc

    if data.get("reject"):
        raise RuntimeError(f"Topic rejected by fact-check: {data.get('explanation', 'insufficient evidence')}")
    required = ["title", "description", "narration", "visual_prompt"]
    missing = [key for key in required if not data.get(key)]
    if missing:
        raise RuntimeError("AI response missing required fields: " + ", ".join(missing))

    data["title"] = str(data["title"])[:100]
    data["tags"] = [str(tag)[:100] for tag in data.get("tags", [])[:15]]
    data["source_urls"] = list(dict.fromkeys(cited_urls + topic.get("source_urls", [])))
    data["fact_check_notes"] = data.get("fact_check_notes", [])
    data["fact_check_required"] = True
    data["topic_id"] = topic["id"]
    return data


def generate_visual(script: dict, settings: dict, output_path: Path) -> Path:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required to generate the visual.")

    model = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2.5-flare")
    prompt = (
        script["visual_prompt"]
        + " Cinematic editorial illustration for a science facts vertical video, "
        + "deep space atmosphere, dramatic lighting, rich electric-blue and warm-yellow "
        + "accents, clear central subject, visually legible on a phone, no text, no watermark."
    )
    response = requests.post(
        f"{OPENAI_BASE}/images/generations",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": model, "prompt": prompt, "size": "1024x1536", "n": 1, "output_format": "png"},
        timeout=240,
    )
    response.raise_for_status()
    image_b64 = response.json().get("data", [{}])[0].get("b64_json")
    if not image_b64:
        raise RuntimeError("Image API response did not contain image bytes.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(base64.b64decode(image_b64))
    return output_path


def generate_voice(script: dict, settings: dict, output_path: Path) -> Path:
    api_key = os.getenv("ELEVENLABS_API_KEY")
    voice_id = os.getenv("ELEVENLABS_VOICE_ID")
    if not api_key or not voice_id:
        raise RuntimeError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are required for narration.")

    model_id = os.getenv("ELEVENLABS_MODEL_ID", "eleven_v4")
    response = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        json={
            "text": script["narration"],
            "model_id": model_id,
            "language_code": "hi",
        },
        timeout=180,
    )
    response.raise_for_status()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(response.content)
    return output_path
