# The Unknown Files Hindi — Shorts Automation

Automated production pipeline for a faceless Hindi/Hinglish facts channel.

## Publishing plan
- Two Shorts per day: **13:00 IST** and **19:00 IST**.
- Scheduler uses GitHub Actions (UTC cron: 07:30 and 13:30).
- Default pipeline mode is **dry-run**. Enable publishing only after credentials and an end-to-end private upload test.

## What this repository does
1. Builds a topic/script from a small curated topic queue.
2. Creates narration audio using ElevenLabs (optional provider).
3. Creates visual assets using OpenAI image generation (optional provider).
4. Renders a vertical MP4 using FFmpeg.
5. Optionally uploads a video to YouTube using OAuth and the YouTube Data API.

Provider keys are optional for local dry-run mode. The initial implementation has a deterministic fallback so the pipeline can validate its structure without paid API calls. No API key, OAuth token, or client secret belongs in source control.

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.main --dry-run
```

The dry run creates a sample script and a placeholder vertical video in `content/rendered/`. FFmpeg must be installed and available on PATH.

## GitHub Actions setup
Add these repository secrets only when ready:
- `OPENAI_API_KEY` (optional; topic/script and image generation integration)
- `ELEVENLABS_API_KEY` (optional; narration provider)
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

Set repository variable `ENABLE_YOUTUBE_PUBLISH` to `false` initially. Keep `PUBLISH_PRIVACY` as `private` during validation. Change to `true` and `public` only after confirming the Google Cloud project, OAuth consent, YouTube API access, channel ownership, and upload behavior. YouTube API projects that have not passed the applicable audit may be restricted to private uploads.

The workflow is scheduled for 07:30 and 13:30 UTC (13:00 and 19:00 India Standard Time). GitHub scheduled workflows can start later than the requested minute. You can also run the workflow manually.

## Required manual steps before public automation
1. Create/configure a Google Cloud project and enable YouTube Data API v3.
2. Configure OAuth consent and create an OAuth client.
3. Authorize the channel and securely obtain a refresh token with upload scope.
4. Add secrets to GitHub Actions.
5. Run workflow manually with publishing disabled and inspect the MP4.
6. Test an upload with privacy `private`; verify title, description, processing, and channel.
7. Confirm API project audit/verification requirements before enabling public uploads.

## Important safeguards
- The scheduled workflow does **not** publish by default.
- Never commit `.env`, OAuth tokens, service account keys, or generated personal credentials.
- Review generated factual claims before public publishing. Use primary sources for science/history claims.
- Keep music rights, image rights, and YouTube synthetic/altered-content disclosures in mind.
- Do not assume generated thumbnails are automatically attached; YouTube thumbnail API access has separate requirements.

## Configuration
See `config/settings.yaml` and `.env.example`. The topic queue is `content/topics/topics.json`.

## Project structure
```
app/                  Python pipeline
config/               Channel and publishing settings
content/topics/       Topic queue
content/scripts/      Generated scripts
content/audio/        Narration files
content/images/       Visual assets
content/rendered/     Final MP4 files
.github/workflows/    Scheduled runner
```

This project is a starter implementation, not a promise of unattended public publishing. Provider integration, credentials, quality checks, and a successful YouTube private-upload test are prerequisites.
