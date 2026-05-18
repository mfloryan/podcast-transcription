#!/usr/bin/env python3
import json
from pathlib import Path

from flask import Flask, abort, render_template, send_file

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


@app.route("/")
def index():
    return render_template("index.html", episodes=load_episodes())


@app.route("/episode/<slug>")
def episode(slug: str):
    data = load_episode(slug)
    if not data:
        abort(404)
    return render_template("episode.html", slug=slug, episode=data)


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
