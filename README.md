# YouTube Outlier Animator

A local workflow that finds videos performing unusually well compared with their
channels' recent uploads, then turns a selected topic signal into an original
animated explainer draft with synthetic narration.

The source video's title and public view statistics are used only to discover
topics. The generator is instructed not to reuse the source script, title,
structure, characters, claims, or footage. Every draft is marked for human
fact-checking. This project creates a local MP4; it does not upload or publish
to YouTube. Scenes with an `art` block are drawn as simple looping
cartoons; other scenes are animated typographic cards. Visual directions stay
in the draft JSON for reference and are not drawn automatically.

## Requirements

- Python 3.11+
- FFmpeg and `ffprobe` on `PATH`
- `espeak-ng` (recommended) or `espeak` for offline narration
- YouTube Data API v3 key
- Anthropic API key to use Claude (optional if using local Ollama)
- Internet access for YouTube Data API discovery

## Install

```bash
# Optional no-per-request-cost alternative to Claude:
# Install Ollama from https://ollama.com/download, then download a local model:
ollama pull qwen2.5:3b

# Install FFmpeg and espeak-ng using your operating system's package manager.
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e .
cp .env.example .env               # Windows: copy .env.example .env
```

Edit `.env` and set `YOUTUBE_API_KEY` and `ANTHROPIC_API_KEY`. The default
provider is Claude via the Anthropic API, using `claude-haiku-4-5-20251001`.
Anthropic API usage is billed separately; a Claude chat subscription does not
include API usage. Set `ANTHROPIC_MODEL` to another model enabled for your API
account. YouTube Data API use has a free daily quota, but requires a Google
Cloud project and API key.

To avoid per-request AI charges, use local Ollama instead:

```bash
yt-animator generate --input output/selected.json --provider ollama
```

Set `OLLAMA_MODEL` to another locally installed model if needed. Ollama must
run on this computer; the program rejects non-local model endpoints. Speech
synthesis is offline through espeak-ng/espeak; use `--voice` to select an
installed espeak voice. No paid TTS API is used.

## Run

Find videos from the last year on the supplied channel whose views are at least
3x their channel's median views across recent uploads:

```bash
yt-animator discover --channel @ChuChuTVStorytime --days 365 --min-ratio 3
```

Or search across YouTube by topic with `--topic "space science"`. Inspect
`output/outliers.json`, choose an entry, and save that entry alone as
`output/selected.json` (or use the `outlier` object shape below). Generate an
original script draft for the target age band:

```bash
yt-animator generate --input output/selected.json --age-band 4-6 --provider anthropic
```

Review and fact-check `output/draft.json`. Once you've approved the draft, render it:

```bash
yt-animator render --input output/draft.json
```

The render command creates `output/video.mp4`. To choose a voice explicitly,
append `--voice en-us`. Supported age bands are `0-2`, `2-4`, `4-6`,
`6-8`, and `8-12`. For ages 0-2, the output is explicitly caregiver-led
co-viewing, not infant-directed instruction.

The input can be one item from `outliers.json`, for example:

```json
{
  "video_id": "example",
  "title": "A topic signal",
  "channel": "Example Channel",
  "outlier_ratio": 4.2,
  "url": "https://www.youtube.com/watch?v=example"
}
```

## Natural voice

Narration uses the Kokoro voice `af_heart` when it is installed, and falls back
to espeak otherwise. Kokoro is free, runs offline, and its model and voices are
Apache 2.0 licensed. To install it:

1. `python -m pip install -e ".[natural-voice]"`
2. Download `kokoro-v1.0.onnx` (326 MB) and `voices-v1.0.bin` (28 MB) from the
   [kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1)
   into `models/kokoro/`. Git ignores this folder.

Run commands from the project folder so the voice files are found. Choose
another voice with `--voice bf_emma`, or use `--voice en-us` for espeak. See the
[voice list](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md).
Japanese and Mandarin voices are not supported.

## Illustrated scenes

Drafts made by `generate` have no `art` blocks, so they render as text cards.
Add one to a scene to illustrate it. See `examples/taking-turns.json`:

```json
"art": {
  "background": "garden",
  "items": [
    {"type": "squirrel", "x": 590, "y": 835, "scale": 1.3, "pose": "wave"},
    {"type": "turtle", "x": 1330, "y": 835, "scale": 1.3, "facing": "left",
     "pose": "pour", "holding": "watering_can"}
  ]
}
```

- **Types:** `squirrel`, `turtle`, `watering_can`, `soil` (optional `"seed": true`),
  `sprout`, `heart`, `numbers`
- **Poses:** `rest`, `reach`, `hold`, `pour`, `count`, `wave`, `cheer`
- `x` and `y` place an item's feet or base on a 1920x1080 frame. Items are drawn in order.

The narrator reads each scene's "TRY IT" activity aloud, then the scene pauses
for 3 seconds so children can do it. Change it with
`--pause 5`, or use `--pause 0` for none.

## Notes

- An outlier ratio is `candidate views / channel median views`. The baseline
  uses up to 15 recent uploads and excludes the candidate being scored.
- YouTube API quotas apply; keep discovery limits sensible.
- Local Ollama inference has no per-request API charge, but needs storage,
  memory, and compute on your computer. Model licenses vary; check the selected
  model's terms for your intended use.
- FFmpeg, espeak-ng, and the Python libraries are free to install. Claude API
  use is optional and billable; no paid voice service is used.
- Drafting uses learning-designer, scriptwriter, and child-safety-reviewer model
  calls. Claude API calls may incur charges; choose `--provider ollama` to run
  those roles locally instead. The safety review is a guardrail, not a
  substitute for caregiver, educator, and factual review.
- Review every script for accuracy, licensing, and platform policy before use.
- YouTube API and synthetic voice availability depend on their providers' terms
  and service availability.

## Tests

```bash
python -m unittest discover -s tests
```
