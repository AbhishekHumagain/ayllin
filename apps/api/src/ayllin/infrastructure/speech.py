"""Fixed local English male voice. Reply text never leaves the Ayllin host."""

import io
import threading
import wave

from ayllin.infrastructure.config import data_dir

_lock = threading.Lock()
_voice = None
VOICE_NAME = "Ryan · English male · local neural speech"


def synthesize(text):
    global _voice
    if not _lock.acquire(blocking=False):
        raise BlockingIOError("Voice is busy")
    try:
        model = data_dir() / "voices" / "en_US-ryan-high.onnx"
        if not model.is_file() or not model.with_suffix(".onnx.json").is_file():
            raise FileNotFoundError("Local voice model not installed")
        if _voice is None:
            import onnxruntime

            onnxruntime.disable_telemetry_events()
            from piper import PiperVoice

            _voice = PiperVoice.load(str(model), use_cuda=False)
        output = io.BytesIO()
        with wave.open(output, "wb") as audio:
            _voice.synthesize_wav(text, audio)
        return output.getvalue()
    finally:
        _lock.release()
