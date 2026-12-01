import os
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request

from .external_api_utils import request_json


_musicbrainz_lock = threading.Lock()
_last_musicbrainz_request = 0.0


def search_musicbrainz_releases(artist, title):
    artist = artist.strip()
    title = title.strip()
    if not artist or not title:
        raise ValueError("Ingresa el nombre del disco y el artista para buscar.")

    def escape_query(value):
        return value.replace("\\", "\\\\").replace('"', '\\"')

    query = f'release:"{escape_query(title)}" AND artist:"{escape_query(artist)}"'
    url = "https://musicbrainz.org/ws/2/release/?" + urlencode({
        "query": query,
        "fmt": "json",
        "limit": 8,
    })
    request = Request(url, headers={
        "User-Agent": os.environ.get(
            "MUSICBRAINZ_USER_AGENT",
            "YeezyStore/1.0 (https://yeezy-store.netlify.app/)",
        ),
        "Accept": "application/json",
    })
    global _last_musicbrainz_request
    with _musicbrainz_lock:
        wait_seconds = 1 - (time.monotonic() - _last_musicbrainz_request)
        if wait_seconds > 0:
            time.sleep(wait_seconds)
        _last_musicbrainz_request = time.monotonic()
    data = request_json(request)

    releases = []
    for release in data.get("releases", []):
        artist_credit = release.get("artist-credit", [])
        artist_name = " ".join(
            credit.get("name", "")
            for credit in artist_credit
            if isinstance(credit, dict)
        ).strip()
        date = release.get("date") or ""
        releases.append({
            "id": release.get("id"),
            "title": release.get("title", ""),
            "artist": artist_name,
            "date": date,
            "year": int(date[:4]) if len(date) >= 4 and date[:4].isdigit() else None,
            "country": release.get("country"),
            "score": release.get("score"),
        })
    return releases
