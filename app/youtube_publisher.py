from __future__ import annotations

import os
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def upload_video(video_path: Path, script: dict, settings: dict) -> str:
    required = [
        "YOUTUBE_CLIENT_ID",
        "YOUTUBE_CLIENT_SECRET",
        "YOUTUBE_REFRESH_TOKEN",
    ]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing YouTube OAuth environment variables: " + ", ".join(missing))
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise RuntimeError(f"Video file is missing or empty: {video_path}")

    privacy = os.getenv("PUBLISH_PRIVACY", settings["publishing"]["privacy_status"]).lower()
    if privacy not in {"private", "unlisted", "public"}:
        raise ValueError("PUBLISH_PRIVACY must be private, unlisted, or public.")

    credentials = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)

    expected_channel_id = settings["channel"].get("youtube_channel_id")
    channel_response = youtube.channels().list(part="id", mine=True).execute()
    authorized_channel_ids = [
        item.get("id") for item in channel_response.get("items", [])
    ]
    if not authorized_channel_ids:
        raise RuntimeError("The OAuth user has no accessible YouTube channel.")
    if expected_channel_id and expected_channel_id not in authorized_channel_ids:
        raise RuntimeError(
            "OAuth is connected to a different YouTube channel. "
            f"Expected {expected_channel_id}; authorized: {authorized_channel_ids}"
        )

    title = str(script["title"]).replace("<", "").replace(">", "")[:100]
    description = str(script["description"]).replace("<", "").replace(">", "")[:5000]
    tags = [str(tag).replace("<", "").replace(">", "")[:100] for tag in script.get("tags", [])[:30]]

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": str(settings["publishing"]["category_id"]),
            "defaultLanguage": "hi",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": bool(settings["publishing"]["made_for_kids"]),
            "containsSyntheticMedia": bool(settings["publishing"].get("contains_synthetic_media", True)),
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(
            str(video_path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=8 * 1024 * 1024,
        ),
    )
    response = request.execute()
    video_id = response.get("id")
    if not video_id:
        raise RuntimeError(f"YouTube returned no video id: {response}")
    return video_id
