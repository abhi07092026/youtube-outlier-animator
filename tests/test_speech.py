import unittest
from pathlib import Path
from unittest.mock import patch

from yt_animator import speech


class SpeechTests(unittest.TestCase):
    def test_auto_prefers_kokoro_and_falls_back_to_espeak(self):
        for ready, expected in ((True, "af_heart"), (False, "en-us")):
            with self.subTest(ready=ready), patch.object(speech, "kokoro_ready", return_value=ready):
                self.assertEqual(speech.resolve_voice("auto"), expected)

    def test_missing_kokoro_gives_a_helpful_error(self):
        with patch.object(speech, "kokoro_ready", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "README"):
                speech.resolve_voice("af_heart")

    def test_unsupported_language_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "language"):
            speech.resolve_voice("jf_alpha")

    def test_espeak_voices_use_espeak(self):
        with patch.object(speech.shutil, "which", return_value="espeak-ng"), patch.object(
            speech.subprocess, "run"
        ) as run:
            speech.synthesize("Hello", speech.resolve_voice("en-us"), Path("a.wav"))
        self.assertEqual(run.call_args.args[0], ["espeak-ng", "-v", "en-us", "-w", "a.wav", "Hello"])


if __name__ == "__main__":
    unittest.main()
