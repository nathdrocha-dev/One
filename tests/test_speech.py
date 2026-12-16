import os
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.audio import speech


class TestSpeech(unittest.TestCase):
    def tearDown(self):
        speech.state.clear_error()
        speech.state.set_speaking(False)

    def test_transcription_loads_model_lazily_and_reuses_it(self):
        with (
            patch.object(speech, "model", None),
            patch.object(speech, "_model_loaded", threading.Event()),
            patch.object(speech, "_model_loading", False),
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

    def test_speech_piper_uses_mocked_processes(self):
        run_result = SimpleNamespace(returncode=0, stderr="")
        original_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as working_directory:
            try:
                os.chdir(working_directory)
                with patch.object(speech.subprocess, "run", return_value=run_result) as run:
                    result = speech.speech("Hello, good morning")
            finally:
                os.chdir(original_directory)

        self.assertTrue(result)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[0].args[0][1:3], ["-m", "piper"])
        self.assertEqual(run.call_args_list[1].args[0][0], "ffplay")
        self.assertFalse(speech.state.is_speaking)

    def test_speech_synthesis_failure_returns_false(self):
        run_result = SimpleNamespace(returncode=1, stderr="synthesis failed")
        original_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as working_directory:
            try:
                os.chdir(working_directory)
                with (
                    patch.object(speech.subprocess, "run", return_value=run_result),
                    patch.object(speech.state, "set_error") as set_error,
                ):
                    result = speech.speech("Hello")
            finally:
                os.chdir(original_directory)

        self.assertFalse(result)
        set_error.assert_called_once_with("Falha ao sintetizar a resposta por voz.")
        self.assertFalse(speech.state.is_speaking)

    def test_speech_playback_failure_returns_false(self):
        synthesis_result = SimpleNamespace(returncode=0, stderr="")
        playback_result = SimpleNamespace(returncode=1, stderr="playback failed")
        original_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as working_directory:
            try:
                os.chdir(working_directory)
                with (
                    patch.object(
                        speech.subprocess,
                        "run",
                        side_effect=[synthesis_result, playback_result],
                    ),
                    patch.object(speech.state, "set_error") as set_error,
                ):
                    result = speech.speech("Hello")
            finally:
                os.chdir(original_directory)

        self.assertFalse(result)
        set_error.assert_called_once_with("Falha ao reproduzir a resposta por voz.")
        self.assertFalse(speech.state.is_speaking)

    def test_speech_oserror_returns_false(self):
        original_directory = os.getcwd()

        with tempfile.TemporaryDirectory() as working_directory:
            try:
                os.chdir(working_directory)
                with (
                    patch.object(
                        speech.subprocess,
                        "run",
                        side_effect=OSError("process unavailable"),
                    ),
                    patch.object(speech.state, "set_error") as set_error,
                ):
                    result = speech.speech("Hello")
            finally:
                os.chdir(original_directory)

        self.assertFalse(result)
        set_error.assert_called_once_with(
            "Não foi possível reproduzir a resposta por voz."
        )
        self.assertFalse(speech.state.is_speaking)


if __name__ == "__main__":
    unittest.main()
