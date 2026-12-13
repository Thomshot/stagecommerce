"""JSearch (OpenWeb Ninja / RapidAPI) : offres agrégées par Google for Jobs (LinkedIn, Indeed, Welcome to the
Jungle, HelloWork…). Optionnel : il faut une clé, en variable d'environnement (secret GitHub dans le dépôt) :
- OPENWEBNINJA_API_KEY : clé prise sur openwebninja.com ;
- JSEARCH_API_KEY : clé RapidAPI.

Le quota gratuit est petit (~200 requêtes / mois, partagé avec tes autres outils) : un passage au plus tous les
`min_hours_between_runs`, et un budget mensuel ; le compteur est gardé dans data/state.json.
"""
import os
import re
from datetime import datetime, timezone

from .http import get_json

URL = "https://jsearch.p.rapidapi.com/search"
HOST = "jsearch.p.rapidapi.com"
DIRECT_URL = "https://api.openwebninja.com/jsearch/search"


def tasks(cfg, state):
    c = cfg.get("jsearch") or {}
    direct, rapid = os.environ.get("OPENWEBNINJA_API_KEY"), os.environ.get("JSEARCH_API_KEY")
    if not (direct or rapid) or not c.get("enabled", True) or not c.get("searches"):
        return []
    if direct:
        url, headers = DIRECT_URL, {"x-api-key": direct}
    else:
        url, headers = URL, {"X-RapidAPI-Key": rapid, "X-RapidAPI-Host": HOST}
    u = state.setdefault("jsearch", {})
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    used = u.get("months", {}).get(month, 0)
    left = int(c.get("monthly_budget", 40)) - used
    last = u.get("last_run")
    if last:
        hours = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() / 3600
        if hours < float(c.get("min_hours_between_runs", 160)):
            return []  # pas encore l'heure : les offres JSearch précédentes sont conservées
    if left <= 0:
        return []
    return [("jsearch", lambda: fetch(c, url, headers, u, month, left))]


def fetch(c, url, headers, usage, month, left):
    seen = set()
    usage["last_run"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for query in c["searches"]:
        if left <= 0:
            return
        params = {"query": query, "page": 1, "num_pages": 1, "country": "fr",
                  "date_posted": c.get("date_posted", "week"), "employment_types": "INTERN"}
        data = get_json(url, params, timeout=40, headers=headers)
        usage.setdefault("months", {})[month] = usage.get("months", {}).get(month, 0) + 1
        left -= 1
        if (data.get("status") or "OK").upper() != "OK":
            raise RuntimeError(f"JSearch : {data.get('error') or data.get('status')}")
        for j in data.get("data") or []:
            jid, title = j.get("job_id"), j.get("job_title") or ""
            dup = "dup:" + re.sub(r"\W+", "", f"{j.get('employer_name')}|{title}".lower())
            if not jid or jid in seen or dup in seen:
                continue
            seen.update((jid, dup))
            yield _normalize(j, title)


def _normalize(j, title):
    loc = ", ".join(x for x in (j.get("job_city"), j.get("job_state"), j.get("job_country")) if x) \
        or (j.get("job_location") or "")
    publisher = j.get("job_publisher") or ""
    url = j.get("job_apply_link") or j.get("job_google_link")
    for opt in j.get("apply_options") or []:
        if opt.get("publisher") == publisher and opt.get("apply_link"):
            url = opt["apply_link"]
            break
    posted = j.get("job_posted_at_datetime_utc")
    if not posted and j.get("job_posted_at_timestamp"):
        posted = datetime.fromtimestamp(int(j["job_posted_at_timestamp"]), timezone.utc).isoformat()
    return {
        "ext_id": j["job_id"],
        "company": j.get("employer_name") or "",
        "title": title,
        "url": url,
        "location": loc,
        "remote": bool(j.get("job_is_remote")),
        "description": j.get("job_description") or "",
        "posted_at": posted,
        "via": publisher or None,
    }
