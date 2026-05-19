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

# Polish country name → continent. Add entries here as new countries appear.
CONTINENT_MAP = {
    # Africa
    "Algieria": "Africa",
    "Demokratyczna Republika Konga": "Africa",
    "Etiopia": "Africa",
    "Ghana": "Africa",
    "Kenia": "Africa",
    "Komory": "Africa",
    "Maroko": "Africa",
    "Nigeria": "Africa",
    "Niger": "Africa",
    "Republika Konga": "Africa",
    "RPA": "Africa",
    "Rwanda": "Africa",
    "Rwanda i RPA": "Africa",
    "Somalia": "Africa",
    "Tunezja": "Africa",
    "Uganda": "Africa",
    # Asia
    "Afganistan": "Asia",
    "Arabia Saudyjska": "Asia",
    "Bhutan": "Asia",
    "Chiny": "Asia",
    "Irak": "Asia",
    "Iran": "Asia",
    "Indie": "Asia",
    "Indonezja": "Asia",
    "Izrael": "Asia",
    "Japonia": "Asia",
    "Kazachstan": "Asia",
    "Korea Południowa": "Asia",
    "Mongolia": "Asia",
    "Nepal": "Asia",
    "Pakistan": "Asia",
    "Palestyna": "Asia",
    "Tajlandia": "Asia",
    "Wietnam": "Asia",
    # Europe
    "Francja": "Europe",
    "Hiszpania": "Europe",
    "Niemcy": "Europe",
    "Rosja": "Europe",
    "Turcja": "Europe",
    "Ukraina": "Europe",
    "Wielka Brytania": "Europe",
    # North America
    "Antigua i Barbuda": "North America",
    "Kanada": "North America",
    "Meksyk": "North America",
    "Portoryko": "North America",
    "Saint Vincent i Grenadyny": "North America",
    "Stany Zjednoczone": "North America",
    "USA": "North America",
    # South America
    "Argentyna": "South America",
    "Brazylia": "South America",
    "Chile": "South America",
    "Ekwador": "South America",
    "Jamajka": "South America",
    "Kuba": "South America",
    "Kostaryka": "South America",
    "Peru": "South America",
    "Trynidad i Tobago": "South America",
    "Urugwaj": "South America",
    "Wenezuela": "South America",

    # Oceania
    "Australia": "Oceania",
    "Nowa Kaledonia": "Oceania",
    "Nowa Zelandia": "Oceania",
    "Palau": "Oceania",
    "Samoa": "Oceania",
    "Wyspy Cooka": "Oceania",
}

CONTINENT_ORDER = ["Africa", "Asia", "South America", "North America", "Oceania", "Europe", "Other"]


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
            continent = "Other"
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
