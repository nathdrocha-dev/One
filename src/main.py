# This is where the connection between `start_listening()` and the interface is made.

import logging
import os
import queue
import threading
from datetime import timedelta
from typing import Protocol

import slint

from src.exceptions.base_err import setup_logging
from src.utils.state import state
from src.utils.timing import measure

logger = logging.getLogger(__name__)

class AssistantWindow(Protocol):
    assistant_listening: bool
    assistant_ready: bool
    assistant_processing: bool
    assistant_speaking: bool
    assistant_sleeping: bool
    assistant_error: bool
    assistant_status: str
    assistant_error_message: str
    assistant_transcript: str
    assistant_command: str
    assistant_result: str


def _toggle_listening(event_status: threading.Event, app: AssistantWindow) -> None:
    if event_status.is_set():
        event_status.clear()
    else:
        event_status.set()

    app.assistant_listening = event_status.is_set()


def _status_for_state(
    snapshot: dict[str, bool | str],
    *,
    listening: bool,
    model_finished: bool,
    model_ready: bool,
) -> str:
    if not model_finished:
        return "Carregando reconhecimento de voz..."
    if not model_ready:
        return "Falha ao carregar reconhecimento de voz."
    if snapshot["has_error"]:
        message = str(snapshot["error_message"]).strip()
        return f"Erro: {message}" if message else "Erro no assistente."
    if snapshot["is_speaking"]:
        return "Respondendo..."
    if snapshot["is_processing"]:
        return "Processando..."
    if snapshot["is_sleeping"]:
        return "Em espera"
    if listening:
        return "Ouvindo..."
    return "Pronto para ouvir"


def main():
    setup_logging()
    from src.audio.listener import start_listening
    from src.audio.speech import model_is_ready, model_load_finished, preload_model

    with measure("Slint setup"):
        path = os.path.dirname(os.path.abspath(__file__))
        slint_path = os.path.join(path, "..", "frontend", "app-window.slint")
        ui = slint.load_file(slint_path)
        app = ui.MainWindow()

    event_status = threading.Event()
    app.assistant_listening = False
    app.assistant_ready = False
    app.assistant_status = "Carregando reconhecimento de voz..."
    app.assistant_processing = False
    app.assistant_speaking = False
    app.assistant_sleeping = False
    app.assistant_error = False
    app.assistant_error_message = ""
    app.assistant_transcript = ""
    app.assistant_command = ""
    app.assistant_result = ""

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

    model_status_reported = False
    model_ready = False
    ui_initialized = False
    last_listening = False

    def update_ui() -> None:
        nonlocal model_status_reported, model_ready, ui_initialized, last_listening

        model_finished = model_load_finished()
        model_status_changed = False
        if not model_status_reported and model_finished:
            model_status_reported = True
            model_ready = model_is_ready()
            model_status_changed = True
            if model_ready:
                logger.info("ONE is ready to receive commands")
            else:
                logger.error("ONE cannot receive commands because Whisper did not load")

        listening = event_status.is_set()
        state_changed = state.changed.is_set()
        if state_changed:
            snapshot = state.consume_snapshot()
        else:
            snapshot = state.snapshot()

        if ui_initialized and not state_changed and listening == last_listening and not model_status_changed:
            return

        app.assistant_listening = listening
        app.assistant_ready = model_ready
        app.assistant_processing = bool(snapshot["is_processing"])
        app.assistant_speaking = bool(snapshot["is_speaking"])
        app.assistant_sleeping = bool(snapshot["is_sleeping"])
        app.assistant_error = model_status_reported and (
            not model_ready or bool(snapshot["has_error"])
        )
        app.assistant_error_message = (
            "Falha ao carregar reconhecimento de voz."
            if model_status_reported and not model_ready
            else str(snapshot["error_message"])
        )
        app.assistant_status = _status_for_state(
            snapshot,
            listening=listening,
            model_finished=model_status_reported,
            model_ready=model_ready,
        )
        app.assistant_transcript = str(snapshot["last_transcript"])
        app.assistant_command = str(snapshot["last_command"])
        app.assistant_result = str(snapshot["last_result"])

        ui_initialized = True
        last_listening = listening

    app.start_program = switch

    model_loader = threading.Thread(
        target=preload_model,
        name="whisper-preload",
        daemon=True,
    )
    model_loader.start()

    listener = threading.Thread(
        target=start_listening,
        args=(event_status,),
        name="audio-listener",
        daemon=True,
    )
    listener.start()

    ui_timer = slint.Timer()
    ui_timer.start(
        slint.TimerMode.Repeated,
        timedelta(milliseconds=100),
        update_ui,
    )
    app.run()


if __name__ == "__main__":
    main()
