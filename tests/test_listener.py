import queue
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.audio import listener


class SingleChunkQueue:
    def __init__(self):
        self.has_chunk = True

    def get(self, timeout=None):
        if self.has_chunk:
            self.has_chunk = False
            return object()
        raise KeyboardInterrupt

    def empty(self):
        return True

    def get_nowait(self):
        raise queue.Empty


class TestListenerPipeline(unittest.TestCase):
    def setUp(self):
        listener.state.clear_error()
        listener.state.set_processing(False)
        listener.state.set_sleeping(False)
        listener.state.set_command("previous command")
        listener.state.set_result("previous result")
        listener.state.set_transcript("")

    def tearDown(self):
        listener.state.clear_error()
        listener.state.set_processing(False)
        listener.state.set_sleeping(False)

    def _run_listener(
        self,
        transcript,
        *,
        ast_error=None,
        pipeline_error=False,
        announcement_ok=True,
    ):
        original_queue = listener.state.q
        listener.state.q = SingleChunkQueue()
        event_status = threading.Event()
        event_status.set()

        def speech_side_effect(text):
            if text == "An error occurred while processing the audio.":
                return announcement_ok
            return True

        classifier = MagicMock()
        classifier.get_intent.return_value = SimpleNamespace(intent="TEST")
        scanner = MagicMock()
        scanner.tokens = []
        parser = MagicMock()
        parser.parse_command.return_value = None if transcript is None else object()

        def check_ast(_):
            if ast_error is not None:
                listener.state.set_error(ast_error)

        try:
            with (
                patch.object(listener.sd, "InputStream", return_value=MagicMock()),
                patch.object(
                    listener.webrtcvad,
                    "Vad",
                    return_value=SimpleNamespace(is_speech=MagicMock(return_value=False)),
                ),
                patch.object(listener, "speech", side_effect=speech_side_effect),
                patch.object(
                    listener,
                    "transcribe_audio",
                    side_effect=RuntimeError("pipeline failed") if pipeline_error else None,
                    return_value=transcript,
                ),
                patch.object(listener, "Classifier", return_value=classifier),
                patch.object(listener, "Scanner", return_value=scanner),
                patch.object(listener, "Parser", return_value=parser),
                patch.object(listener, "ast_checker", side_effect=check_ast),
            ):
                listener.start_listening(event_status)
        finally:
            listener.state.q = original_queue

    def test_empty_transcription_clears_command_and_sets_result(self):
        self._run_listener(None)

        self.assertEqual(listener.state.last_command, "")
        self.assertEqual(listener.state.last_result, "Nenhuma fala reconhecida.")

    def test_ast_without_error_sets_success_result(self):
        self._run_listener("open app")

        self.assertEqual(listener.state.last_result, "Comando executado.")

    def test_ast_error_sets_specific_error_result(self):
        self._run_listener("open app", ast_error="Falha ao executar a ação.")

        self.assertEqual(listener.state.last_result, "Falha ao executar a ação.")

    def test_pipeline_error_preserved_when_announcement_succeeds(self):
        self._run_listener(
            "open app",
            pipeline_error=True,
            announcement_ok=True,
        )

        self.assertEqual(listener.state.error_message, "Falha ao processar o áudio.")
        self.assertEqual(listener.state.last_result, "Falha ao processar o áudio.")

    def test_pipeline_and_announcement_errors_are_both_reported(self):
        self._run_listener(
            "open app",
            pipeline_error=True,
            announcement_ok=False,
        )

        expected = "Falha ao processar o áudio e ao avisar por voz."
        self.assertEqual(listener.state.error_message, expected)
        self.assertEqual(listener.state.last_result, expected)


if __name__ == "__main__":
    unittest.main()
