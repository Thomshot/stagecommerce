"""Lever Postings API (publique, sans clé)."""
from datetime import datetime, timezone

from ..normalize import guess_country, html_to_text, is_internship
from .http import get_json


def tasks(cfg):
    return [(f"lever:{c}", lambda c=c: fetch_company(c)) for c in cfg.get("lever", [])]


def fetch_company(company: str):
    for j in get_json(f"https://api.lever.co/v0/postings/{company}", {"mode": "json"}):
        cats = j.get("categories") or {}
        title = j.get("text", "")
        if not is_internship(title, cats.get("commitment") or ""):
            continue
        loc = cats.get("location") or ", ".join(cats.get("allLocations") or [])
        desc = "\n".join(filter(None, [j.get("descriptionPlain"),
                                       *[f"{l.get('text')}\n{l.get('content')}" for l in j.get("lists") or []],
                                       j.get("additionalPlain")]))
        created = j.get("createdAt")
        yield {
            "ext_id": j["id"],
            "company": company,
            "title": title,
            "url": j.get("hostedUrl"),
            "location": loc,
            "country": (j.get("country") or "").upper() or guess_country(loc),
            "remote": (j.get("workplaceType") == "remote"),
            "description": html_to_text(desc),
            "posted_at": datetime.fromtimestamp(created / 1000, timezone.utc).isoformat() if created else None,
        }
