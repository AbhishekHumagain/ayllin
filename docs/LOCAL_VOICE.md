# Local English male voice

Ayllin Voice v0.4 uses **en_US-ryan-high**, a single-speaker English male neural voice from the Piper voice collection. It does not reproduce or use Gemini's app voice. Quality is subjective; a fixed non-private preview is provided so the user can listen.

- Engine: [OHF-Voice Piper](https://github.com/OHF-Voice/piper1-gpl), installed from PyPI using the locked optional `voice` dependency. Piper engine license is GPL-3.0; review distribution obligations before distributing a bundled server/engine.
- Model/config source: [Piper Ryan high v1.0.0](https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0/en/en_US/ryan/high).
- Dataset/model-card attribution: [RyanSpeech](https://github.com/roholazandie/ryan-tts), Rohola Zandie and collaborators. The supplied model card lists **CC BY-NC-SA 4.0** for its dataset; keep the downloaded MODEL_CARD with the voice and review those terms before commercial use or redistribution. Current use is private/local development.
- Downloaded model is approximately 121 MB plus JSON/model card. Each asset was checked against the repository's published digest. Model assets stay under private ignored `.data/voices`, not in the Android APK.
- Runtime: CPU-only local synthesis, ONNX telemetry disabled, one synthesis at a time, bounded input (1,500 characters). No network service receives reply text. First voice load may take longer; the Android audio request timeout is 60 seconds. This host must stay online and have sufficient RAM; container/server resource tuning is not verified.
- API: authenticated/same-origin `POST /api/voice/speech` with `{ "text": "..." }`. It returns WAV with `Cache-Control: no-store`. No arbitrary model/path/voice ID is accepted. Busy is 429; missing optional engine/model is 503; errors omit private paths/content.
- The model remains cached in backend memory. Spoken text/audio is not persisted by the API. On the phone only a temporary app-private WAV file is used for MediaPlayer and deleted after playback/stop/exit. The static preview artifact contains synthetic sample text only.

The default local demo command automatically includes the `voice` extra only when `.data/voices/en_US-ryan-high.onnx` is present. Standard demo and container installations without voice remain usable as text-only. No paid infrastructure or cloud voice has been configured.
