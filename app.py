#!/usr/bin/env python3
import json
import re
from collections import defaultdict
from pathlib import Path

import markdown as md
from flask import Flask, abort, render_template, request, send_file
from markupsafe import Markup, escape

EPISODES_DIR = Path("episodes")

app = Flask(__name__)

_CONTINENTS = {
    "Afryka": [
        "Algieria", "Burkina Faso", "Demokratyczna Republika Konga", "Dżibuti",
        "Egipt", "Etiopia", "Ghana", "Kamerun", "Kenia", "Komory",
        "Madagaskar", "Malawi", "Mali", "Maroko", "Nigeria", "Niger",
        "Republika Konga", "RPA", "Rwanda", "Rwanda i RPA",
        "Somalia", "Tunezja", "Uganda", "Wybrzeże Kości Słoniowej", "Zambia", "Zimbabwe",
    ],
    "Azja": [
        "Afganistan", "Arabia Saudyjska", "Bangladesz", "Bhutan", "Chiny",
        "Filipiny", "Hong Kong", "Irak", "Iran", "Indie", "Indonezja",
        "Izrael", "Japonia", "Kambodża", "Kazachstan", "Kirgistan",
        "Korea Południowa", "Laos", "Malezja", "Mongolia", "Nepal",
        "Pakistan", "Palestyna", "Singapur", "Tajlandia", "Wietnam",
    ],
    "Europa": [
        "Francja", "Hiszpania", "Niemcy", "Rosja",
        "Turcja", "Ukraina", "Wielka Brytania", "Włochy",
    ],
    "Ameryka Północna": [
        "Antigua i Barbuda", "Haiti", "Kanada", "Karaiby", "Meksyk", "Nikaragua",
        "Portoryko", "Saint Vincent i Grenadyny", "Stany Zjednoczone", "USA",
    ],
    "Ameryka Południowa": [
        "Argentyna", "Boliwia", "Brazylia", "Chile", "Ekwador", "Gujana",
        "Jamajka", "Kuba", "Kolumbia", "Kostaryka", "Peru",
        "Trynidad i Tobago", "Urugwaj", "Wenezuela",
    ],
    "Oceania": [
        "Australia", "Nowa Kaledonia", "Nowa Zelandia", "Palau",
        "Papua-Nowa Gwinea", "Samoa", "Wyspy Cooka",
    ],
}

# Add new countries to _CONTINENTS above; this map is derived automatically.
CONTINENT_MAP = {
    country: continent
    for continent, countries in _CONTINENTS.items()
    for country in countries
}

CONTINENT_ORDER = ["Afryka", "Azja", "Ameryka Południowa", "Ameryka Północna", "Oceania", "Europa", "Nieokreślony"]


def build_country_stats(episodes: list) -> tuple[list, list]:
    """Returns (continent_groups, unmapped_countries)."""
    country_episodes = defaultdict(list)
    for ep in episodes:
        for country in ep["metadata"]["countries"]:
            country_episodes[country].append({"slug": ep["slug"], "date": ep["metadata"]["date"]})

    by_continent = defaultdict(list)
    unmapped = []
    for country, eps in country_episodes.items():
        continent = CONTINENT_MAP.get(country)
        if continent is None:
            unmapped.append(country)
            continent = "Nieokreślony"
        by_continent[continent].append({
            "name": country,
            "count": len(eps),
            "episodes": sorted(eps, key=lambda e: e["date"], reverse=True),
        })

    result = []
    for continent in CONTINENT_ORDER:
        if continent in by_continent:
            countries = sorted(by_continent[continent], key=lambda c: (-c["count"], c["name"]))
            result.append({"continent": continent, "countries": countries})
    return result, sorted(unmapped)


def format_duration(seconds: float) -> str:
    total = int(seconds)
    h, m = divmod(total // 60, 60)
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m"


def load_episodes():
    episodes = []
    for json_path in sorted(EPISODES_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            segments = data.get("segments", [])
            duration = format_duration(segments[-1]["end"]) if segments else None
            episodes.append({"slug": json_path.stem, "metadata": data["metadata"], "duration": duration})
        except Exception:
            pass
    return episodes


def load_episode(slug: str):
    json_path = EPISODES_DIR / f"{slug}.json"
    if not json_path.exists():
        return None
    return json.loads(json_path.read_text(encoding="utf-8"))


@app.template_filter("markdown")
def markdown_filter(text: str) -> Markup:
    return Markup(md.markdown(text, extensions=["nl2br"]))


@app.template_filter("highlight")
def highlight_filter(text: str, q: str) -> Markup:
    safe_text = str(escape(text))
    highlighted = re.sub(
        f"({re.escape(q)})", r"<mark>\1</mark>", safe_text, flags=re.IGNORECASE
    )
    return Markup(highlighted)


@app.route("/")
def index():
    episodes = load_episodes()
    country_groups, unmapped = build_country_stats(episodes)
    return render_template("index.html", episodes=episodes, country_stats=country_groups, unmapped_countries=unmapped)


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
