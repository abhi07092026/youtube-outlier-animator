from __future__ import annotations

import json
import shutil
import statistics
import subprocess
import tempfile
import ipaddress
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from yt_animator.art import FPS, draw_frames, validate_art


def _youtube_client(api_key: str) -> Any:
    try:
        from googleapiclient.discovery import build
    except ImportError as error:
        raise RuntimeError("Install requirements.txt to use YouTube discovery.") from error
    return build("youtube", "v3", developerKey=api_key, cache_discovery=False)


def _chunks(items: list[str], size: int = 50) -> list[list[str]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def _parse_count(value: str | None) -> int:
    return int(value or 0)


def _channel_id_for_handle(youtube: Any, handle: str) -> str:
    normalized_handle = handle.strip()
    if normalized_handle.startswith("https://www.youtube.com/"):
        normalized_handle = normalized_handle.removeprefix("https://www.youtube.com/")
    normalized_handle = normalized_handle.rstrip("/")
    response = youtube.channels().list(part="id", forHandle=normalized_handle).execute()
    channels = response.get("items", [])
    if not channels:
        raise ValueError(f"No YouTube channel found for handle {handle!r}.")
    return channels[0]["id"]


def _recent_channel_views(youtube: Any, channel_id: str) -> dict[str, int]:
    channel_response = (
        youtube.channels()
        .list(part="contentDetails", id=channel_id)
        .execute()
    )
    channels = channel_response.get("items", [])
    if not channels:
        return {}

    uploads_id = channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    playlist_response = (
        youtube.playlistItems()
        .list(part="contentDetails", playlistId=uploads_id, maxResults=15)
        .execute()
    )
    video_ids = [
        item["contentDetails"]["videoId"]
        for item in playlist_response.get("items", [])
    ]
    counts: dict[str, int] = {}
    for batch in _chunks(video_ids):
        response = youtube.videos().list(part="statistics", id=",".join(batch)).execute()
        counts.update(
            {
                item["id"]: _parse_count(item.get("statistics", {}).get("viewCount"))
                for item in response.get("items", [])
            }
        )
    return counts


def discover_outliers(
    *,
    api_key: str,
    topic: str,
    days: int = 30,
    limit: int = 25,
    min_ratio: float = 3.0,
    channel: str | None = None,
) -> list[dict[str, Any]]:
    if not topic.strip() and not channel:
        raise ValueError("Provide a search topic, a YouTube channel, or both.")
    if days < 1 or limit < 1 or min_ratio <= 0:
        raise ValueError("days and limit must be positive; min_ratio must be greater than zero.")

    youtube = _youtube_client(api_key)
    published_after = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    channel_id = _channel_id_for_handle(youtube, channel) if channel else None
    search_args: dict[str, Any] = {
        "part": "id",
        "type": "video",
        "order": "viewCount",
        "publishedAfter": published_after,
        "maxResults": min(limit, 50),
    }
    if topic.strip():
        search_args["q"] = topic
    if channel_id:
        search_args["channelId"] = channel_id
    search_response = youtube.search().list(**search_args).execute()
    video_ids = [
        item["id"]["videoId"]
        for item in search_response.get("items", [])
        if item.get("id", {}).get("videoId")
    ]
    videos: list[dict[str, Any]] = []
    for batch in _chunks(video_ids):
        response = youtube.videos().list(part="snippet,statistics", id=",".join(batch)).execute()
        videos.extend(response.get("items", []))

    recent_views: dict[str, dict[str, int]] = {}
    outliers: list[dict[str, Any]] = []
    for video in videos:
        snippet = video.get("snippet", {})
        stats = video.get("statistics", {})
        channel_id = snippet.get("channelId")
        if not channel_id:
            continue
        video_id = video["id"]
        if channel_id not in recent_views:
            recent_views[channel_id] = _recent_channel_views(youtube, channel_id)
        comparison_views = [
            count
            for recent_id, count in recent_views[channel_id].items()
            if recent_id != video_id
        ]
        baseline = int(statistics.median(comparison_views)) if comparison_views else 0
        views = _parse_count(stats.get("viewCount"))
        ratio = views / baseline if baseline else 0.0
        if ratio < min_ratio:
            continue

        published = datetime.fromisoformat(
            snippet["publishedAt"].replace("Z", "+00:00")
        )
        age_days = max((datetime.now(timezone.utc) - published).total_seconds() / 86400, 1)
        outliers.append(
            {
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "channel": snippet.get("channelTitle", ""),
                "channel_id": channel_id,
                "published_at": snippet["publishedAt"],
                "views": views,
                "channel_median_views": baseline,
                "outlier_ratio": round(ratio, 2),
                "views_per_day": round(views / age_days),
                "url": f"https://www.youtube.com/watch?v={video_id}",
            }
        )

    return sorted(
        outliers,
        key=lambda item: (item["outlier_ratio"], item["views_per_day"]),
        reverse=True,
    )


def _validate_draft(draft: Any) -> dict[str, Any]:
    if not isinstance(draft, dict) or not isinstance(draft.get("scenes"), list):
        raise ValueError("The generated response must be an object with a scenes array.")
    if not draft["scenes"]:
        raise ValueError("The generated script has no scenes.")
    for index, scene in enumerate(draft["scenes"], start=1):
        if not isinstance(scene, dict) or not all(
            isinstance(scene.get(key), str) and scene[key].strip()
            for key in ("narration", "on_screen", "visual", "interaction")
        ):
            raise ValueError(
                f"Scene {index} must include narration, on_screen, visual, and interaction text."
            )
        if "art" in scene:
            validate_art(scene["art"], index)
    if not isinstance(draft.get("title"), str) or not draft["title"].strip():
        raise ValueError("The generated script must include a title.")
    if not isinstance(draft.get("learning_goal"), str) or not draft["learning_goal"].strip():
        raise ValueError("The generated script must include a learning_goal.")
    if not isinstance(draft.get("caregiver_note"), str) or not draft["caregiver_note"].strip():
        raise ValueError("The generated script must include a caregiver_note.")
    return draft


AGE_GUIDANCE = {
    "0-2": (
        "This is caregiver-led co-viewing, not a lesson for an infant to watch alone. "
        "Use very short, calm narration, familiar objects, and a caregiver prompt to do "
        "the activity together off-screen. Avoid overstimulation, demands, and claims that "
        "screen time teaches developmental milestones."
    ),
    "2-4": (
        "Use concrete everyday examples, one simple skill, short sentences, warm repetition, "
        "gentle call-and-response, and an easy caregiver-supported practice activity."
    ),
    "4-6": (
        "Use a simple story, one clear goal, brief repetition, a friendly choice or question, "
        "and a practical activity children can practice with a trusted adult."
    ),
    "6-8": (
        "Use a relatable problem, step-by-step reasoning, respectful humor, a quick recall "
        "question, and a real-world practice challenge."
    ),
    "8-12": (
        "Use an age-respectful hook, evidence-aware explanation, a short interactive puzzle, "
        "and a practical reflection prompt. Avoid babyish language."
    ),
}


def generate_draft(
    *,
    outlier: dict[str, Any],
    model: str,
    age_band: str = "4-6",
    provider: str = "anthropic",
    api_key: str | None = None,
    ollama_url: str = "http://127.0.0.1:11434",
) -> dict[str, Any]:
    if age_band not in AGE_GUIDANCE:
        raise ValueError(f"Unsupported age band {age_band!r}; choose from {', '.join(AGE_GUIDANCE)}.")
    if provider not in ("anthropic", "ollama"):
        raise ValueError("AI provider must be 'anthropic' or 'ollama'.")
    if provider == "anthropic" and not api_key:
        raise ValueError("Set ANTHROPIC_API_KEY to use Claude through the Anthropic API.")
    if provider == "ollama":
        parsed_ollama_url = urllib.parse.urlsplit(ollama_url)
        if (
            parsed_ollama_url.scheme != "http"
            or not parsed_ollama_url.hostname
            or parsed_ollama_url.username
            or parsed_ollama_url.password
        ):
            raise ValueError("OLLAMA_BASE_URL must be a local HTTP Ollama address.")
        try:
            is_loopback = parsed_ollama_url.hostname == "localhost" or ipaddress.ip_address(
                parsed_ollama_url.hostname
            ).is_loopback
        except ValueError:
            is_loopback = False
        if not is_loopback:
            raise ValueError("Ollama must run on this computer; remote AI endpoints are not supported.")

    required = ("title", "url")
    if any(not isinstance(outlier.get(key), str) or not outlier[key] for key in required):
        raise ValueError("Input must include the outlier's title and URL.")
    topic_signal = {
        "source_title": outlier["title"],
        "source_channel": outlier.get("channel", ""),
        "source_url": outlier["url"],
        "instruction": "Use this only to infer a broad topic, not as a factual source or template.",
    }

    def run_agent(role: str, instructions: str, payload: dict[str, Any]) -> dict[str, Any]:
        if provider == "anthropic":
            request_body = json.dumps(
                {
                    "model": model,
                    "max_tokens": 4096,
                    "system": instructions,
                    "messages": [{"role": "user", "content": json.dumps(payload)}],
                }
            ).encode("utf-8")
            request = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=request_body,
                headers={
                    "Content-Type": "application/json",
                    "anthropic-version": "2023-06-01",
                    "x-api-key": api_key or "",
                },
                method="POST",
            )
        else:
            request_body = json.dumps(
                {
                    "model": model,
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": json.dumps(payload)},
                    ],
                }
            ).encode("utf-8")
            request = urllib.request.Request(
                f"{ollama_url.rstrip('/')}/api/chat",
                data=request_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as error:
            if provider == "anthropic":
                raise RuntimeError(
                    "Could not reach the Anthropic API. Check network access, API key, "
                    "account billing, and model availability."
                ) from error
            raise RuntimeError(
                f"Could not reach local Ollama at {ollama_url}. Start Ollama and pull "
                f"{model!r} before generating."
            ) from error
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            service = "Anthropic API" if provider == "anthropic" else "Local Ollama"
            raise RuntimeError(f"{service} returned an invalid response for the {role} agent.") from error
        if not isinstance(body, dict):
            raise RuntimeError(f"The {provider} service returned an invalid response for the {role} agent.")
        if provider == "anthropic":
            content_blocks = body.get("content", [])
            content = next(
                (
                    block.get("text")
                    for block in content_blocks
                    if isinstance(block, dict) and block.get("type") == "text"
                ),
                "",
            )
        else:
            message = body.get("message")
            if not isinstance(message, dict):
                raise RuntimeError(f"Local Ollama returned an invalid response for the {role} agent.")
            content = message.get("content")
        if not isinstance(content, str):
            content = ""
        if not content:
            raise RuntimeError(f"The {role} agent returned an empty response.")
        try:
            result = json.loads(content)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"The {role} agent returned invalid JSON.") from error
        if not isinstance(result, dict):
            raise RuntimeError(f"The {role} agent response must be a JSON object.")
        return result

    brief = run_agent(
        "learning designer",
        (
            "You are a child-development-aware learning designer. Create a safe, age-appropriate "
            "micro-lesson brief as JSON with learning_goal, key_ideas (array), and caregiver_note. "
            "Use the supplied broad topic only. Do not invent medical, safety, or factual claims; "
            "prefer ordinary, universally safe daily-life skills. Never shame or frighten children. "
            f"Target age {age_band}: {AGE_GUIDANCE[age_band]}"
        ),
        {"topic_signal": topic_signal, "age_band": age_band},
    )
    script = run_agent(
        "scriptwriter",
        (
            "Write an original children's animated explainer from the lesson brief. Never copy "
            "source video titles, scripts, characters, signature catchphrases, plots, or footage. "
            "Use JSON keys title, description, learning_goal, caregiver_note, scenes. Create 5-8 "
            "scenes, each with short narration, concise on_screen text, simple visual direction, "
            "and an interactive question or action. Do not tell children to disclose personal "
            "information, keep secrets, or do anything unsafe. Be inclusive and non-shaming. "
            f"Target age {age_band}: {AGE_GUIDANCE[age_band]}"
        ),
        {"lesson_brief": brief, "age_band": age_band},
    )
    try:
        _validate_draft(script)
    except ValueError as error:
        raise RuntimeError(f"The scriptwriter agent produced an incomplete draft: {error}") from error

    review = run_agent(
        "child-safety reviewer",
        (
            "Review the proposed children's lesson for age appropriateness, unsafe instructions, "
            "privacy risks, frightening/shaming language, unsupported factual claims, and copying "
            "of the supplied source title. The source's script and footage are unavailable, so do "
            "not claim to have checked them. Return JSON with boolean approved, issues (array "
            "of strings), and draft (the corrected complete script with title, description, "
            "learning_goal, caregiver_note, and scenes containing narration, on_screen, visual, "
            "interaction). Do not approve unresolved safety issues. For ages 0-2 explicitly ensure "
            "caregiver-led co-viewing and an off-screen activity; never frame video as developmental "
            "treatment or a substitute for caregiver interaction."
        ),
        {"draft": script, "age_band": age_band, "source_title": outlier["title"]},
    )
    if review.get("approved") is not True:
        issues = review.get("issues", [])
        raise RuntimeError(f"Child-safety review did not approve the draft: {issues}")
    final_draft = review.get("draft")
    try:
        _validate_draft(final_draft)
    except ValueError as error:
        raise RuntimeError(f"The safety-review agent returned an incomplete draft: {error}") from error
    final_draft["age_band"] = age_band
    final_draft["safety_review"] = {"approved": True, "issues": review.get("issues", [])}
    return final_draft


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _require_executable(name: str) -> str:
    path = shutil.which(name)
    if not path:
        if name in ("espeak-ng", "espeak"):
            raise RuntimeError(
                "Offline narration requires espeak-ng (recommended) or espeak on PATH."
            )
        raise RuntimeError(f"{name} is required; install it and ensure it is on PATH.")
    return path


