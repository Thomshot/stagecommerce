"""Récupération complète : sources → détails (avec cache) → analyse → filtres → docs/data/jobs.json.

Lancé chaque jour par GitHub Actions (et à la main : `python3 -m stagecommerce`). Le site (docs/) est statique :
il ne fait que lire jobs.json.
"""
from __future__ import annotations

import json
import re
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from pathlib import Path

from . import normalize as nz
from .sources import ALL

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.json"
JOBS = ROOT / "docs" / "data" / "jobs.json"
META = ROOT / "docs" / "data" / "meta.json"
CACHE = ROOT / "data" / "cache.json"
STATE = ROOT / "data" / "state.json"
DESC_LEN = 1500        # description gardée dans jobs.json (affichée dans l'aperçu)
CACHE_DESC_LEN = 8000  # description gardée en cache (analyse durée / dates)
GONE_RECHECK_DAYS = 7  # annonce en 404 : nouvel essai au bout de 7 jours


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path: Path, data, one_per_line=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if one_per_line and isinstance(data, dict):
        # une entrée par ligne : diffs git lisibles et petits d'un jour à l'autre
        body = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
                          for k, v in sorted(data.items()))
        text = "{\n" + body + "\n}\n"
    elif one_per_line:
        text = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in data) + "\n]\n"
    else:
        text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    path.write_text(text, encoding="utf-8")


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- étapes

def collect(cfg: dict, state: dict, only: list[str] | None):
    """Lance toutes les sources en parallèle. Renvoie (lignes brutes par source, erreurs par tâche)."""
    tasks = []
    for name, mod in ALL.items():
        if only and name not in only:
            continue
        ts = mod.tasks(cfg, state) if name == "jsearch" else mod.tasks(cfg)
        tasks += [(name, key, fn) for key, fn in ts]
    rows, errors = [], {}

    def run(name, key, fn):
        t0 = time.time()
        out = []
        try:
            for raw in fn():
                raw["source"] = name
                raw["id"] = f"{name}:{raw['ext_id']}"
                raw["task"] = key
                out.append(raw)
            return name, key, out, None, time.time() - t0
        except Exception as e:  # une source qui plante ne bloque pas les autres
            return name, key, out, f"{type(e).__name__}: {e}", time.time() - t0

    with ThreadPoolExecutor(max_workers=10) as pool:
        futs = [pool.submit(run, *t) for t in tasks]
        for f in as_completed(futs):
            name, key, out, err, dt = f.result()
            log(f"  {key:<40} {len(out):>5} offres  {dt:5.1f} s" + (f"  ERREUR {err}" if err else ""))
            if err:
                errors[key] = err
            rows += out
    return rows, errors, {k for _, k, _ in tasks}


def _needs_details(r: dict) -> bool:
    if r["source"] == "unjeune":
        return True
    if r.get("description") and len(r["description"]) >= 300 and nz.idf_department(r.get("location")):
        return False
    # lieu inconnu ou multiple (« 3 Locations ») / description absente : on regarde le détail,
    # sauf si le lieu est clairement hors de France
    return r.get("country") in (None, "FR")


def fill_details(rows: list[dict], cache: dict, cfg: dict):
    todo = []
    for r in rows:
        mod = ALL[r["source"]]
        if not hasattr(mod, "fetch_details") or not _needs_details(r):
            continue
        got = cache.get(r["id"])
        if got and got.get("gone") and (date.today() - date.fromisoformat(got["fetched"])).days >= GONE_RECHECK_DAYS:
            got = None  # annonce disparue : on revérifie de temps en temps
        if got:
            _apply(r, got)
        else:
            todo.append(r)
    caps = cfg.get("max_details_per_run", {})
    by_src: dict[str, list] = {}
    for r in todo:
        by_src.setdefault(r["source"], []).append(r)
    allowed = []
    for src, lst in by_src.items():
        cap = caps.get(src, getattr(ALL[src], "MAX_DETAILS_PER_RUN", None))
        allowed += lst if cap is None else lst[:cap]
    log(f"  détails à télécharger : {len(allowed)} (sur {len(todo)} manquants)")

    def load(r):
        try:
            got = ALL[r["source"]].fetch_details(r["id"])
        except Exception:
            return  # nouvel essai au prochain passage
        if isinstance(got, str):
            got = {"description": got}
        got["description"] = (got.get("description") or "")[:CACHE_DESC_LEN]
        got["fetched"] = date.today().isoformat()
        cache[r["id"]] = got
        _apply(r, got)

    with ThreadPoolExecutor(max_workers=int(cfg.get("detail_workers", 4))) as pool:
        list(pool.map(load, allowed))


def _apply(r: dict, got: dict):
    if got.get("gone"):
        r["gone"] = True
    for k in ("description", "location", "postal_code", "apply_url", "start_hint"):
        if got.get(k):
            r[k] = got[k]
    if got.get("country"):
        r["country"] = got["country"]


