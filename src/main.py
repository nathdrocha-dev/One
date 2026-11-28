# This is where the connection between `start_listening()` and the interface is made.

import os
import threading
from typing import Protocol

import slint

from src.audio.listener import *


class ListeningWindow(Protocol):
    assistant_listening: bool


def _toggle_listening(event_status: threading.Event, app: ListeningWindow) -> None:
    if event_status.is_set():
        event_status.clear()
    else:
        event_status.set()

    app.assistant_listening = event_status.is_set()


def main():
    path = os.path.dirname(os.path.abspath(__file__))
    slint_path = os.path.join(path, '..', 'frontend', 'app-window.slint')

    #load the ui
    ui = slint.load_file(slint_path)
    app = ui.MainWindow()

    event_status = threading.Event()
    event_status.clear()

    def switch() -> None:
        #Is called when the user toggles the program on/off
        _toggle_listening(event_status, app)

    app.start_program = switch

    listener = threading.Thread(target=start_listerning, args=(event_status,))
    listener.daemon = True
    listener.start()

    app.run()


if __name__ == "__main__":
    main()
