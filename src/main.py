# This is where the connection between `start_listening()` and the interface is made.

import logging
import os
import queue
import threading
from datetime import timedelta
from typing import Protocol

import slint

from src.audio.listener import start_listerning
from src.audio.speech import model_is_ready, model_load_finished, preload_model
from src.exceptions.base_err import setup_logging
from src.utils.state import state
from src.utils.timing import measure

logger = logging.getLogger(__name__)

class ListeningWindow(Protocol):
    assistant_listening: bool


def _toggle_listening(event_status: threading.Event, app: ListeningWindow) -> None:
    if event_status.is_set():
        event_status.clear()
    else:
        event_status.set()

    app.assistant_listening = event_status.is_set()


def main():
    setup_logging()

    with measure("Slint setup"):
        path = os.path.dirname(os.path.abspath(__file__))
        slint_path = os.path.join(path, "..", "frontend", "app-window.slint")
        ui = slint.load_file(slint_path)
        app = ui.MainWindow()

    event_status = threading.Event()
    app.assistant_listening = False
    app.assistant_ready = False
    app.assistant_status = "Loading speech recognition..."

    def switch():
        """Keep the listener Event and the Slint indicator in the same state."""
        if not model_is_ready():
            logger.info("Listener remains disabled while the speech model is loading")
            return

        if event_status.is_set():
            _toggle_listening(event_status, app)
            while True:
                try:
                    state.q.get_nowait()
                except queue.Empty:
                    break
            logger.debug("Discarded pending audio after disabling listener")
        else:
            _toggle_listening(event_status, app)

        is_listening = event_status.is_set()
        logger.info("Listener enabled: %s", is_listening)

    def update_model_status():
        if not model_load_finished():
            return

        readiness_timer.stop()
        if model_is_ready():
            app.assistant_ready = True
            app.assistant_status = "ONE is ready"
            logger.info("ONE is ready to receive commands")
        else:
            app.assistant_status = "Speech recognition failed to load"
            logger.error("ONE cannot receive commands because Whisper did not load")

    app.start_program = switch

    model_loader = threading.Thread(
        target=preload_model,
        name="whisper-preload",
        daemon=True,
    )
    model_loader.start()

    listener = threading.Thread(
        target=start_listerning,
        args=(event_status,),
        name="audio-listener",
        daemon=True,
    )
    listener.start()

    readiness_timer = slint.Timer()
    readiness_timer.start(
        slint.TimerMode.Repeated,
        timedelta(milliseconds=100),
        update_model_status,
    )
    app.run()


if __name__ == "__main__":
    main()
