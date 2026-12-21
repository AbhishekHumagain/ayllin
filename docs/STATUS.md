# Ayllin status

Ayllin has a React dashboard, FastAPI backend, native Android companion, and separate background worker. Read-only Gmail/Outlook/Canvas imports, resume-based job-email ranking and three-hour Gmail checks are implemented. Access to individual providers still depends on authorization and school policy.

Ollama-backed conversation supports follow-up questions, persistent history, explicitly saved preferences, bounded retrieval from connected snapshots, and answer source references. A real local Qwen3 4B conversation and saved-preference test passed. Hosted Ollama requires separate operator setup; hosted response speed and full phone conversation behavior remain unverified until deployed and signed in.

Speech playback uses a separately installed English male voice. Android supports push-to-talk. Custom wake-word activation and autonomous account writes are not implemented. First-milestone memory is recent conversation history and owner-managed preferences, not unlimited recall of every old message.
