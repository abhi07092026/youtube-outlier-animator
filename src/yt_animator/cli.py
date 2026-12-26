from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from yt_animator.pipeline import (
    discover_outliers,
    generate_draft,
    render_video,
    write_json,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yt-animator",
        description="Find high-performing YouTube topics and make original animated explainers.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    discover = commands.add_parser("discover", help="Find channel-relative view outliers.")
    discover.add_argument("--topic", default="", help="Search topic or niche.")
    discover.add_argument(
        "--channel",
        default=None,
        help="Limit search to a channel handle, such as @ChuChuTVStorytime.",
    )
    discover.add_argument("--days", type=int, default=30, help="Search lookback period.")
    discover.add_argument("--limit", type=int, default=25, help="Maximum candidate videos.")
    discover.add_argument(
        "--min-ratio",
        type=float,
        default=3.0,
        help="Minimum views / channel median views to qualify.",
    )
    discover.add_argument("--output", type=Path, default=Path("output/outliers.json"))

    generate = commands.add_parser("generate", help="Create a script draft from an outlier.")
    generate.add_argument("--input", type=Path, required=True, help="Outlier JSON file.")
    generate.add_argument("--output", type=Path, default=Path("output/draft.json"))
    generate.add_argument(
        "--age-band",
        choices=("0-2", "2-4", "4-6", "6-8", "8-12"),
        default="4-6",
        help="Target age band; ages 0-2 are caregiver-led co-viewing.",
    )
    generate.add_argument(
        "--provider",
        choices=("anthropic", "ollama"),
        default=os.getenv("AI_PROVIDER", "anthropic"),
        help="Claude API (billed) or local Ollama (no per-request AI charge).",
    )

    render = commands.add_parser("render", help="Render a reviewed script draft to MP4.")
    render.add_argument("--input", type=Path, default=Path("output/draft.json"))
    render.add_argument("--output", type=Path, default=Path("output/video.mp4"))
    render.add_argument("--voice", default=None, help="Kokoro (af_heart) or espeak (en-us) voice; auto picks the best installed.")
    render.add_argument(
        "--pause",
        type=float,
        default=3.0,
        help="Quiet seconds after each scene so children can try the activity.",
    )
    return parser


def main() -> None:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "discover":
            api_key = os.getenv("YOUTUBE_API_KEY")
            if not api_key:
                parser.error("Set YOUTUBE_API_KEY in your environment or .env file.")
            outliers = discover_outliers(
                api_key=api_key,
                topic=args.topic,
                days=args.days,
                limit=args.limit,
                min_ratio=args.min_ratio,
                channel=args.channel,
            )
            write_json(
                args.output,
                {"topic": args.topic, "channel": args.channel, "outliers": outliers},
            )
            print(f"Saved {len(outliers)} outliers to {args.output}")
        elif args.command == "generate":
            source_data = json.loads(args.input.read_text(encoding="utf-8"))
            outlier = source_data.get("outlier", source_data)
            provider = args.provider
            if provider == "anthropic":
                api_key = os.getenv("ANTHROPIC_API_KEY")
                if not api_key:
                    parser.error(
                        "Set ANTHROPIC_API_KEY for Claude, or run with --provider ollama."
                    )
                model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
            else:
                api_key = None
                model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
            draft = generate_draft(
                outlier=outlier,
                model=model,
                age_band=args.age_band,
                provider=provider,
                api_key=api_key,
                ollama_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            )
            draft["inspiration"] = {
                "video_title": outlier["title"],
                "video_url": outlier["url"],
                "outlier_ratio": outlier.get("outlier_ratio"),
                "note": "Topic signal only; do not reuse the source video's script or footage.",
            }
            draft["needs_fact_check"] = True
            write_json(args.output, draft)
            print(f"Saved original script draft to {args.output}; fact-check before publishing.")
        elif args.command == "render":
            draft = json.loads(args.input.read_text(encoding="utf-8"))
            voice = args.voice or os.getenv("TTS_VOICE", "auto")
            render_video(draft=draft, output_path=args.output, voice=voice, pause=args.pause)
            print(f"Rendered video to {args.output}")
    except (KeyError, ValueError, RuntimeError, OSError, json.JSONDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