def _font(size: int) -> Any:
    from PIL import ImageFont

    font_candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    )
    for candidate in font_candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _draw_scene(scene: dict[str, str], index: int, total: int, image_path: Path) -> None:
    from PIL import Image, ImageDraw

    width, height = 1920, 1080
    image = Image.new("RGB", (width, height), "#10172a")
    draw = ImageDraw.Draw(image)
    for y in range(height):
        blend = y / height
        color = (
            int(12 + 15 * blend),
            int(20 + 20 * blend),
            int(42 + 35 * blend),
        )
        draw.line((0, y, width, y), fill=color)

    draw.ellipse((1400, -180, 2140, 560), fill="#263e6b")
    draw.ellipse((-260, 690, 480, 1430), fill="#1c5269")
    badge_text = f"ANIMATED EXPLAINER  |  {index:02}/{total:02}"
    badge_font = _font(28)
    badge_right = draw.textbbox((145, 106), badge_text, font=badge_font)[2] + 29
    draw.rounded_rectangle((116, 94, badge_right, 158), radius=28, fill="#38bdf8")
    draw.text((145, 106), badge_text, font=badge_font, fill="#071521")

    title = scene["on_screen"].strip()
    title_font = _font(88)
    lines: list[str] = []
    current = ""
    for word in title.split():
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=title_font)[2] > 1530 and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    y = 320
    for line in lines[:3]:
        draw.text((132, y), line, font=title_font, fill="#f7fafc", stroke_width=2, stroke_fill="#0b1220")
        y += 118

    subtitle = scene["narration"].strip()
    subtitle_font = _font(34)
    words = subtitle.split()
    subtitle_lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=subtitle_font)[2] > 1580 and current:
            subtitle_lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        subtitle_lines.append(current)
    for line_number, line in enumerate(subtitle_lines[:3]):
        draw.text((138, 820 + line_number * 48), line, font=subtitle_font, fill="#cbd5e1")
    draw.text(
        (138, 965),
        f"TRY IT: {scene['interaction'].strip()[:100]}",
        font=_font(23),
        fill="#fbbf24",
    )

    image.save(image_path, format="PNG")


