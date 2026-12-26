import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops

from yt_animator.art import _ITEMS, POSES, draw_frames
from yt_animator.pipeline import _validate_draft, render_video

EXAMPLE = Path(__file__).parents[1] / "examples" / "taking-turns.json"


def load_example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


class ArtTests(unittest.TestCase):
    def test_illustrated_example_is_valid(self):
        _validate_draft(load_example())

    def test_bad_art_is_rejected_with_scene_number(self):
        bad_blocks = (
            {},
            {"background": "moon", "items": []},
            {"items": [{"type": "dragon"}]},
            {"items": [{"type": "turtle", "pose": "fly"}]},
            {"items": [{"type": "turtle", "x": "left"}]},
            {"items": [{"type": "turtle", "scale": 0}]},
            {"items": [{"type": "turtle", "holding": "sword"}]},
        )
        for art in bad_blocks:
            with self.subTest(art=art):
                draft = load_example()
                draft["scenes"][1]["art"] = art
                with self.assertRaisesRegex(ValueError, "Scene 2 art"):
                    _validate_draft(draft)

    def test_every_item_and_pose_draws_and_moves(self):
        items = [{"type": kind, "x": 200 + 220 * i} for i, kind in enumerate(_ITEMS)]
        items += [{"type": "turtle", "x": 200 + 220 * i, "pose": pose} for i, pose in enumerate(POSES)]
        scene = {**load_example()["scenes"][0], "art": {"items": items}}
        with tempfile.TemporaryDirectory() as folder:
            draw_frames(scene, Path(folder), frames=3)
            paths = sorted(Path(folder).glob("frame-*.png"))
            self.assertEqual(len(paths), 3)
            with Image.open(paths[0]) as first, Image.open(paths[1]) as second:
                self.assertEqual(first.size, (1920, 1080))
                self.assertIsNotNone(ImageChops.difference(first, second).getbbox())

    def test_render_speaks_activity_then_pauses(self):
        draft = load_example()
        draft["scenes"] = draft["scenes"][:1]
        module = "yt_animator.pipeline."
        with (
            tempfile.TemporaryDirectory() as folder,
            patch(module + "_require_executable", side_effect=lambda name: name),
            patch(module + "draw_frames"),
            patch(module + "_synthesize") as speak,
            patch(module + "_audio_duration", side_effect=[4.0, 2.0]),
            patch(module + "subprocess.run") as run,
        ):
            render_video(draft=draft, output_path=Path(folder) / "v.mp4", voice="en-us", pause=3)
        scene = draft["scenes"][0]
        self.assertEqual(
            [call.args[0] for call in speak.call_args_list],
            [scene["narration"], f"Try it! {scene['interaction']}"],
        )
        command = run.call_args_list[0].args[0]
        self.assertEqual(command[command.index("-t") + 1], "9.600")

    def test_render_rejects_negative_pause(self):
        with self.assertRaisesRegex(ValueError, "Pause"):
            render_video(draft=load_example(), output_path=Path("unused.mp4"), voice="en-us", pause=-1)


if __name__ == "__main__":
    unittest.main()
