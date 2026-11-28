import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.audio import speech


class TestSpeech(unittest.TestCase):
    def test_transcription_loads_model_lazily_and_reuses_it(self):
        with (
            patch.object(speech, "model", None),
            patch.object(speech, "WhisperModel") as whisper_model,
        ):
            model = whisper_model.return_value
            model.transcribe.return_value = (
                [SimpleNamespace(text=" Hello! ")],
                None,
            )

            self.assertEqual(speech.transcribe_audio([0.0]), "hello")
            self.assertEqual(speech.transcribe_audio([0.0]), "hello")

            whisper_model.assert_called_once_with(
                "base.en",
                device="cpu",
                compute_type="int8",
            )
            self.assertEqual(model.transcribe.call_count, 2)


if __name__ == "__main__":
    unittest.main()
