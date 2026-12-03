# Local English male voice

Ayllin Voice uses **en_US-ryan-high**, a single-speaker English male neural voice from the Piper voice collection. It does not reproduce or use Gemini's app voice. Quality is subjective; a fixed non-private preview is provided so the user can listen.

- Engine: [OHF-Voice Piper](https://github.com/OHF-Voice/piper1-gpl), installed from PyPI using the locked optional `voice` dependency. Piper engine license is GPL-3.0; review distribution obligations before distributing a bundled server/engine.
- Model/config source: [Piper Ryan high v1.0.0](https://huggingface.co/rhasspy/piper-voices/tree/v1.0.0/en/en_US/ryan/high).
- Dataset/model-card attribution: [RyanSpeech](https://github.com/roholazandie/ryan-tts), Rohola Zandie and collaborators. The supplied model card lists **CC BY-NC-SA 4.0** for its dataset; keep the downloaded MODEL_CARD with the voice and review those terms before commercial use or redistribution. Current use is private/local development.
- Downloaded model is approximately 121 MB plus JSON/model card. Each asset was checked against the repository's published digest. Model assets stay under private ignored `.data/voices`, not in the Android APK.
- Runtime: CPU-only local synthesis, ONNX telemetry disabled, one synthesis at a time, bounded input (1,500 characters). No network service receives reply text. First voice load may take longer; the Android audio request timeout is 60 seconds. This host must stay online and have sufficient RAM; the hosted API has a 1.5 GiB memory limit and ONNX threads are capped. A real Linux CPU synthesis check passes within that limit.
- API: authenticated/same-origin `POST /api/voice/speech` with `{ "text": "..." }`. It returns WAV with `Cache-Control: no-store`. No arbitrary model/path/voice ID is accepted. Busy is 429; missing optional engine/model is 503; errors omit private paths/content.
- The model remains cached in backend memory. Spoken text/audio is not persisted by the API. On the phone only a temporary app-private WAV file is used for MediaPlayer and deleted after playback/stop/exit. The static preview artifact contains synthetic sample text only.

The default local demo command automatically includes the `voice` extra only when `.data/voices/en_US-ryan-high.onnx` is present. The production Docker image includes the engine. Model files are installed separately into the private persistent data volume; the application remains usable as text-only before installation. No paid speech API is used.


For a running Hostinger deployment with the current image:

```sh
docker compose --project-name ayllin --env-file /opt/ayllin/.env \
  -f /opt/ayllin/compose.yaml exec -T ayllin-api \
  /app/.venv/bin/python -m ayllin.voice_setup --test
```

The installer verifies fixed sizes and SHA-256 digests, retains old files if a download fails, and skips previously verified assets. The test synthesizes a fixed public sample without storing audio. Keep the model card with the files. Refresh the Voice page after installation. `GET /api/voice/status` is authenticated and reports engine/model readiness without exposing filesystem paths.
