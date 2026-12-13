"""Greenhouse Job Board API (publique, sans clé)."""
from ..normalize import guess_country, html_to_text, is_internship
from .http import get_json


def tasks(cfg):
    return [(f"greenhouse:{b}", lambda b=b: fetch_board(b)) for b in cfg.get("greenhouse", [])]


def fetch_board(board: str):
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", {"content": "true"})
    for j in data.get("jobs", []):
        if not is_internship(j.get("title", "")):
            continue
        offices = [o.get("location") or o.get("name") or "" for o in j.get("offices") or []]
        loc = (j.get("location") or {}).get("name") or ""
        locations = [x for x in [loc, *offices] if x]
        country = next((c for c in map(guess_country, locations) if c), None)
        yield {
            "ext_id": str(j["id"]),
            "company": j.get("company_name") or board,
            "title": j.get("title", ""),
            "url": j.get("absolute_url"),
            "location": " / ".join(dict.fromkeys(locations)),
            "country": country,
            "description": html_to_text(j.get("content")),
            "posted_at": j.get("first_published") or j.get("updated_at"),
        }