def _synthesize(text: str, voice: str, path: Path) -> None:
    synthesizer = shutil.which("espeak-ng") or shutil.which("espeak")
    if not synthesizer:
        _require_executable("espeak-ng")
    subprocess.run(
        [synthesizer, "-v", voice, "-w", str(path), text],
        check=True,
        capture_output=True,
        text=True,
    )


def _audio_duration(ffprobe: str, path: Path) -> float:
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        return float(result.stdout.strip())
    except ValueError as error:
        raise RuntimeError(f"Could not determine audio duration for {path}.") from error


def _concat_escape(path: Path) -> str:
    return str(path.resolve()).replace("'", "'\\''")


PROMPT_GAP = 0.6  # Seconds between the narration and the spoken activity.


def render_video(
    *, draft: dict[str, Any], output_path: Path, voice: str, pause: float = 3.0
) -> None:
    """Render a draft; ``pause`` is the quiet time in seconds after each spoken activity."""
    _validate_draft(draft)
    if not 0 <= pause <= 30:
        raise ValueError("Pause must be between 0 and 30 seconds.")
    ffmpeg = _require_executable("ffmpeg")
    ffprobe = _require_executable("ffprobe")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="yt-animator-") as temp_name:
        workdir = Path(temp_name)
        scene_clips: list[Path] = []
        total = len(draft["scenes"])
        for index, scene in enumerate(draft["scenes"], start=1):
            audio_path = workdir / f"scene-{index:03}.wav"
            prompt_path = workdir / f"scene-{index:03}-prompt.wav"
            clip_path = workdir / f"scene-{index:03}.mp4"
            if "art" in scene:
                frames_dir = workdir / f"scene-{index:03}"
                draw_frames(scene, frames_dir)
                video_input = [
                    "-stream_loop", "-1", "-framerate", str(FPS),
                    "-i", str(frames_dir / "frame-%03d.png"),
                ]
                video_filter = "fps=30,setsar=1,format=yuv420p"
            else:
                image_path = workdir / f"scene-{index:03}.png"
                _draw_scene(scene, index, total, image_path)
                video_input = ["-loop", "1", "-framerate", "30", "-i", str(image_path)]
                video_filter = (
                    "zoompan=z='min(zoom+0.0007,1.08)':d=1:s=1920x1080:fps=30,"
                    "setsar=1,format=yuv420p"
                )
            _synthesize(scene["narration"], voice, audio_path)
            _synthesize(f"Try it! {scene['interaction'].strip()}", voice, prompt_path)
            duration = (
                _audio_duration(ffprobe, audio_path)
                + PROMPT_GAP
                + _audio_duration(ffprobe, prompt_path)
                + pause
            )
            command = [
                ffmpeg,
                "-y",
                *video_input,
                "-i",
                str(audio_path),
                "-i",
                str(prompt_path),
                "-filter_complex",
                (
                    f"[0:v]{video_filter}[v];[1:a]apad=pad_dur={PROMPT_GAP}[story];"
                    f"[story][2:a]concat=n=2:v=0:a=1,apad=pad_dur={pause}[a]"
                ),
                "-map",
                "[v]",
                "-map",
                "[a]",
                "-t",
                f"{duration:.3f}",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "22",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(clip_path),
            ]
            subprocess.run(command, check=True, capture_output=True, text=True)
            scene_clips.append(clip_path)

        concat_file = workdir / "concat.txt"
        concat_file.write_text(
            "".join(f"file '{_concat_escape(clip)}'\n" for clip in scene_clips),
            encoding="utf-8",
        )
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(output_path.resolve()),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
