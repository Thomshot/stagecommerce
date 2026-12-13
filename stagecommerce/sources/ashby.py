"""Ashby Job Board API (publique, sans clé)."""
from ..normalize import guess_country, is_internship
from .http import get_json


def tasks(cfg):
    return [(f"ashby:{o}", lambda o=o: fetch_org(o)) for o in cfg.get("ashby", [])]


def _addr_country(a):
    pa = (a or {}).get("postalAddress") or {}
    return guess_country(pa.get("addressCountry")) or guess_country(pa.get("addressLocality"))


def fetch_org(org: str):
    data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{org}")
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        if not is_internship(j.get("title", ""), j.get("employmentType") or ""):
            continue
        locs = [j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        country = _addr_country(j.get("address")) or next((c for c in map(guess_country, locs) if c), None)
        yield {
            "ext_id": j["id"],
            "company": org,
            "title": j.get("title", ""),
            "url": j.get("jobUrl"),
            "location": " / ".join(x for x in dict.fromkeys(locs) if x),
            "country": country,
            "remote": bool(j.get("isRemote")) and j.get("workplaceType") == "Remote",
            "description": j.get("descriptionPlain") or "",
            "posted_at": j.get("publishedAt"),
        }
