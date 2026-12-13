"""1jeune1solution.gouv.fr (site public de l'État) : offres de stage agrégées depuis Jobteaser, HelloWork,
stage.fr, et des offres déposées directement par les entreprises.

Pas d'API documentée : on lit les données que la page de recherche embarque (« __NEXT_DATA__ »), page par page
(15 offres par page), filtrées sur la région Île-de-France. La liste n'a pas de description : `fetch_details`
lit la page de l'offre (1 requête par nouvelle offre, gardée en cache ensuite).
"""
import json
import re
import time
import urllib.error

from .http import get_text

BASE = "https://www.1jeune1solution.gouv.fr"
PER_PAGE = 15
MAX_PAGES = 400
PAUSE = 0.3  # secondes entre deux pages : on reste discret envers un site public
SOURCE_LABELS = {"jobteaser": "Jobteaser", "hellowork": "HelloWork", "stagefr-decompresse": "stage.fr",
                 "stagefr-compresse": "stage.fr", "interne": "1jeune1solution", "welcome-to-the-jungle": "WTTJ"}


def _next_data(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("page 1jeune1solution sans __NEXT_DATA__ (le site a peut-être changé)")
    return json.loads(m.group(1))["props"]["pageProps"]


def _get(url, params=None, tries=4):
    for attempt in range(tries):
        try:
            return get_text(url, params, timeout=40)
        except urllib.error.HTTPError as e:
            if e.code == 404 or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == tries - 1:
                raise
        time.sleep(3 * 2 ** attempt)


def tasks(cfg):
    c = cfg.get("unjeune") or {}
    if not c.get("enabled", True):
        return []
    return [("unjeune", lambda: fetch(c))]


def fetch(c: dict):
    seen = set()
    for loc in c.get("localisations", ["Île-de-France"]):
        total = None
        for page in range(1, MAX_PAGES + 1):
            res = _next_data(_get(f"{BASE}/stages", {"localisations": loc, "page": page})).get("resultats") or {}
            total = res.get("nombreDeResultats", total)
            items = res.get("resultats") or []
            for o in items:
                slug = o.get("slug")
                if not slug or slug in seen:
                    continue
                seen.add(slug)
                lieu = [x for x in (o.get("localisationFiltree") or []) if x]
                yield {
                    "ext_id": slug,
                    "company": o.get("nomEmployeur") or "",
                    "title": o.get("titre") or "",
                    "url": f"{BASE}/stages/{slug}",
                    "location": ", ".join(lieu),
                    "description": "",
                    "posted_at": None,
                    "via": SOURCE_LABELS.get(o.get("source"), o.get("source")),
                    "domain_hints": o.get("domaines") or [],
                    "duration_hint": o.get("dureeCategorisee"),
                    "start_hint": o.get("dateDeDebutMin"),
                }
            if len(items) < PER_PAGE or (total and page * PER_PAGE >= total):
                break
            time.sleep(PAUSE)


def fetch_details(job_id: str) -> dict:
    slug = job_id.split(":", 1)[1]
    try:
        page = _get(f"{BASE}/stages/{slug}")
    except urllib.error.HTTPError as e:
        if e.code == 404:  # encore dans l'index de recherche, mais l'annonce a été retirée
            return {"gone": True}
        raise
    o = _next_data(page).get("offreDeStage") or {}
    if not o:
        return {"gone": True}
    loc = o.get("localisation") or {}
    return {
        "description": o.get("description") or "",
        "location": ", ".join(x for x in (loc.get("ville"), loc.get("codePostal")) if x),
        "postal_code": loc.get("codePostal"),
        "apply_url": o.get("urlDeCandidature"),
        "start_hint": o.get("dateDeDebutMin"),
    }
