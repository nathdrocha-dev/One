import threading
import unittest
from types import SimpleNamespace

from src.main import _status_for_state, _toggle_listening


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


if __name__ == "__main__":
    unittest.main()
