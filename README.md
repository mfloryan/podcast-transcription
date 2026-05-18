# Dział Zagraniczny — Transcript Archive

A local pipeline for transcribing and browsing *Dział Zagraniczny – Podsumowanie Tygodnia* podcast episodes using a local Whisper model on Apple Silicon.

## Requirements

- Python 3.10+
- [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) (Apple Silicon)
- Flask
- ffmpeg (available on `PATH`)
- A local Whisper model symlinked as `./whisper-model` (large-v3 recommended)

```bash
pip install mlx-whisper flask
```

## Transcribing episodes

Drop `.mp3` files into the `in/` folder, then run:

```bash
python process.py
```

Each file is converted to a 16 kHz mono WAV, transcribed, and saved as `episodes/YYYY-MM-DD.json`. The MP3 is moved to `episodes/audio/`. Already-processed episodes are skipped — re-dropping a file into `in/` is safe.

Options:

```
--in-dir PATH        Input folder (default: in)
--episodes-dir PATH  Output directory (default: episodes)
```

## Browsing transcripts

```bash
python app.py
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
