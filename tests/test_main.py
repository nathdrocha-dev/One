import threading
import unittest
from types import SimpleNamespace

from src.main import _status_for_state, _toggle_listening
from src.utils.state import voice_result


class TestListeningToggle(unittest.TestCase):
    def test_toggle_keeps_event_and_window_property_in_sync(self):
        event_status = threading.Event()
        app = SimpleNamespace(assistant_listening=False)

        _toggle_listening(event_status, app)
        self.assertTrue(event_status.is_set())
        self.assertTrue(app.assistant_listening)

        _toggle_listening(event_status, app)
        self.assertFalse(event_status.is_set())
        self.assertFalse(app.assistant_listening)


class TestAssistantStatus(unittest.TestCase):
    def _snapshot(self, **overrides):
        snapshot = {
            "is_processing": False,
            "is_sleeping": False,
            "is_speaking": False,
            "has_error": False,
            "error_message": "",
            "last_transcript": "",
            "last_command": "",
            "last_result": "",
        }
        snapshot.update(overrides)
        return snapshot

    def test_status_follows_state_priority(self):
        snapshot = {
            "is_processing": True,
            "is_sleeping": False,
            "is_speaking": True,
            "has_error": False,
            "error_message": "",
            "last_transcript": "",
            "last_command": "",
            "last_result": "",
        }

        self.assertEqual(
            _status_for_state(
                snapshot,
                listening=True,
                model_finished=True,
                model_ready=True,
            ),
            "Respondendo...",
        )

        snapshot["is_speaking"] = False
        self.assertEqual(
            _status_for_state(
                snapshot,
                listening=True,
                model_finished=True,
                model_ready=True,
            ),
            "Processando...",
        )

    def test_error_has_priority_over_other_states(self):
        snapshot = {
            "is_processing": True,
            "is_sleeping": False,
            "is_speaking": True,
            "has_error": True,
            "error_message": "Falha de teste",
            "last_transcript": "",
            "last_command": "",
            "last_result": "",
        }

        self.assertEqual(
            _status_for_state(
                snapshot,
                listening=True,
                model_finished=True,
                model_ready=True,
            ),
            "Erro: Falha de teste",
        )

    def test_model_loading_precedes_error(self):
        snapshot = self._snapshot(has_error=True, error_message="Falha de voz")

        self.assertEqual(
            _status_for_state(
                snapshot,
                listening=True,
                model_finished=False,
                model_ready=False,
            ),
            "Carregando reconhecimento de voz...",
        )

    def test_model_failure_status(self):
        self.assertEqual(
            _status_for_state(
                self._snapshot(),
                listening=True,
                model_finished=True,
                model_ready=False,
            ),
            "Falha ao carregar reconhecimento de voz.",
        )

    def test_error_without_message(self):
        self.assertEqual(
            _status_for_state(
                self._snapshot(has_error=True),
                listening=True,
                model_finished=True,
                model_ready=True,
            ),
            "Erro no assistente.",
        )

    def test_sleeping_status(self):
        self.assertEqual(
            _status_for_state(
                self._snapshot(is_sleeping=True),
                listening=True,
                model_finished=True,
                model_ready=True,
            ),
            "Em espera",
        )

    def test_listening_status(self):
        self.assertEqual(
            _status_for_state(
                self._snapshot(),
                listening=True,
                model_finished=True,
                model_ready=True,
            ),
            "Ouvindo...",
        )

    def test_ready_status(self):
        self.assertEqual(
            _status_for_state(
                self._snapshot(),
                listening=False,
                model_finished=True,
                model_ready=True,
            ),
            "Pronto para ouvir",
        )


class TestVoiceResult(unittest.TestCase):
    def test_sleep_success(self):
        self.assertEqual(
            voice_result("Modo de espera ativado.", True),
            "Modo de espera ativado.",
        )

    def test_wake_success(self):
        self.assertEqual(
            voice_result("Assistente acordado.", True),
            "Assistente acordado.",
        )

    def test_voice_failure(self):
        self.assertEqual(
            voice_result("Modo de espera ativado.", False),
            "Modo de espera ativado, mas a voz falhou.",
        )


if __name__ == "__main__":
    unittest.main()