def _duration_from_hint(hint: str | None):
    m = re.fullmatch(r"\s*(\d+)\s*mois\s*", hint or "")
    if m:
        return float(m.group(1)), float(m.group(1))
    if hint and ">" in hint:
        return 7.0, 12.0
    return None, None


def analyse(r: dict, today: date) -> dict | None:
    """Ligne brute → offre affichable, ou None si hors critères (pas un stage, hors IDF, hors commerce)."""
    title, desc = (r.get("title") or "").strip(), r.get("description") or ""
    if not title or r.get("gone") or nz.is_excluded_contract(title):
        return None
    if r["source"] != "unjeune" and not nz.is_internship(title, desc[:200] if r["source"] == "jsearch" else ""):
        return None
    loc = r.get("location") or ""
    dept = nz.idf_department(loc, r.get("postal_code"))
    if r.get("country") and r["country"] != "FR" and not dept:
        return None
    if not dept:
        if r["source"] == "unjeune":
            dept = "IDF"  # la recherche est déjà filtrée sur l'Île-de-France
        elif nz.is_france_remote(loc) or (r.get("remote") and r.get("country") == "FR"):
            dept = "remote"
        else:
            return None
    domain = nz.classify_domain(title, desc, r.get("domain_hints"))
    if domain is None:
        return None
    dmin, dmax = nz.extract_duration(title, desc)
    if dmin is None:
        dmin, dmax = _duration_from_hint(r.get("duration_hint"))
    # date de début : celle de l'annonce, sinon celle fournie par la source si elle est à venir
    start = nz.extract_start(title, desc, today)
    hint = str(r.get("start_hint") or "")[:7]
    if not start and re.fullmatch(r"20\d\d-\d\d", hint) and hint >= today.strftime("%Y-%m"):
        start = hint
    return {
        "id": r["id"],
        "source": r["source"],
        "task": r["task"],
        "via": r.get("via"),
        "company": (r.get("company") or "").strip(),
        "title": title,
        "url": r.get("url"),
        "apply_url": r.get("apply_url"),
        "location": loc,
        "dept": dept,
        "domain": domain,
        "dur": [dmin, dmax] if dmin is not None else None,
        "summer": nz.is_summer(title, desc),
        "start": start,
        "stale": nz.is_stale(title, desc, today),
        "tags": nz.tags(title, desc),
        "posted": (r.get("posted_at") or "")[:10] or None,
        "desc": desc[:DESC_LEN],
    }


def _dedupe(jobs: list[dict]) -> list[dict]:
    """Même offre publiée deux fois (HelloWork en double, Jobteaser + site carrière…) : on garde la première."""
    seen, out = set(), []
    for j in jobs:
        k = re.sub(r"\W+", "", nz.fold(f"{j['company']}|{j['title']}|{j['dept']}"))
        if k in seen:
            continue
        seen.add(k)
        out.append(j)
    return out


# --------------------------------------------------------------------------- point d'entrée

def run(only: list[str] | None = None) -> int:
    t0 = time.time()
    today = date.today()
    cfg = _load(CONFIG, {})
    state = _load(STATE, {})
    cache = _load(CACHE, {})
    prev = {j["id"]: j for j in _load(JOBS, [])}
    log("Récupération des offres…")
    rows, errors, keys = collect(cfg.get("sources", {}), state, only)
    fill_details(rows, cache, cfg)

    jobs = [j for j in (analyse(r, today) for r in rows) if j]
    for j in jobs:
        old = prev.get(j["id"])
        j["first_seen"] = old.get("first_seen") if old else today.isoformat()

    # tâche en erreur ou non relancée (JSearch entre deux passages, --only) : on garde ses offres précédentes
    fresh_ids = {j["id"] for j in jobs}
    kept = 0
    for jid, j in prev.items():
        if jid not in fresh_ids and (j.get("task") in errors or j.get("task") not in keys):
            jobs.append(j)
            kept += 1

    jobs = _dedupe(sorted(jobs, key=lambda j: (j["first_seen"], j["id"]), reverse=True))
    live = {j["id"] for j in jobs} | {r["id"] for r in rows}
    cache = {k: v for k, v in cache.items() if k in live}

    _write(JOBS, jobs, one_per_line=True)
    _write(CACHE, cache, one_per_line=True)
    _write(STATE, state)
    counts: dict[str, int] = {}
    for j in jobs:
        counts[j["source"]] = counts.get(j["source"], 0) + 1
    _write(META, {"updated_at": now_iso(), "total": len(jobs), "by_source": counts,
                  "raw": len(rows), "errors": errors, "kept_from_previous": kept,
                  "duration_s": round(time.time() - t0)})
    gone = sum(1 for r in rows if r.get("gone"))
    log(f"  annonces retirées (404) écartées : {gone}")
    log(f"Terminé : {len(jobs)} offres retenues sur {len(rows)} récupérées, {len(errors)} erreur(s), "
        f"{round(time.time() - t0)} s")
    return 0


def main(argv: list[str]) -> int:
    only = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1:]
    try:
        return run(only)
    except Exception:
        traceback.print_exc()
        return 1
