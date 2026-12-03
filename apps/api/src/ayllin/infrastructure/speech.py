"""Fixed local English male voice. Reply text never leaves the Ayllin host."""

import importlib.util
import io
import json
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
            from piper.config import PiperConfig

            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            _voice = PiperVoice(
                config=PiperConfig.from_dict(
                    json.loads(model.with_suffix(".onnx.json").read_text())
                ),
                session=onnxruntime.InferenceSession(
                    str(model), sess_options=options, providers=["CPUExecutionProvider"]
                ),
                download_dir=model.parent,
            )
        output = io.BytesIO()
        with wave.open(output, "wb") as audio:
            _voice.synthesize_wav(text, audio)
        return output.getvalue()
    finally:
        _lock.release()


def status():
    model = data_dir() / "voices" / "en_US-ryan-high.onnx"
    model_installed = (
        model.is_file()
        and model.stat().st_size == 120786792
        and model.with_suffix(".onnx.json").is_file()
    )
    engine_installed = importlib.util.find_spec("piper") is not None
    return {
        "ready": model_installed and engine_installed,
        "name": VOICE_NAME,
        "model_installed": model_installed,
        "engine_installed": engine_installed,
    }
