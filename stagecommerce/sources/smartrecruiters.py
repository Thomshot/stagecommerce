"""SmartRecruiters Posting API (publique, sans clé). Pas de description dans la liste."""
from ..normalize import guess_country, html_to_text, is_internship
from .http import get_json


def tasks(cfg):
    return [(f"smartrecruiters:{c}", lambda c=c: fetch_company(c)) for c in cfg.get("smartrecruiters", [])]


def fetch_company(company: str):
    seen = set()
    for q in ("stage", "stagiaire", "intern", "internship"):
        offset = 0
        while offset < 500:
            data = get_json(f"https://api.smartrecruiters.com/v1/companies/{company}/postings",
                            {"q": q, "limit": 100, "offset": offset, "country": "fr"})
            content = data.get("content") or []
            for j in content:
                if j["id"] in seen or not is_internship(j.get("name", "")):
                    continue
                seen.add(j["id"])
                loc = j.get("location") or {}
                yield {
                    "ext_id": f"{company}|{j['id']}",
                    "company": (j.get("company") or {}).get("name") or company,
                    "title": j.get("name", ""),
                    "url": f"https://jobs.smartrecruiters.com/{company}/{j['id']}",
                    "location": ", ".join(x for x in [loc.get("city"), loc.get("region"), (loc.get("country") or "").upper()] if x),
                    "country": (loc.get("country") or "").upper() or None,
                    "remote": bool(loc.get("remote")),
                    "description": " ".join(filter(None, [(j.get("function") or {}).get("label"),
                                                          (j.get("industry") or {}).get("label")])),
                    "posted_at": j.get("releasedDate"),
                }
            offset += 100
            if len(content) < 100:
                break


def fetch_details(job_id: str) -> str:
    """Récupère la description complète d'une offre (appelé à la demande quand on ouvre l'offre)."""
    company, ext = job_id.split(":", 1)[1].split("|", 1) if "|" in job_id else (None, None)
    if not company:
        return ""
    d = get_json(f"https://api.smartrecruiters.com/v1/companies/{company}/postings/{ext}")
    secs = (d.get("jobAd") or {}).get("sections") or {}
    parts = [f"{(secs.get(k) or {}).get('title', '')}\n{html_to_text((secs.get(k) or {}).get('text'))}"
             for k in ("jobDescription", "qualifications", "additionalInformation", "companyDescription")]
    return "\n\n".join(p.strip() for p in parts if p.strip())
