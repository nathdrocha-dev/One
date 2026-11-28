import threading
import unittest
from types import SimpleNamespace

from src.main import _toggle_listening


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


if __name__ == "__main__":
    unittest.main()
