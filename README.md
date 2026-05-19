# Dział Zagraniczny — Transcript Archive

A local pipeline for transcribing and browsing *Dział Zagraniczny – Podsumowanie Tygodnia* podcast episodes using a local Whisper model on Apple Silicon.

## Requirements

- [uv](https://docs.astral.sh/uv/) — handles Python and dependencies
- ffmpeg available on `PATH`
- A local Whisper model symlinked as `./whisper-model` (large-v3 recommended)
- A local Bielik LLM at `./llm-model` for summaries (see below)

No manual virtualenv setup needed — `uv run` handles everything.

## Downloading the LLM

Summaries use [Bielik-11B](https://huggingface.co/speakleash/Bielik-11B-v3.0-Instruct-MLX-8bit), a Polish-native model in MLX format (~11 GB):

```bash
huggingface-cli download speakleash/Bielik-11B-v3.0-Instruct-MLX-8bit --local-dir ./llm-model
```

## Transcribing episodes

Drop `.mp3` files into the `in/` folder, then run:

```bash
uv run process.py
```

Each file is converted to a 16 kHz mono WAV, transcribed, and saved as `episodes/YYYY-MM-DD.json`. The MP3 is moved to `episodes/audio/`. Already-processed episodes are skipped — re-dropping a file into `in/` is safe.

Ctrl+C stops cleanly after the current episode finishes its in-progress step; re-running picks up where you left off.

Options:

```
--in-dir PATH        Input folder (default: in)
--episodes-dir PATH  Output directory (default: episodes)
```

## Generating summaries

Once episodes are transcribed, generate Polish summaries with Bielik:

```bash
uv run summarize.py
```

Already-summarised episodes are skipped automatically. Use `--force` to regenerate all. Summaries are stored in each episode's JSON and shown on the index page and episode view.

## Browsing transcripts

```bash
uv run app.py
```

Open http://localhost:5000. Click any segment in the transcript to seek the audio player to that point.

## Episode filename format

```
Podsumowanie tygodnia YYYY-MM-DD (Country1 - Country2 - Country3).mp3
```

Files that don't match this pattern are skipped with a warning.

## Confidence colours

Segments are coloured by Whisper's average log-probability:

| Colour | Threshold | Meaning |
|--------|-----------|---------|
| Green  | logprob ≥ −0.4  | High confidence |
| Yellow | −1.0 ≤ logprob < −0.4 | Uncertain |
| Red    | logprob < −1.0  | Low confidence / possible hallucination |

## Folder structure

```
in/                   # Drop MP3s here
episodes/
  YYYY-MM-DD.json     # Transcript + metadata per episode
  audio/              # MP3s after processing
templates/            # Jinja2 HTML templates
static/               # CSS
process.py            # Transcription CLI
app.py                # Web UI server
whisper-model/        # Symlink to local Whisper model
```
