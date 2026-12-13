# StageCommerce 💼

Outil **perso** pour trouver un **stage d'école de commerce de 2 à 3 mois en Île-de-France** (marketing, finance,
commercial, communication, RH, achats, conseil…), dans le même esprit que StageFinder.

**Site : <https://thomshot.github.io/stagecommerce/>**, mis à jour automatiquement chaque matin par GitHub Actions.
Rien à installer : le site est statique et lit `docs/data/jobs.json`.

L'appli **ne postule jamais** : elle rassemble les offres, les analyse et renvoie vers l'annonce d'origine.

## Ce qu'elle fait

| | |
|---|---|
| 📍 **Île-de-France uniquement** | département déduit du code postal ou de la ville (Paris, La Défense, Boulogne, Saint-Ouen, Massy, Marne-la-Vallée…). Le télétravail France est gardé à part. |
| 🎓 **Domaines école de commerce** | marketing, communication / événementiel, commercial / vente, finance / audit / contrôle de gestion, conseil, RH, achats / supply chain, projet / ops, data / études, juridique. Les offres techniques (développeur, ingénieur, santé, BTP…) sont écartées, sauf « ingénieur commercial / d'affaires ». |
| ⏱ **Durée en mois** | lue dans l'annonce (« stage de 2 à 3 mois », « 8 semaines », « juillet-août »…) et comparée à la fenêtre choisie (2–3 mois par défaut, réglable dans le site). Les stages d'été sont signalés ☀. |
| ▶ **Date de début** | « à partir de janvier 2027 », « début : mars »… |
| ⚠ **Annonces périmées** | une annonce qui ne cite que des dates passées (« à pourvoir en mars 2025 ») est masquée par défaut. |
| 🚫 **Exclus** | alternance, apprentissage, CDI / CDD, VIE, stages de 3e. |

> ⚠️ Les stages de 2–3 mois sont rares dans les annonces : en Île-de-France la grande majorité demande 6 mois
> (fin d'études, césure). Garde **« Durée non précisée »** coché : beaucoup d'entreprises acceptent un stage court
> si on le demande, et les **stages en boutique / vente** (luxe, mode, été) sont souvent de 2 mois.
> Les détections sont heuristiques : vérifie toujours l'annonce.

## Sources (gratuites, sans IA)

| Source | Contenu |
|---|---|
| **1jeune1solution.gouv.fr** | site public de l'État, ~3 000 stages en Île-de-France agrégés depuis **Jobteaser, HelloWork, stage.fr** et des dépôts directs d'entreprises |
| SmartRecruiters | SMCP, Mazars (Forvis Mazars), Sia Partners, Roland Berger, Accor, Ubisoft, Devoteam, Sisley, Salomon… |
| Workday | **Chanel** (stages vente été), Pernod Ricard, Mars, PwC, Sanofi, Kering, Diageo |
| Greenhouse / Lever / Ashby | startups françaises : Alan, Qonto, Doctolib, Back Market, Pennylane, Mirakl, Swile, Malt, Voodoo… |
| JSearch (optionnel) | LinkedIn, Indeed, Welcome to the Jungle… via Google for Jobs. Nécessite une clé (voir plus bas) |

### Ajouter des entreprises

Dans `config.json` → `sources.greenhouse | lever | ashby | smartrecruiters | workday`, ajoute l'identifiant lu dans
l'URL de la page carrières : `boards.greenhouse.io/<id>`, `jobs.lever.co/<id>`, `jobs.ashbyhq.com/<id>`,
`jobs.smartrecruiters.com/<id>`, et pour Workday `"Nom": "tenant.wdN/site"` depuis
`https://tenant.wdN.myworkdayjobs.com/site`. Commit + push : le prochain passage les prend en compte.

### Activer JSearch (LinkedIn, Indeed, WTTJ…) — optionnel

Dans le dépôt GitHub : **Settings → Secrets and variables → Actions → New repository secret**, nom
`OPENWEBNINJA_API_KEY` (ou `JSEARCH_API_KEY` pour une clé RapidAPI). Le quota gratuit (~200 requêtes / mois) est
partagé avec StageFinder : StageCommerce n'en consomme qu'environ 5 par semaine (réglable dans `config.json` →
`sources.jsearch`).

## Mise à jour

- **Automatique** : tous les jours vers 5 h 30 (workflow `.github/workflows/fetch.yml`). Le premier passage prend
  ~15 min (il lit chaque annonce 1jeune1solution une fois), les suivants quelques minutes (cache dans `data/cache.json`).
- **À la main** : bouton **↻ Mettre à jour** du site → **Run workflow** sur GitHub, ou en local :

```bash
python3 -m stagecommerce                    # toutes les sources (Python ≥ 3.10, aucune dépendance)
python3 -m stagecommerce --only unjeune     # une seule source
python3 -m http.server -d docs 8000         # voir le site en local → http://localhost:8000
python3 -m unittest discover -s tests       # tests
```

## Le site

Filtres : recherche texte · durée (compatible / non précisée / trop longue, fenêtre réglable, été seulement) ·
domaine · département · source · masquer les annonces périmées, déjà vues, « fin d'études / césure » · nouvelles
depuis ta dernière visite. Tri « Varier les entreprises » (durée compatible d'abord, une offre par entreprise à tour
de rôle) ou par date / durée / entreprise.

Bouton **✓ J'ai postulé** sur chaque offre : l'onglet **Candidatures** liste les offres auxquelles tu as postulé
(avec la date), même si l'annonce est retirée ensuite, et **⬇ Exporter en CSV** les télécharge (date, entreprise,
intitulé, lieu, durée, début, domaine, liens, note ; séparateur « ; », s'ouvre directement dans Excel).

Candidatures, favoris ★, offres masquées, offres vues et notes perso sont gardés **dans le navigateur** (localStorage) : ils ne
suivent pas d'un appareil à l'autre.

## Structure

```
stagecommerce/
  sources/      un module par source
  normalize.py  détection Île-de-France / domaine / durée / dates
  pipeline.py   récupération → analyse → docs/data/jobs.json
docs/           site statique (GitHub Pages)
data/           cache des descriptions et état (quota JSearch)
config.json     entreprises suivies, recherches
tests/
```
