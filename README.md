# The Unknown Files Hindi — Shorts Automation

Automation starter for the **The Unknown Files Hindi** channel (@UnknownFilesFacts).

## Target schedule
- 2 Shorts per day: **1:00 PM and 7:00 PM IST**.
- GitHub Actions cron: **07:30 and 13:30 UTC**.
- Slot 1 and slot 2 select different queued topics when at least two remain.

## Production flow
1. Select a queued topic.
2. Use OpenAI Responses API with web search to research and draft a 30–45 second Hinglish script.
3. Generate one vertical visual using the OpenAI Images API.
4. Generate Hindi narration through ElevenLabs.
5. Render a 1080×1920 MP4 with a slow zoom and burned-in timed subtitles using FFmpeg.
6. Optionally upload to the connected YouTube channel through the YouTube Data API.

The workflow creates production assets on each scheduled run. It does **not** publish until `ENABLE_YOUTUBE_PUBLISH=true`. Generated science/fact content still needs editorial review; sources are saved with the script for checking.

## Required GitHub Actions secrets
Add these under **Settings → Secrets and variables → Actions → Secrets**:
- `OPENAI_API_KEY`
- `ELEVENLABS_API_KEY`
- `ELEVENLABS_VOICE_ID`
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

## Optional GitHub Actions variables
- `ENABLE_YOUTUBE_PUBLISH`: `false` initially; `true` after validation.
- `PUBLISH_PRIVACY`: `private` for the first upload; `public` for automatic public publishing after approval.
- `OPENAI_TEXT_MODEL`: defaults to `gpt-5.4-mini`.
- `OPENAI_IMAGE_MODEL`: defaults to `gpt-image-2.5-flare`.
- `ELEVENLABS_MODEL_ID`: defaults to `eleven_v4`.

## First-time setup
1. Use a Google Cloud project and enable **YouTube Data API v3**.
2. Create an OAuth client and configure the OAuth consent screen.
3. Generate an OAuth refresh token with both scopes:
   - `https://www.googleapis.com/auth/youtube.upload`
   - `https://www.googleapis.com/auth/youtube.readonly`
4. Add the secrets above in GitHub. Never put credentials in source files.
5. Run **Actions → Daily Shorts Pipeline → Run workflow** with `dry_run=true`. This should create a labelled placeholder only.
6. Add the API keys and voice ID, then run with `dry_run=false` and publishing disabled. Inspect the MP4 artifact, narration and sources.
7. Set `PUBLISH_PRIVACY=private` and `ENABLE_YOUTUBE_PUBLISH=true` for a test upload. Confirm that it lands on the expected channel.
8. Once the private upload is verified and the workflow is stable, set `PUBLISH_PRIVACY=public` for automatic public release at the scheduled runs.

## Costs and limitations
OpenAI web research/image generation and ElevenLabs narration are metered services. Their actual cost depends on model, audio length, output size and account plan; this repository cannot guarantee the two-per-day workflow will stay within ₹500/month. Check provider usage/billing before enabling the schedule. GitHub Actions usage may also be subject to account limits.

GitHub scheduled workflows are not guaranteed to start at the exact minute. A scheduled public upload becomes public when the upload completes, so a delayed Actions start can mean a delayed release.

## Safety and content quality
- A generated script stores source URLs and fact-check notes. Review material claims before enabling public publishing.
- Visuals are generated illustrations, not original documentary footage.
- The uploader sets YouTube's synthetic-media declaration flag. Check the channel's disclosure settings and applicable YouTube rules as they evolve.
- Never commit `.env`, OAuth tokens, client-secret files or provider keys.
- The workflow uses a non-public placeholder only for explicit dry runs; production runs fail when required AI credentials are missing.

## Local dry run
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.main --dry-run
```

FFmpeg/FFprobe and Noto Sans Devanagari fonts are needed for rendering. GitHub Actions installs these dependencies automatically.
