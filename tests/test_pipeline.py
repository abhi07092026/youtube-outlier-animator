import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from yt_animator.pipeline import (
    AGE_GUIDANCE,
    _channel_id_for_handle,
    _chunks,
    _validate_draft,
    generate_draft,
)


class PipelineTests(unittest.TestCase):
    def test_chunks_preserves_order_and_handles_empty_input(self):
        self.assertEqual(_chunks(["a", "b", "c"], size=2), [["a", "b"], ["c"]])
        self.assertEqual(_chunks([]), [])

    def test_validate_draft_rejects_missing_scene_fields(self):
        with self.assertRaisesRegex(ValueError, "Scene 1"):
            _validate_draft(
                {
                    "title": "Original title",
                    "scenes": [{"narration": "Hello", "on_screen": "Hi"}],
                }
            )

    def test_validate_draft_accepts_complete_draft(self):
        draft = {
            "title": "Original title",
            "scenes": [
                {
                    "narration": "A concise narration.",
                    "on_screen": "A clear title",
                    "visual": "A simple animated card",
                    "interaction": "Point to the clean hands.",
                }
            ],
            "learning_goal": "Practice washing hands.",
            "caregiver_note": "Practice together at the sink.",
        }
        self.assertIs(_validate_draft(draft), draft)

    def test_age_guidance_includes_caregiver_led_infant_content(self):
        self.assertIn("caregiver-led co-viewing", AGE_GUIDANCE["0-2"])

    def test_channel_url_resolves_handle_for_youtube_api(self):
        youtube = Mock()
        youtube.channels.return_value.list.return_value.execute.return_value = {
            "items": [{"id": "channel-id"}]
        }

        channel_id = _channel_id_for_handle(
            youtube,
            "https://www.youtube.com/@ChuChuTVStorytime",
        )

        self.assertEqual(channel_id, "channel-id")
        youtube.channels.return_value.list.assert_called_once_with(
            part="id",
            forHandle="@ChuChuTVStorytime",
        )

    def test_example_lesson_matches_render_schema(self):
        project_root = Path(__file__).resolve().parents[1]
        draft = json.loads(
            (project_root / "examples" / "ask-before-borrowing.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertIs(_validate_draft(draft), draft)

    def test_generation_uses_local_ollama_for_each_agent(self):
        lesson_brief = {
            "learning_goal": "Practice taking turns.",
            "key_ideas": ["Ask", "Listen"],
            "caregiver_note": "Practice with an adult.",
        }
        script = {
            "title": "Taking Turns",
            "description": "A gentle lesson.",
            "learning_goal": "Practice taking turns.",
            "caregiver_note": "Practice with an adult.",
            "scenes": [
                {
                    "narration": "Let's take turns.",
                    "on_screen": "Take turns",
                    "visual": "Two characters share blocks",
                    "interaction": "Whose turn is next?",
                }
            ],
        }
        outputs = (lesson_brief, script, {"approved": True, "issues": [], "draft": script})
        responses = []
        for output in outputs:
            response = MagicMock()
            response.__enter__.return_value.read.return_value = json.dumps(
                {"message": {"content": json.dumps(output)}}
            ).encode()
            responses.append(response)

        with patch("urllib.request.urlopen", side_effect=responses) as urlopen:
            result = generate_draft(
                outlier={"title": "Topic signal", "url": "https://example.test/video"},
                model="qwen2.5:3b",
                provider="ollama",
            )

        self.assertEqual(result["title"], "Taking Turns")
        self.assertEqual(urlopen.call_count, 3)
        self.assertTrue(
            all(call.args[0].full_url.startswith("http://127.0.0.1:11434/") for call in urlopen.call_args_list)
        )

    def test_generation_refuses_remote_model_endpoints(self):
        with self.assertRaisesRegex(ValueError, "local HTTP Ollama address"):
            generate_draft(
                outlier={"title": "Topic signal", "url": "https://example.test/video"},
                model="qwen2.5:3b",
                provider="ollama",
                ollama_url="https://api.example.test",
            )

    def test_generation_uses_claude_api_for_each_agent(self):
        lesson_brief = {
            "learning_goal": "Practice taking turns.",
            "key_ideas": ["Ask", "Listen"],
            "caregiver_note": "Practice with an adult.",
        }
        script = {
            "title": "Taking Turns",
            "description": "A gentle lesson.",
            "learning_goal": "Practice taking turns.",
            "caregiver_note": "Practice with an adult.",
            "scenes": [
                {
                    "narration": "Let's take turns.",
                    "on_screen": "Take turns",
                    "visual": "Two characters share blocks",
                    "interaction": "Whose turn is next?",
                }
            ],
        }
        outputs = (lesson_brief, script, {"approved": True, "issues": [], "draft": script})
        responses = []
        for output in outputs:
            response = MagicMock()
            response.__enter__.return_value.read.return_value = json.dumps(
                {"content": [{"type": "text", "text": json.dumps(output)}]}
            ).encode()
            responses.append(response)

        with patch("urllib.request.urlopen", side_effect=responses) as urlopen:
            result = generate_draft(
                outlier={"title": "Topic signal", "url": "https://example.test/video"},
                model="claude-test-model",
                provider="anthropic",
                api_key="test-key",
            )

        self.assertEqual(result["title"], "Taking Turns")
        self.assertEqual(urlopen.call_count, 3)
        for call in urlopen.call_args_list:
            request = call.args[0]
            self.assertEqual(request.full_url, "https://api.anthropic.com/v1/messages")
            self.assertEqual(request.get_header("X-api-key"), "test-key")

    def test_claude_provider_requires_api_key(self):
        with self.assertRaisesRegex(ValueError, "ANTHROPIC_API_KEY"):
            generate_draft(
                outlier={"title": "Topic signal", "url": "https://example.test/video"},
                model="claude-test-model",
            )


if __name__ == "__main__":
    unittest.main()
