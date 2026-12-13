# StageCommerce 💼

Moteur de recherche **perso** de **stages d'école de commerce de 2 à 3 mois en Île-de-France** : marketing, finance,
commercial, communication, RH, achats, conseil…

### 👉 [Ouvrir le site](https://thomshot.github.io/stagecommerce/) · [Guide d'utilisation (PDF)](https://thomshot.github.io/stagecommerce/Guide-StageCommerce.pdf)

Les offres sont récupérées automatiquement chaque matin depuis plusieurs sources, puis analysées et filtrées.
Le site est statique et hébergé sur GitHub Pages : il n'y a rien à installer.
L'appli **ne postule jamais** : elle rassemble les offres et renvoie vers l'annonce d'origine.

---

## Fonctionnalités

| | |
|---|---|
| 📍 **Île-de-France uniquement** | département déduit du code postal ou de la ville (Paris, La Défense, Boulogne, Saint-Ouen, Massy, Marne-la-Vallée…), et télétravail France à part |
| 🎓 **Domaines école de commerce** | marketing, communication / événementiel, commercial / vente, finance / audit / contrôle de gestion, conseil, RH, achats / supply chain, projet / ops, data / études, juridique. Les postes techniques (développeur, ingénieur, santé, BTP…) sont écartés, sauf « ingénieur commercial / d'affaires » |
| ⏱ **Durée en mois** | lue dans l'annonce (« 2 à 3 mois », « 8 semaines », « juillet-août »…) et comparée à une fourchette réglable (2–3 mois par défaut). Les stages d'été sont signalés ☀ |
| ▶ **Date de début, niveau** | « à partir de janvier 2027 », bac+2/3 ou bac+4/5, fin d'études, césure, anglais |
| ⚠ **Annonces périmées et retirées** | les annonces qui ne citent que des dates passées sont masquées par défaut, et celles retirées des sites (404) sont écartées |
| 🚫 **Exclus** | alternance / apprentissage, CDI / CDD, VIE, stages de 3e |
| ★ **Suivi** | favoris, offres masquées, offres vues, notes perso, nouveautés depuis la dernière visite |
| ✓ **Candidatures** | bouton « J'ai postulé », onglet dédié (les offres retirées ensuite y restent), **export CSV** pour Excel |

Le détail de l'interface est expliqué dans le **[guide d'utilisation (PDF, 10 pages)](https://thomshot.github.io/stagecommerce/Guide-StageCommerce.pdf)**, aussi accessible depuis le bas de page du site.

> ⚠️ Les stages de 2–3 mois sont rares dans les annonces : en Île-de-France, la grande majorité demande 6 mois.
> Les offres « durée non précisée » et les stages de vente l'été sont les meilleures pistes.
> Toutes les détections sont des heuristiques (expressions régulières, sans IA) : vérifie toujours l'annonce.

## Sources

Toutes sont gratuites et publiques.

| Source | Contenu |
|---|---|
| **[1jeune1solution.gouv.fr](https://www.1jeune1solution.gouv.fr/stages)** | site public de l'État : stages en Île-de-France agrégés depuis **Jobteaser, HelloWork, stage.fr** et des dépôts directs d'entreprises |
| SmartRecruiters | SMCP, Forvis Mazars, Sia Partners, Roland Berger, Accor, Ubisoft, Devoteam, Sisley, Salomon… |
| Workday | Chanel, Pernod Ricard, Mars, PwC, Sanofi, Kering, Diageo |
| Greenhouse / Lever / Ashby | startups françaises : Alan, Qonto, Doctolib, Back Market, Pennylane, Mirakl, Swile, Malt, Voodoo… |
| JSearch *(optionnel)* | LinkedIn, Indeed, Welcome to the Jungle… via Google for Jobs. Nécessite une clé, voir plus bas |

## Fonctionnement

```
GitHub Actions (chaque jour à 4 h 30 UTC, ou « Run workflow »)
  └─ python -m stagecommerce
       1. récupère les offres de chaque source (en parallèle)
       2. télécharge le détail des nouvelles annonces (cache : data/cache.json)
       3. analyse : stage ? Île-de-France ? domaine ? durée ? début ? périmée ?
       4. écrit docs/data/jobs.json + docs/data/meta.json, commit et push
GitHub Pages (branche main, dossier /docs)
  └─ site statique HTML/CSS/JS qui lit jobs.json
       └─ favoris, candidatures, notes… dans le localStorage du navigateur
```

- Une source en erreur ne bloque pas les autres, et ses offres précédentes sont conservées.
- Une annonce 1jeune1solution en 404 est mémorisée comme retirée et revérifiée au bout de 7 jours.
- Python ≥ 3.10, **aucune dépendance**.

## Configuration

Tout se règle dans **`config.json`**. Après modification, fais un commit + push : le passage suivant en tient compte.

**Ajouter une entreprise** : ajoute l'identifiant lu dans l'URL de sa page carrières.

| ATS | URL de la page carrières | Entrée dans `sources` |
|---|---|---|
| Greenhouse | `boards.greenhouse.io/<id>` | `"greenhouse": [..., "<id>"]` |
| Lever | `jobs.lever.co/<id>` | `"lever": [..., "<id>"]` |
| Ashby | `jobs.ashbyhq.com/<id>` | `"ashby": [..., "<id>"]` |
| SmartRecruiters | `jobs.smartrecruiters.com/<id>` | `"smartrecruiters": [..., "<id>"]` |
| Workday | `https://<tenant>.wdN.myworkdayjobs.com/<site>` | `"workday": { "Nom": "<tenant>.wdN/<site>" }` |

**Activer JSearch** (LinkedIn, Indeed, WTTJ…) : dans le dépôt, va dans *Settings → Secrets and variables → Actions →
New repository secret* et crée le secret `OPENWEBNINJA_API_KEY` (clé [OpenWeb Ninja](https://app.openwebninja.com))
ou `JSEARCH_API_KEY` (clé RapidAPI). Le quota gratuit (~200 requêtes / mois) est partagé avec tes autres outils.
StageCommerce fait au plus 5 recherches par semaine, avec un budget de 30 par mois (`sources.jsearch` dans
`config.json`).

**Changer l'heure de mise à jour** : `cron` dans `.github/workflows/fetch.yml` (heure UTC).

## En local

```bash
python3 -m stagecommerce                     # récupère toutes les sources (~5 min, ~15 min la 1re fois)
python3 -m stagecommerce --only unjeune lever  # seulement certaines sources
python3 -m http.server -d docs 8000          # le site sur http://localhost:8000
python3 -m unittest discover -s tests        # tests
```

## Structure

```
stagecommerce/
  sources/        un module par source (unjeune = 1jeune1solution, greenhouse, lever, ashby,
                  smartrecruiters, workday, jsearch)
  normalize.py    détection stage / Île-de-France / domaine / durée / début / périmée / niveau
  pipeline.py     récupération → détails → analyse → docs/data/jobs.json
docs/             site (index.html, app.js, style.css), Guide-StageCommerce.pdf, data/jobs.json, data/meta.json
data/             cache des descriptions, état (quota JSearch)
config.json       sources, entreprises, recherches
tests/            tests unitaires des heuristiques
.github/workflows/fetch.yml   mise à jour quotidienne
guide/            sources du guide PDF (guide.html + captures dans img/)
```

### Regénérer le guide PDF

Après avoir modifié `guide/guide.html` ou ses captures :

```bash
google-chrome --headless --no-pdf-header-footer \
  --print-to-pdf=docs/Guide-StageCommerce.pdf "file://$PWD/guide/guide.html"
```
