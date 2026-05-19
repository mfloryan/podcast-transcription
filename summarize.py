#!/usr/bin/env python3
import argparse
import json
import logging
from pathlib import Path

from mlx_lm import generate, load

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

MODEL_PATH = "./llm-model"

# Bielik has 32k tokens. Polish text ~3.2 chars/token, minus ~1k for prompt+response overhead
# → ~98k chars safe limit. Episodes seen so far peak at ~91k chars, so all fit untruncated.
MAX_TRANSCRIPT_CHARS = 98_000

PROMPT_FULL = """\
Napisz streszczenie odcinka podcastu z dnia {date} o krajach: {countries}.

Dla każdego kraju napisz 2–3 zdania opisujące konkretne wydarzenia lub fakty. \
Zacznij od nazwy kraju pogrubionej (**Kraj**). Bez wstępu, bez wypunktowania.

Transkrypcja:
{transcript}

Streszczenie:\
"""

PROMPT_SHORT = """\
Na podstawie poniższego streszczenia napisz jedno zdanie (max 160 znaków) \
z kluczowym tematem dla każdego kraju, oddzielając średnikiem.

{summary}

Jedno zdanie:\
"""


def _generate(model, tokenizer, prompt: str, max_tokens: int) -> str:
    messages = [{"role": "user", "content": prompt}]
    formatted = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    return generate(model, tokenizer, prompt=formatted, max_tokens=max_tokens, verbose=False).strip()


def summarise_full(model, tokenizer, episode: dict) -> str:
    meta = episode["metadata"]
    transcript = episode.get("full_text", "")

    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        transcript = transcript[:MAX_TRANSCRIPT_CHARS] + "…"
        log.warning("  Transcript truncated to fit context window")

    prompt = PROMPT_FULL.format(
        date=meta["date"],
        countries=", ".join(meta["countries"]),
        transcript=transcript,
    )
    return _generate(model, tokenizer, prompt, max_tokens=1400)


def summarise_short(model, tokenizer, full_summary: str) -> str:
    prompt = PROMPT_SHORT.format(summary=full_summary)
    return _generate(model, tokenizer, prompt, max_tokens=280)


def main():
    parser = argparse.ArgumentParser(description="Generate Polish summaries for processed episodes.")
    parser.add_argument("--episodes-dir", default="episodes", help="Episodes directory (default: episodes)")
    parser.add_argument("--force", action="store_true", help="Re-summarise all episodes from scratch")
    args = parser.parse_args()

    episodes_dir = Path(args.episodes_dir)

    needs_full = []
    needs_short = []

    for path in sorted(episodes_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            meta = data["metadata"]
            has_full = bool(meta.get("summary"))
            # Treat short summaries that end mid-word (no sentence-ending punctuation) as missing
            short = meta.get("summary_short", "")
            has_short = bool(short) and short[-1] in ".!?…"
            if args.force or not has_full:
                needs_full.append((path, data))
            elif not has_short:
                needs_short.append((path, data))
        except Exception:
            log.warning("Could not read %s, skipping", path.name)

    if not needs_full and not needs_short:
        log.info("All episodes are up to date. Use --force to regenerate.")
        return

    log.info(
        "Loading model … (%d full, %d short-only)",
        len(needs_full), len(needs_short),
    )
    model, tokenizer = load(MODEL_PATH)
    log.info("Model ready.")

    done = errors = 0

    try:
        for path, data in needs_full:
            log.info("Summarising (full): %s", path.stem)
            try:
                full = summarise_full(model, tokenizer, data)
                short = summarise_short(model, tokenizer, full)
                data["metadata"]["summary"] = full
                data["metadata"]["summary_short"] = short
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                log.info("  short: %s", short)
                done += 1
            except Exception:
                log.exception("  Failed: %s", path.stem)
                errors += 1

        for path, data in needs_short:
            log.info("Summarising (short only): %s", path.stem)
            try:
                short = summarise_short(model, tokenizer, data["metadata"]["summary"])
                data["metadata"]["summary_short"] = short
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                log.info("  short: %s", short)
                done += 1
            except Exception:
                log.exception("  Failed: %s", path.stem)
                errors += 1

    except KeyboardInterrupt:
        log.info("Interrupted. Re-run to continue.")

    log.info("Done. Updated: %d  Errors: %d", done, errors)


if __name__ == "__main__":
    main()
