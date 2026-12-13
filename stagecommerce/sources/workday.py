"""Workday (sites carrières « myworkdayjobs.com » des grands groupes, API JSON publique, sans clé).

Config : { "Nom affiché": "<tenant>.wd<N>/<site>" }, lu dans l'URL de la page carrières
https://<tenant>.wd<N>.myworkdayjobs.com/<site> (ex. "Thales": "thales.wd3/Careers").
La liste n'a ni description ni pays fiable : `fetch_details` les récupère (1 requête par nouvelle offre).
"""
import json
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from ..normalize import guess_country, html_to_text, is_internship
from .http import UA

QUERIES = ("stage", "stagiaire", "intern", "internship")
PAGE = 20        # maximum accepté par Workday
MAX_PAGES = 5    # par recherche : les résultats sont triés par pertinence, les stages arrivent en tête


def _parse(entry: str):
    m = re.fullmatch(r"([\w-]+)\.(wd\d+)/([\w-]+)", entry.strip())
    if not m:
        raise ValueError(f"entrée Workday invalide : {entry!r} (attendu « tenant.wdN/site »)")
    return m.groups()


def _base(tenant, wd, site):
    return f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}"


MAX_DETAILS_PER_RUN = 40  # détails téléchargés par site et par fetch (le reste aux suivants / à l'ouverture)

# Workday limite chaque site à ~30 requêtes/minute (429 au-delà) : une requête toutes les 2 s par site
# (les sites, eux, sont interrogés en parallèle), et nouvel essai après une pause en cas de 429.
MIN_INTERVAL = 2.0
_pace_lock = threading.Lock()
_pace: dict[str, list] = {}  # tenant -> [verrou, heure de la dernière requête]


def _wait_turn(tenant):
    with _pace_lock:
        slot = _pace.setdefault(tenant, [threading.Lock(), 0.0])
    with slot[0]:
        delay = slot[1] + MIN_INTERVAL - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        slot[1] = time.monotonic()


def _req(url, body=None, tries=6, timeout=30):
    tenant = url.split("//", 1)[1].split(".", 1)[0]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": UA, "Accept": "application/json", "Content-Type": "application/json"})
    for attempt in range(tries):
        _wait_turn(tenant)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or attempt == tries - 1:
                raise
            wait = e.headers.get("Retry-After")
            time.sleep(min(30, float(wait)) if wait and wait.isdigit() else 3 * 2 ** attempt)


def tasks(cfg):
    sites = cfg.get("workday") or {}
    if isinstance(sites, list):
        sites = {e.split(".")[0]: e for e in sites}
    return [(f"workday:{e.split('.')[0]}", lambda n=n, e=e: fetch_site(e, n))
            for n, e in sites.items() if not n.startswith("_")]


def _posted(text: str | None) -> str | None:
    """« Posted Today », « Posted Yesterday », « Posted 3 Days Ago », « Posted 30+ Days Ago »."""
    t = (text or "").lower()
    now = datetime.now(timezone.utc)
    if "today" in t:
        days = 0
    elif "yesterday" in t:
        days = 1
    else:
        m = re.search(r"(\d+)\+?\s*day", t)
        if not m:
            return None
        days = int(m.group(1))
    return (now - timedelta(days=days)).replace(microsecond=0).isoformat()


def fetch_site(entry: str, company: str | None = None):
    tenant, wd, site = _parse(entry)
    base = _base(tenant, wd, site)
    seen = set()
    for q in QUERIES:
        for page in range(MAX_PAGES):
            data = _req(base + "/jobs", {"appliedFacets": {}, "limit": PAGE, "offset": page * PAGE, "searchText": q})
            posts = data.get("jobPostings") or []
            hits = 0
            for j in posts:
                path, title = j.get("externalPath"), j.get("title") or ""
                kind = " ".join(j.get("bulletFields") or [])
                if not path or not is_internship(title, "internship" if re.search(r"intern|trainee|stag", kind, re.I) else ""):
                    continue
                hits += 1
                if path in seen:
                    continue
                seen.add(path)
                loc = j.get("locationsText") or ""
                yield {
                    "ext_id": f"{tenant}.{wd}/{site}|{path}",
                    "company": company or tenant,
                    "title": title,
                    "url": f"https://{tenant}.{wd}.myworkdayjobs.com/{site}{path}",
                    "location": loc,
                    "country": None if re.search(r"\d+ locations", loc, re.I) else guess_country(loc),
                    "description": kind,
                    "posted_at": _posted(j.get("postedOn")),
                }
            if hits == 0 or len(posts) < PAGE:
                break


def fetch_details(job_id: str, quick: bool = False) -> dict:
    """Description, pays (code ISO) et lieu exacts d'une offre (id « workday:<tenant.wdN/site>|<path> »).
    `quick` : appel depuis l'interface (l'utilisateur attend) → une seule relance et délai court."""
    entry, path = job_id.split(":", 1)[1].split("|", 1)
    tenant, wd, site = _parse(entry)
    info = (_req(_base(tenant, wd, site) + path, tries=2, timeout=10) if quick
            else _req(_base(tenant, wd, site) + path)).get("jobPostingInfo") or {}
    req_loc = info.get("jobRequisitionLocation") or {}
    country = ((req_loc.get("country") or {}).get("alpha2Code") or "").upper() or \
        guess_country((info.get("country") or {}).get("descriptor"))
    locs = [info.get("location") or "", *(info.get("additionalLocations") or [])]
    return {
        "description": html_to_text(info.get("jobDescription")),
        "country": country or None,
        "location": " / ".join(x for x in dict.fromkeys(locs) if x),
    }
