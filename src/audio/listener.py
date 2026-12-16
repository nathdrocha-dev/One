"""
This is the core part of the code: speech is captured, 
and the resulting bytes are stored in a list (q). 
The data then passes through a transcription function that converts it into text (in English). 
Once converted, the text is processed by a Lexer/Parser/AST structure;
within the AST, it undergoes a conditional check to determine whether it constitutes a valid command.
"""

import logging  # noqa: I001
import queue
import threading

import numpy as np
import sounddevice as sd
import webrtcvad

from src.ast.checker import ast_checker
from src.audio.errors.err_listener import *
from src.audio.speech import speech, transcribe_audio
from src.classifier.model import *
from src.commands.actions import *
from src.lexer.scanner import *
from src.parser.parser import *
from src.utils.config import (
    END_SILENCE_FRAMES,
    FRAME_SIZE,
    MIN_AUDIO_FRAMES,
    SAMPLERATE,
    VAD_AGGRESSIVENESS,
)
from src.utils.state import state, voice_result
from src.utils.timing import measure


logger = logging.getLogger(__name__)
                         
#By default, the event is false
def start_listening(event_status: threading.Event) -> None:
    vad = webrtcvad.Vad(VAD_AGGRESSIVENESS)
    logger.info("Starting audio listener (device=%s, sample_rate=%s)", sd.default.device, SAMPLERATE)
    state.set_sleeping(False)
    buffer = []
    is_recording = False
    offtime = 0
    
    #the callback function, called by the inputStream
    def callback(indata, frames, time, status):
        nonlocal is_recording, offtime
       
        if status:
            logger.warning("Audio input status: %s", status)

        #if the event is false, clear the buffer and return
        if not event_status.is_set() or state.is_processing:
            if len(buffer) > 0:
                buffer.clear()
                is_recording = False
                offtime = 0
            return
        
        clear_indata = indata[:, 0]
        # sounddevice usually provides samples in [-1.0, 1.0], but clipping
        # prevents an out-of-range sample from overflowing when converted to int16.
        clear_bytes = (np.clip(clear_indata, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
    
        if vad.is_speech(clear_bytes, SAMPLERATE):
            if not is_recording:
                logger.info("Speech detected; recording audio")
            is_recording = True
            offtime = 0
            buffer.append(clear_indata.copy())
            
        else:
            if is_recording:
                buffer.append(clear_indata.copy())
                offtime += 1
                
                if offtime > END_SILENCE_FRAMES:
                    if len(buffer) >= MIN_AUDIO_FRAMES:
                        final_audio = np.concatenate(buffer)
                        state.q.put(final_audio)
                        logger.info("Audio queued for transcription (%s frames)", len(buffer))
                    else:
                        logger.debug("Discarded short audio recording (%s frames)", len(buffer))

                    buffer.clear()
                    is_recording = False
                    offtime = 0

    
    try:
        with sd.InputStream(
            samplerate=SAMPLERATE,
            channels=1,
            dtype="float32",
            callback=callback,
            blocksize=FRAME_SIZE,
        ):
            logger.info("Audio input stream opened; waiting for the UI to enable listening")
            speech("Welcome to One. Loading speech recognition.")
            while True:
                event_status.wait() #Blocks thread execution until event() is true

                try:
                    audio_chunk = state.q.get(timeout = 0.5)
                except queue.Empty:
                    continue

                if not event_status.is_set():
                    logger.debug("Discarded audio because the listener was disabled")
                    continue

                state.set_processing(True)
                state.clear_error()
                
                try:
                    with measure("Transcription"):
                        #the transcribe audio function
                        text = transcribe_audio(audio_chunk)
                    
                    # execution time info
                    logger.info("Transcription result: %r", text)
                    state.set_transcript(text or "")
        
                    if text:
                        state.set_command(text)
                        if text == "sleep":
                            state.set_sleeping(True)
                            voice_ok = speech("One is sleeping.")
                            state.set_result(
                                voice_result("Modo de espera ativado.", voice_ok)
                            )
    
                        elif text == "wake":
                            state.set_sleeping(False)
                            voice_ok = speech("One is awake.")
                            state.set_result(
                                voice_result("Assistente acordado.", voice_ok)
                            )
    
                        elif not state.is_sleeping:
                            
                            with measure("Classifier"):
                                
                                #The tf-idf classifier
                                classifier = Classifier()
                                intent_object = classifier.get_intent(text)
                                intent = intent_object.intent
                            

                            with measure("Scanner"):
                                scanner = Scanner(text)
                                scanner.scan()

                            with measure("Parser"):
                                parser = Parser(scanner.tokens, intent)
                                ast_root = parser.parse_command()
                            
                            if ast_root:
                                with measure("AST"):
                                    ast_checker(ast_root)
                                if state.has_error:
                                    state.set_result(
                                        state.error_message or "Falha ao executar o comando."
                                    )
                                else:
                                    state.set_result("Comando executado.")
                            else:
                                state.set_result("Comando não reconhecido.")
                        else:
                            state.set_result("Assistente em espera.")
                    else:
                        state.set_command("")
                        state.set_result("Nenhuma fala reconhecida.")

                except Exception:
                    logger.exception("Error during audio processing pipeline")
                    state.set_error("Falha ao processar o áudio.")
                    state.set_result("Falha ao processar o áudio.")
                    if not speech("An error occurred while processing the audio."):
                        error_message = "Falha ao processar o áudio e ao avisar por voz."
                        state.set_error(error_message)
                        state.set_result(error_message)
                    
                finally:
                    while not state.q.empty():
                        try:
                            state.q.get_nowait()  # pick an item from the queue and discard it
                        except queue.Empty:
                            break
                    state.set_processing(False)
    
    except KeyboardInterrupt:
        speech("Program finished.")
    except Exception:
        logger.exception("Audio listener stopped unexpectedly")


def start_listerning(event_status: threading.Event) -> None:
    """Backward-compatible alias for the correctly named listener entry point."""
    start_listening(event_status)
