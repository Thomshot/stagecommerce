"""Chaque source expose `tasks(cfg)` → [(clé, fonction qui produit des dicts bruts)].

Dict brut : ext_id, company, title, url, location, country (ISO2 ou None), remote, description, posted_at,
et en option via (site d'origine), domain_hints, duration_hint, start_hint, postal_code.
"""
from . import ashby, greenhouse, jsearch, lever, smartrecruiters, unjeune, workday

ALL = {
    "unjeune": unjeune,
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
    "workday": workday,
    "jsearch": jsearch,
}
