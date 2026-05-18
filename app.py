#!/usr/bin/env python3
import json
import re
from pathlib import Path

from flask import Flask, abort, render_template, request, send_file
from markupsafe import Markup, escape

EPISODES_DIR = Path("episodes")

app = Flask(__name__)


def load_episodes():
    episodes = []
    for json_path in sorted(EPISODES_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            episodes.append({"slug": json_path.stem, "metadata": data["metadata"]})
        except Exception:
            pass
    return episodes


def load_episode(slug: str):
    json_path = EPISODES_DIR / f"{slug}.json"
    if not json_path.exists():
        return None
    return json.loads(json_path.read_text(encoding="utf-8"))


@app.template_filter("highlight")
def highlight_filter(text: str, q: str) -> Markup:
    safe_text = str(escape(text))
    highlighted = re.sub(
        f"({re.escape(q)})", r"<mark>\1</mark>", safe_text, flags=re.IGNORECASE
    )
    return Markup(highlighted)


@app.route("/")
def index():
    return render_template("index.html", episodes=load_episodes())


@app.route("/episode/<slug>")
def episode(slug: str):
    data = load_episode(slug)
    if not data:
        abort(404)
    seek_to = request.args.get("t", type=float)
    search_q = request.args.get("q", "").strip() or None
    return render_template("episode.html", slug=slug, episode=data, seek_to=seek_to, search_q=search_q)


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    error = None
    results = []

    if q and len(q) < 3:
        error = "Enter at least 3 characters."
    elif q:
        q_lower = q.lower()
        for json_path in sorted(EPISODES_DIR.glob("*.json"), reverse=True):
            try:
                data = json.loads(json_path.read_text(encoding="utf-8"))
                matches = [
                    seg for seg in data["segments"]
                    if q_lower in seg["text"].lower()
                ]
                if matches:
                    results.append({
                        "slug": json_path.stem,
                        "metadata": data["metadata"],
                        "matches": matches,
                    })
            except Exception:
                pass

    total_matches = sum(len(ep["matches"]) for ep in results)
    return render_template("search.html", q=q, results=results, error=error, total_matches=total_matches)


@app.route("/audio/<slug>")
def audio(slug: str):
    data = load_episode(slug)
    if not data:
        abort(404)
    audio_path = EPISODES_DIR / "audio" / data["metadata"]["original_filename"]
    if not audio_path.exists():
        abort(404)
    return send_file(audio_path, mimetype="audio/mpeg", conditional=True)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
