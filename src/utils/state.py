"""Shared mutable runtime state for audio capture and transcription."""

import queue
import threading


def voice_result(success_text: str, voice_ok: bool) -> str:
    """Build a result phrase from a successful action and its voice result."""
    if voice_ok:
        return success_text
    return f"{success_text.rstrip('.')}, mas a voz falhou."


class AppState:
    def __init__(self) -> None:
        self.q: queue.Queue[object] = queue.Queue()
        self.is_processing: bool = False
        self.is_sleeping: bool = False
        self.is_speaking: bool = False
        self.has_error: bool = False
        self.error_message: str = ""
        self.last_transcript: str = ""
        self.last_command: str = ""
        self.last_result: str = ""
        self.changed = threading.Event()
        self._lock = threading.Lock()

    def _set(self, name: str, value: object) -> None:
        with self._lock:
            if getattr(self, name) == value:
                return
            setattr(self, name, value)
            self.changed.set()

    def set_processing(self, value: bool) -> None:
        self._set("is_processing", value)

    def set_sleeping(self, value: bool) -> None:
        self._set("is_sleeping", value)

    def set_speaking(self, value: bool) -> None:
        self._set("is_speaking", value)

    def set_error(self, message: str) -> None:
        with self._lock:
            changed = not self.has_error or self.error_message != message
            if changed:
                self.has_error = True
                self.error_message = message
                self.changed.set()

    def clear_error(self) -> None:
        with self._lock:
            if not self.has_error and not self.error_message:
                return
            self.has_error = False
            self.error_message = ""
            self.changed.set()

    def set_transcript(self, value: str) -> None:
        self._set("last_transcript", value)

    def set_command(self, value: str) -> None:
        self._set("last_command", value)

    def set_result(self, value: str) -> None:
        self._set("last_result", value)

    def snapshot(self) -> dict[str, bool | str]:
        with self._lock:
            return {
                "is_processing": self.is_processing,
                "is_sleeping": self.is_sleeping,
                "is_speaking": self.is_speaking,
                "has_error": self.has_error,
                "error_message": self.error_message,
                "last_transcript": self.last_transcript,
                "last_command": self.last_command,
                "last_result": self.last_result,
            }

    def consume_snapshot(self) -> dict[str, bool | str]:
        with self._lock:
            snapshot = {
                "is_processing": self.is_processing,
                "is_sleeping": self.is_sleeping,
                "is_speaking": self.is_speaking,
                "has_error": self.has_error,
                "error_message": self.error_message,
                "last_transcript": self.last_transcript,
                "last_command": self.last_command,
                "last_result": self.last_result,
            }
            self.changed.clear()
            return snapshot


state = AppState()
