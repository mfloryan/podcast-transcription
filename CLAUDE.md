# Dział Zagraniczny — Transcription Project

## What this is

A local pipeline that transcribes Polish podcast episodes ("Dział Zagraniczny – Podsumowanie Tygodnia") using mlx_whisper (Apple Silicon, large-v3 model), stores results as JSON, and serves them through a Flask web UI with click-to-seek transcript navigation. Growing catalogue, ~65 episodes as of mid-2026.

Dependencies managed via uv (`pyproject.toml`). Run with `uv run process.py` / `uv run app.py` — no venv activation needed.

## Key files

| File | Purpose |
|------|---------|
| `process.py` | CLI: scan `in/`, convert MP3→WAV, transcribe, save JSON, move MP3 |
| `summarize.py` | CLI: generate per-episode summaries via local Bielik LLM; two-pass (full then short) |
| `app.py` | Flask web server for browsing episodes |
| `whisper-model/` | Symlink to local large-v3 Whisper model |
| `llm-model/` | Symlink to local Bielik-11B model for summarisation |

## Folder layout

```
in/              # Drop MP3s here
episodes/
  *.json         # One JSON per episode; slug = YYYY-MM-DD (unique per weekly episode)
  audio/         # MP3s moved here after processing
templates/       # Jinja2 templates (index.html, episode.html, search.html)
static/          # style.css
```

## Episode JSON schema

```json
{
  "metadata": {
    "title": "Podsumowanie tygodnia YYYY-MM-DD",
    "date": "YYYY-MM-DD",
    "countries": ["Country1", "Country2", "Country3"],
    "original_filename": "Podsumowanie tygodnia ... .mp3",
    "processed_at": "<ISO 8601 UTC>"
  },
  "segments": [
    { "start": 0.0, "end": 5.2, "text": "...", "avg_logprob": -0.3, "no_speech_prob": 0.01 }
  ],
  "full_text": "..."
}
```

## Filename convention

```
Podsumowanie tygodnia YYYY-MM-DD (Country1 - Country2 - Country3).mp3
```

## Whisper transcription parameters

Tuned for Polish speech with loop-breaking settings — do not change without good reason:

- `condition_on_previous_text=False` — prevents history bias causing hallucination loops
- `compression_ratio_threshold=2.4` — rejects single-token repetition floods
- `no_speech_threshold=0.6` — prevents trailing silence from seeding loops
- `temperature=(0.0, 0.2, 0.4, 0.6)` — progressive randomness fallback
- `best_of=5` — sample quality

## Skip logic

`process.py` checks whether `episodes/<slug>.json` exists before processing. Safe to re-drop files into `in/`.

## Confidence colour thresholds

- Green: `avg_logprob >= -0.4`
- Yellow: `-1.0 <= avg_logprob < -0.4`
- Red: `avg_logprob < -1.0`

These thresholds are applied consistently in both `process.py` (console output) and the web UI (`episode.html` + `style.css`).

## Planned future work

- Cross-episode LLM querying — `/ask` page feeding relevant `full_text` to Bielik; no embeddings needed to start
- Highlight current segment during playback (segment timestamps + `requestAnimationFrame`)
- SRT/VTT subtitle export — trivially derived from segment data
- Semantic search across episodes via embeddings (deferred — plain text sufficient for now)
