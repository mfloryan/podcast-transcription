#!/usr/bin/env python3
import argparse
import json
import logging
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import mlx_whisper

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

MODEL_PATH = "./whisper-model"
INITIAL_PROMPT = "To jest podkast Podsumowanie Tygodnia z cyklu Dział Zagraniczny."

FILENAME_RE = re.compile(
    r"Podsumowanie tygodnia (\d{4}-\d{2}-\d{2}) \((.+)\)",
    re.IGNORECASE,
)


def parse_filename(stem: str):
    m = FILENAME_RE.match(stem)
    if not m:
        return None, []
    date_str = m.group(1)
    countries = [c.strip() for c in m.group(2).split(" - ")]
    return date_str, countries


def convert_to_wav(mp3_path: Path, wav_path: Path):
    subprocess.run(
        [
            "ffmpeg", "-i", str(mp3_path),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            str(wav_path), "-y", "-loglevel", "warning",
        ],
        check=True,
    )


def transcribe_audio(wav_path: Path) -> dict:
    return mlx_whisper.transcribe(
        str(wav_path),
        path_or_hf_repo=MODEL_PATH,
        initial_prompt=INITIAL_PROMPT,
        language="pl",
        verbose=False,
        condition_on_previous_text=False,
        compression_ratio_threshold=2.4,
        no_speech_threshold=0.6,
        temperature=(0.0, 0.2, 0.4, 0.6),
        best_of=5,
    )


def build_episode(date_str: str, countries: list, original_filename: str, result: dict) -> dict:
    segments = [
        {
            "start": seg["start"],
            "end": seg["end"],
            "text": seg["text"].strip(),
            "avg_logprob": seg.get("avg_logprob", 0.0),
            "no_speech_prob": seg.get("no_speech_prob", 0.0),
        }
        for seg in result["segments"]
        if seg["text"].strip()
    ]
    full_text = " ".join(s["text"] for s in segments)
    return {
        "metadata": {
            "title": f"Podsumowanie tygodnia {date_str}",
            "date": date_str,
            "countries": countries,
            "original_filename": original_filename,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        },
        "segments": segments,
        "full_text": full_text,
    }


def process_file(mp3_path: Path, episodes_dir: Path) -> bool:
    date_str, countries = parse_filename(mp3_path.stem)
    if not date_str:
        log.warning("Skipping unrecognised filename: %s", mp3_path.name)
        return False

    slug = date_str  # YYYY-MM-DD is unique per weekly episode
    json_path = episodes_dir / f"{slug}.json"

    if json_path.exists():
        log.info("Already processed, skipping: %s", mp3_path.name)
        return False

    log.info("Processing: %s", mp3_path.name)

    audio_dir = episodes_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = Path(tmp.name)

    try:
        log.info("  Converting to WAV...")
        convert_to_wav(mp3_path, wav_path)
        log.info("  Transcribing (this takes a while)...")
        result = transcribe_audio(wav_path)
    finally:
        wav_path.unlink(missing_ok=True)

    episode = build_episode(date_str, countries, mp3_path.name, result)
    json_path.write_text(json.dumps(episode, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("  Saved: %s", json_path)

    dest = audio_dir / mp3_path.name
    shutil.move(str(mp3_path), dest)
    log.info("  Moved audio to: %s", dest)

    # Re-encode to CBR so browser seeking is accurate (VBR drifts progressively)
    cbr_tmp = dest.with_stem(dest.stem + "__cbr")
    subprocess.run(
        [
            "ffmpeg", "-i", str(dest),
            "-codec:a", "libmp3lame", "-b:a", "128k",
            str(cbr_tmp), "-y", "-loglevel", "warning",
        ],
        check=True,
    )
    cbr_tmp.replace(dest)
    log.info("  Re-encoded to 128k CBR")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Transcribe podcast episodes from the in/ folder."
    )
    parser.add_argument("--in-dir", default="in", help="Input directory (default: in)")
    parser.add_argument(
        "--episodes-dir", default="episodes", help="Output directory (default: episodes)"
    )
    args = parser.parse_args()

    in_dir = Path(args.in_dir)
    episodes_dir = Path(args.episodes_dir)
    episodes_dir.mkdir(parents=True, exist_ok=True)

    mp3_files = sorted(in_dir.glob("*.mp3"))
    if not mp3_files:
        log.info("No MP3 files found in %s", in_dir)
        return

    log.info("Found %d MP3 file(s) to consider", len(mp3_files))
    processed = skipped = errors = 0

    try:
        for mp3_path in mp3_files:
            try:
                if process_file(mp3_path, episodes_dir):
                    processed += 1
                else:
                    skipped += 1
            except Exception:
                log.exception("Failed to process: %s", mp3_path.name)
                errors += 1
    except KeyboardInterrupt:
        log.info("Interrupted. Re-run to continue from where you left off.")

    log.info("Done. Processed: %d  Skipped: %d  Errors: %d", processed, skipped, errors)


if __name__ == "__main__":
    main()
