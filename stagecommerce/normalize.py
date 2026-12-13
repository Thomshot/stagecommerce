"""Analyse des offres : stage ou non, Île-de-France, domaine « école de commerce », durée en mois, date de début,
annonce périmée, niveau. Uniquement des heuristiques (expressions régulières), aucune IA."""
from __future__ import annotations

import html
import re
import unicodedata
from datetime import date
from html.parser import HTMLParser

# --------------------------------------------------------------------------- texte


class _Stripper(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "tr", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(raw: str | None) -> str:
    if not raw:
        return ""
    raw = html.unescape(raw) if "&lt;" in raw else raw
    s = _Stripper()
    s.feed(raw)
    text = "".join(s.parts)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def fold(s: str | None) -> str:
    """minuscules sans accents : « Île-de-France » → « ile-de-france »."""
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


# --------------------------------------------------------------------------- stage ?

_INTERN_RE = re.compile(r"\b(stages?|stagiaires?|intern|interns|internships?|trainee)\b", re.I)
_NOT_INTERN_RE = re.compile(
    r"\b(early|late|growth|seed|multi)[- ]stage\b|\bstage manager\b|\binternal\b|\bstage ?gate\b", re.I)
# contrats qui ne sont pas un stage, collégiens / lycéens
_EXCLUDE_RE = re.compile(
    r"\b(alternance|alternant|alternante|apprenti|apprentie|apprentissage|apprenticeship|apprentices?|aprenticeship|contrat pro\w*|work[- ]?study|"
    r"cdi|cdd|v\.?i\.?e\.?|volontariat|stage de (?:3|troisi|seconde|2nde|observation)\w*|3[eè]me|"
    r"stage d'observation|job [ée]tudiant|freelance)\b", re.I)


def is_internship(title: str, extra: str = "") -> bool:
    t = _NOT_INTERN_RE.sub(" ", f"{title} {extra}")
    return bool(_INTERN_RE.search(t))


def is_excluded_contract(title: str) -> bool:
    """« Alternance – Chargé de marketing » ou « CDI » dans le titre : pas un stage.
    « Stage ou alternance » reste un stage."""
    if not _EXCLUDE_RE.search(title):
        return False
    t = fold(title)
    if re.search(r"stage de (3|troisi|seconde|2nde|observation)|stage d'observation|\b3eme\b", t):
        return True
    return not re.search(r"\b(stage|stagiaire|intern|internship)\b", t)


# --------------------------------------------------------------------------- Île-de-France

DEPARTMENTS = {
    "75": "Paris", "77": "Seine-et-Marne", "78": "Yvelines", "91": "Essonne", "92": "Hauts-de-Seine",
    "93": "Seine-Saint-Denis", "94": "Val-de-Marne", "95": "Val-d'Oise",
}
# communes fréquentes dans les annonces (sans accents, minuscules) → département
_CITIES = {
    "75": "paris",
    "92": "la defense|puteaux|courbevoie|nanterre|boulogne|issy|levallois|neuilly|clichy|rueil|suresnes|"
          "colombes|asnieres|gennevilliers|montrouge|malakoff|clamart|meudon|sevres|saint-cloud|chatillon|"
          "vanves|bagneux|antony|chatenay|le plessis-robinson|sceaux|bourg-la-reine|fontenay-aux-roses|"
          "villeneuve-la-garenne|bois-colombes|la garenne-colombes|garches|vaucresson|marnes|chaville|"
          "ville-d'avray|hauts-de-seine",
    "93": "saint-denis|saint-ouen|aubervilliers|montreuil|pantin|bobigny|noisy-le-grand|la plaine|"
          "le bourget|bagnolet|les lilas|romainville|rosny|drancy|aulnay|bondy|livry|le blanc-mesnil|"
          "villepinte|tremblay|epinay-sur-seine|stains|la courneuve|seine-saint-denis|noisy-le-sec|"
          "montfermeil|clichy-sous-bois|gagny|neuilly-plaisance|neuilly-sur-marne|le raincy|villemomble",
    "94": "ivry|vitry|creteil|vincennes|saint-mande|charenton|maisons-alfort|nogent-sur-marne|"
          "fontenay-sous-bois|rungis|orly|villejuif|le kremlin|gentilly|arcueil|cachan|l'hay|chevilly|"
          "thiais|choisy|joinville|saint-maur|champigny|le perreux|bry-sur-marne|alfortville|"
          "villeneuve-saint-georges|val-de-marne|chennevieres|sucy|boissy-saint-leger|bonneuil|limeil",
    "78": "versailles|velizy|guyancourt|saint-quentin-en-yvelines|montigny-le-bretonneux|"
          "saint-germain-en-laye|poissy|le chesnay|plaisir|trappes|elancourt|rambouillet|mantes|"
          "les mureaux|chatou|le vesinet|croissy|sartrouville|houilles|maisons-laffitte|le pecq|"
          "louveciennes|bougival|marly|buc|jouy-en-josas|yvelines|carrieres|conflans|aubergenville|"
          "voisins-le-bretonneux|magny-les-hameaux|bois-d'arcy|fontenay-le-fleury|saint-cyr",
    "91": "evry|courcouronnes|massy|saclay|palaiseau|orsay|gif-sur-yvette|les ulis|courtaboeuf|"
          "corbeil|savigny-sur-orge|juvisy|athis|brunoy|draveil|ris-orangis|lisses|wissous|"
          "chilly-mazarin|longjumeau|morangis|sainte-genevieve|bretigny|arpajon|etampes|essonne|"
          "villebon|igny|bievres|verrieres|saint-michel-sur-orge|grigny|viry|fleury-merogis|"
          "mennecy|vert-le-grand|marcoussis|montlhery|linas|villejust|nozay|bondoufle",
    "77": "marne-la-vallee|chessy|serris|bussy|torcy|noisiel|champs-sur-marne|lognes|meaux|melun|"
          "fontainebleau|chelles|pontault|roissy-en-brie|lagny|savigny-le-temple|moissy|lieusaint|"
          "senart|combs-la-ville|dammarie|provins|montereau|nemours|coulommiers|mitry|claye|"
          "seine-et-marne|val d'europe|val-d'europe|magny-le-hongre|bailly-romainvilliers|ozoir|"
          "tournan|brie-comte-robert|vaires|emerainville|croissy-beaubourg|collegien|ferrieres",
    "95": "saint-ouen-l.aumone|cergy|pontoise|roissy|charles de gaulle|cdg|argenteuil|sarcelles|garges|gonesse|"
          "franconville|ermont|eaubonne|montmorency|enghien|saint-gratien|sannois|herblay|taverny|"
          "saint-ouen-l'aumone|osny|eragny|jouy-le-moutier|vaureal|goussainville|louvres|"
          "val-d'oise|val d'oise|bezons|cormeilles|deuil|soisy|domont|beauchamp|villiers-le-bel",
}
_CITY_RE = {d: re.compile(r"(?<![\w-])(?:" + pat + r")(?![\w])") for d, pat in _CITIES.items()}
_CP_RE = re.compile(r"(?<!\d)(75|77|78|91|92|93|94|95)(\d{3})(?!\d)")
_DEPT_RE = re.compile(r"\((75|77|78|91|92|93|94|95)\)|\b(75|77|78|91|92|93|94|95)\s*-\s*[a-z]", re.I)
_IDF_RE = re.compile(r"ile[- ]de[- ]france|\bidf\b|grand paris|region parisienne|paris region|greater paris")
# autres villes nommées Paris ou homonymes à écarter
_NOT_PARIS_RE = re.compile(r"paris,?\s*(tx|texas|tn|tennessee|ky|kentucky|ontario|on\b|il\b|illinois|ar\b|me\b)")
_FOREIGN_RE = re.compile(
    r"\b(london|united kingdom|uk|germany|deutschland|berlin|munich|spain|madrid|barcelona|italy|milan|"
    r"belgium|belgique|bruxelles|brussels|luxembourg|suisse|switzerland|geneve|zurich|netherlands|amsterdam|"
    r"usa|united states|new york|canada|singapore|dubai|hong kong|shanghai|tokyo|lisbon|lisbonne|dublin|"
    r"monaco|maroc|casablanca|tunis)\b")


def idf_department(location: str | None, postal_code: str | None = None) -> str | None:
    """Code du département d'Île-de-France (« 75 », « 92 »…), « IDF » si la région seule est citée,
    None si le lieu n'est pas en Île-de-France (ou inconnu)."""
    cp = (postal_code or "").strip()
    if len(cp) == 5 and cp[:2] in DEPARTMENTS:
        return cp[:2]
    loc = fold(location)
    if not loc or _NOT_PARIS_RE.search(loc):
        return None
    m = _CP_RE.search(loc)
    if m:
        return m.group(1)
    m = _DEPT_RE.search(loc)
    if m:
        return m.group(1) or m.group(2)
    # premier lieu cité gagne (« Paris / London » → Paris)
    best = None
    for d, rx in _CITY_RE.items():
        m = rx.search(loc)
        if m and (best is None or (m.start(), -len(m.group())) < (best[1], -best[2])):
            best = (d, m.start(), len(m.group()))
    if best:
        return best[0]
    if _IDF_RE.search(loc):
        return "IDF"
    return None


def is_france_remote(location: str | None) -> bool:
    loc = fold(location)
    return bool(re.search(r"\b(remote|teletravail|full remote|a distance)\b", loc)) and \
        bool(re.search(r"\bfrance\b|\bfr\b", loc)) and not _FOREIGN_RE.search(loc)


# --------------------------------------------------------------------------- domaine

DOMAINS = {
    "marketing": "Marketing",
    "communication": "Communication / événementiel",
    "commercial": "Commercial / vente / business dev",
    "finance": "Finance / audit / contrôle de gestion",
    "conseil": "Conseil / stratégie",
    "rh": "Ressources humaines",
    "achats": "Achats / supply chain",
    "projet": "Gestion de projet / produit / ops",
    "data": "Data / études / BI",
    "juridique": "Juridique",
    "autre": "Autre / non classé",
}

# Ordre important : le premier qui matche le titre l'emporte.
_DOMAIN_TITLE = [
    ("projet", r"\b(bras droit|chief of staff|founder'?s? associate|general secretary|secretariat general|"
               r"assistant\w* (?:du|de la|of the) (?:ceo|direction|president\w*|dg)|office manag\w*)\b"),
    ("rh", r"\b(rh|ressources humaines|human resources|hr|recrutement|recruit\w*|talent\w*|paie|payroll|"
           r"charge de recrutement|marque employeur|employer brand\w*|campus|sirh|onboarding rh)\b"),
    ("juridique", r"\b(juriste|juridique|legal|droit (?:social|des affaires|fiscal|public|prive|du travail|des societes|"
                  r"de la|bancaire|immobilier|penal|commercial)|compliance|conformite|avocat|paralegal|fiscal\w*|tax)\b"),
    ("finance", r"\b(finance\w*|financier|financiere|audit\w*|auditeur|controle de gestion|controleur|"
                r"controlling|comptab\w*|accounting|accountant|tresorerie|treasury|m&a|fusions|"
                r"corporate finance|private equity|capital[- ]investissement|investissement|investment|"
                r"banque|banking|asset management|gestion d'actifs|wealth|patrimoin\w*|credit|risques?|"
                r"risk|actuari\w*|assurance|insurance|fp&a|transaction services|valuation|"
                r"cash|recouvrement|facturation|consolidation|reporting financier|trading|marches financiers)\b"),
    ("conseil", r"\b(conseil|consultant\w*|consulting|strateg\w*|transformation|business analyst|"
                r"analyste business|management consulting)\b"),
    ("data", r"\b(data analyst|analyste data|business intelligence|bi|etudes? de marche|market research|"
             r"insights?|analyste|analyst|statisti\w*|pricing|revenue management|yield)\b"),
    ("achats", r"\b(achats?|acheteur|acheteuse|purchasing|procurement|sourcing|supply ?chain|logisti\w*|"
               r"approvisionnement\w*|appro|demand planner|planification|transport|import|"
               r"s&op|flux|entrepot|adv|administration des ventes)\b"),
    ("communication", r"\b(communication|communications|rp|relations? presse|relations publiques|press|pr|"
                      r"evenement\w*|event\w*|social media|community manag\w*|reseaux sociaux|contenu|"
                      r"content|influence|editorial|redact\w*|journalis\w*|media|medias|partenariats?|"
                      r"sponsoring|mecenat|brand content|copywriter|relations? institutionnelles?)\b"),
    ("marketing", r"\b(marketing|mkt|chef de produit|chef de produits|product marketing|brand|marque|"
                  r"trade|crm|growth|acquisition|e-?commerce|ecommerce|merchandis\w*|category|"
                  r"retail marketing|digital|seo|sea|emailing|webmarketing|communication marketing|"
                  r"chef de groupe|assistant chef de produit|acp|visual merchandis\w*|luxe|luxury|beaute|"
                  r"cosmetique\w*|parfum\w*)\b"),
    ("commercial", r"\b(commercial|commerciale|commerce|vente|ventes|vendeur|vendeuse|sales|business developer|"
                   r"business development|biz ?dev|developpement commercial|account|key account|grands comptes|"
                   r"charge d'affaires|ingenieur d'affaires|ingenieur commercial|negociat\w*|prospection|"
                   r"customer success|relation client|service client|export|boutique|retail|magasin|"
                   r"conseiller de vente|conseillere de vente|assistant de vente|assistante de vente|"
                   r"store|client advisor|sales assistant|inside sales|sdr|bdr|partner\w*|seller\w*|"
                   r"customer|client\w*|reservation\w*)\b"),
    ("projet", r"\b(chef de projet|project manag\w*|pmo|gestion de projet|product (manager|owner|ops)|"
               r"chef de produit digital|business operations|bizops|operations|operationnel\w*|ops|"
               r"office manag\w*|assistant de direction|assistante de direction|executive assistant|"
               r"charge de mission|chargee de mission|entrepreneuriat|startup|amelioration continue)\b"),
]
_DOMAIN_TITLE_RE = [(d, re.compile(p)) for d, p in _DOMAIN_TITLE]

# Hors école de commerce (technique, santé, BTP…) : écarté, sauf si le titre est aussi « business ».
_TECH_RE = re.compile(
    r"\b(developpeu\w*|developer|software|logiciel|devops|sre|backend|back-end|frontend|front-end|fullstack|"
    r"full-stack|full stack|ingenieur|engineer\w*|engineering|data scientist|data engineer|machine learning|"
    r"deep learning|intelligence artificielle|\bia\b|ai engineer|cybersecu\w*|security|science|scientist|"
    r"quality|securite informatique|reseaux? informatiques?|reseaux? (?:et|&) telecom\w*|"
    r"network|systemes?|embarque|embedded|firmware|electroni\w*|electrotech\w*|electricien|mecani\w*|"
    r"automatis\w*|robotique|genie civil|btp|chantier|conducteur de travaux|travaux|architecte|urbanis\w*|"
    r"chimi\w*|chimiste|biolog\w*|laboratoire|r&d|recherche|research|clinique|clinical|infirmi\w*|medical|"
    r"medecin|pharmacien|pharmacie|veterinaire|kine\w*|aide-soignant|soignant|educateur|animateur|"
    r"enseignant|professeur|cuisin\w*|serveur|serveuse|barman|patissier|boulanger|boucher|coiffeu\w*|"
    r"esthetici\w*|mecanicien|technicien|maintenance|soudeur|usinage|production|fabrication|qualite|hse|qhse|"
    r"environnement|energie|nucleaire|agronom\w*|agricole|graphiste|graphisme|motion design|ux|ui|"
    r"designer|design|illustrat\w*|3d|video|monteur|photographe|developpement web|web developer|"
    r"informatique|it support|helpdesk|support technique|bim|cao|dessinateur|geometre|topograph\w*|"
    r"juriste|avocat|notaire)\b")

# domaines 1jeune1solution → nos domaines (None = hors école de commerce)
_J1S_DOMAINS = {
    "achats": "achats", "logistique": "achats", "audit": "finance", "comptabilité / contrôle de gestion": "finance",
    "fiscalite / finance / assurance": "finance", "commerce": "commercial", "ventes": "commercial",
    "relation client / support": "commercial", "communication": "communication",
    "community management": "communication", "journalisme / rp / médias": "communication",
    "évènementiel": "communication", "conseil": "conseil", "direction d'entreprise": "projet",
    "gestion de projet / produit": "projet", "études / statistiques / data": "data", "juridique": "juridique",
    "marketing": "marketing", "rh / formation": "rh", "secteur public": "autre",
    "activités sociales et culturelles": "autre", "architecture / urbanisme / immobilier": "autre",
}


def classify_domain(title: str, description: str = "", hints: list[str] | None = None) -> str | None:
    """Domaine « école de commerce » de l'offre, ou None si l'offre est hors sujet (technique, santé…)."""
    t = fold(title)
    tech = _TECH_RE.search(t)
    for d, rx in _DOMAIN_TITLE_RE:
        if rx.search(t):
            # « Juriste » est à la fois dans _TECH_RE (hors commerce par défaut) et juridique : on garde juridique
            if tech and d not in ("commercial", "juridique") and not re.search(
                    r"\b(business|commercial|affaires|marketing|achats?|acheteur|finance|controle de gestion)\b", t):
                return None
            return d
    if tech:
        return None
    for h in hints or []:
        if h in _J1S_DOMAINS:
            return _J1S_DOMAINS[h]
        if h and h != "non renseigné":
            return None  # domaine 1j1s technique (informatique, santé, BTP…)
    # le titre ne dit rien : un coup d'œil au début de la description
    d = fold(description[:1500])
    for dom, rx in _DOMAIN_TITLE_RE:
        if len(rx.findall(d)) >= 2:
            return dom
    return "autre"


# --------------------------------------------------------------------------- durée (en mois)

_NUMS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
         "neuf": 9, "dix": 10, "douze": 12, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "eight": 8,
         "ten": 10, "twelve": 12}
_N = r"(\d{1,2}(?:[.,]5)?|" + "|".join(sorted(_NUMS, key=len, reverse=True)) + r")"
_UNIT = r"(mois|months?|semaines?|weeks?)"
_DUR_RE = re.compile(r"(?<![\d.,])\b" + _N + r"(?:\s*(?:-|–|a|à|to|ou|or|/)\s*" + _N + r")?\s*" + _UNIT + r"\b", re.I)
# contexte qui fait d'une mention « 6 mois » la durée du stage
_CTX_GOOD = re.compile(r"(stage|stagiaire|internship|intern|duree|duration|periode|period|pour (?:une|un)|"
                       r"for (?:a|an)|de\s*$|d'une|:\s*$|\(|-\s*$)", re.I)
# « 6 mois d'expérience », « tous les 3 mois », « il y a 2 mois »…
_CTX_BAD_BEFORE = re.compile(r"(tous les|toutes les|il y a|depuis|dans les|en moins de|every|ago|within|"
                             r"au moins|minimum|plus de|de plus de|anciennete|sous)\s*$", re.I)
_CTX_BAD_AFTER = re.compile(r"^\s*(d'exp|d’exp|of exp|minimum d'exp|apres|after|plus tard|later|"
                            r"d'anciennet|de formation|renouvelable|de conges|de vacances|of (?:paid )?(?:vacation|"
                            r"holiday|leave|parental)|paid|de conge|of pto|pto|parental|maternit|paternit)", re.I)


def _num(s: str) -> float:
    s = s.lower().replace(",", ".")
    return float(_NUMS.get(s, s))


def _to_months(n: float, unit: str) -> float:
    return round(n / 4.33, 1) if unit.lower().startswith(("sem", "week")) else n


def extract_duration(title: str, description: str) -> tuple[float | None, float | None]:
    """(durée min, durée max) en mois, d'après le titre puis la description. (None, None) si inconnue."""
    for text, need_ctx in ((title, False), (description[:8000], True)):
        f = fold(text)
        found = []
        for m in _DUR_RE.finditer(f):
            before, after = f[max(0, m.start() - 40):m.start()], f[m.end():m.end() + 25]
            if _CTX_BAD_BEFORE.search(before) or _CTX_BAD_AFTER.search(after):
                continue
            a = _to_months(_num(m.group(1)), m.group(3))
            b = _to_months(_num(m.group(2)), m.group(3)) if m.group(2) else a
            if not (0.2 <= a <= 24 and 0.2 <= b <= 24) or b < a:
                continue
            good = bool(_CTX_GOOD.search(before[-25:])) or bool(re.match(r"\s*(?:de |d')?(?:stage|internship)", after))
            found.append((good, a, b))
        if not found:
            continue
        ctx = [x for x in found if x[0]]
        if ctx:
            return ctx[0][1], ctx[0][2]
        if not need_ctx:
            return found[0][1], found[0][2]
    # « juillet-août », « stage d'été » sans durée explicite
    f = fold(f"{title} {description[:4000]}")
    if re.search(r"juillet\s*(?:-|–|et|/|a|à)\s*aout|july\s*(?:-|–|and|/|to)\s*august", f):
        return 2, 2
    return None, None


def is_summer(title: str, description: str) -> bool:
    f = fold(f"{title} {description[:4000]}")
    return bool(re.search(r"stage d'ete|stage ete|summer (?:internship|intern|job)|\bete 20\d\d|"
                          r"juillet\s*(?:-|–|et|/|a)\s*aout|july\s*(?:-|–|and|/|to)\s*august|saisonnier", f))


# --------------------------------------------------------------------------- date de début / annonce périmée

_MONTHS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
           "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12, "january": 1, "february": 2,
           "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8, "september": 9,
           "october": 10, "november": 11, "december": 12, "janv": 1, "fev": 2, "sept": 9, "oct": 10,
           "nov": 11, "dec": 12}
_MONTH_ALT = "|".join(sorted(_MONTHS, key=len, reverse=True))
_START_RE = re.compile(
    r"(?:debut|demarrage|a partir d[ue]|a compter d[ue]|des (?:le )?|start(?:ing)?(?: date)?|from|"
    r"commencer|disponible|prise de poste|rentree)\s*(?:du |de |le |en |:|-|in |on )*\s*"
    r"(?:\d{1,2}(?:er)?\s+)?(" + _MONTH_ALT + r")\.?\s*(20\d\d)?\b")
_DATED_RE = re.compile(r"\b(" + _MONTH_ALT + r")\.?\s+(20\d\d)\b|\b(?:ete|summer|rentree|session|"
                       r"printemps|spring|automne|fall)\s+(20\d\d)\b|\b(\d{1,2})/(\d{1,2})/(20\d\d)\b")


def extract_start(title: str, description: str, today: date | None = None) -> str | None:
    """Mois de début « AAAA-MM » (année devinée si absente : prochaine occurrence du mois)."""
    today = today or date.today()
    m = _START_RE.search(fold(f"{title}\n{description[:6000]}"))
    if not m:
        return None
    month = _MONTHS[m.group(1)]
    year = int(m.group(2)) if m.group(2) else (today.year if month >= today.month else today.year + 1)
    return f"{year}-{month:02d}"


def latest_dated_mention(text: str) -> tuple[int, int] | None:
    """Mention datée la plus récente (« mars 2025 », « été 2026 », « 01/09/2025 ») → (année, mois)."""
    best = None
    for m in _DATED_RE.finditer(fold(text[:8000])):
        if m.group(1):
            ym = (int(m.group(2)), _MONTHS[m.group(1)])
        elif m.group(3):
            ym = (int(m.group(3)), 6)
        else:
            mo = int(m.group(5))
            if not 1 <= mo <= 12:
                continue
            ym = (int(m.group(6)), mo)
        if best is None or ym > best:
            best = ym
    return best


def is_stale(title: str, description: str, today: date | None = None) -> bool:
    """L'annonce ne parle que de dates passées (ex. « stage à pourvoir en mars 2025 ») : sans doute périmée."""
    today = today or date.today()
    ym = latest_dated_mention(f"{title}\n{description}")
    return bool(ym) and ym < (today.year, today.month)


# --------------------------------------------------------------------------- niveau

_TAGS = [
    ("bac+2/3", r"\bbac\s*\+\s*[23]\b|\bbac\+[23]\b|\bl[23]\b|licence|bachelor|\b(1re|1ere|premiere|2e|2eme|"
                r"deuxieme|first|second)[- ]annee\b|first[- ]year|stage d'execution|stage assistant|"
                r"stage operationnel|stage de decouverte|stage d'application"),
    ("bac+4/5", r"\bbac\s*\+\s*[45]\b|\bm[12]\b|master|grande ecole|\bpge\b|msc|mba"),
    ("césure", r"\bcesure\b|gap year"),
    ("fin d'études", r"fin d'etudes?|end of studies|final[- ]year"),
    ("anglais", r"anglais courant|fluent english|english (?:is )?(?:required|mandatory)|bilingue|bilingual"),
]
_TAGS_RE = [(t, re.compile(p)) for t, p in _TAGS]


def tags(title: str, description: str) -> list[str]:
    f = fold(f"{title}\n{description[:8000]}")
    return [t for t, rx in _TAGS_RE if rx.search(f)]


def guess_country(text: str | None) -> str | None:
    """« FR » si le lieu est en France (Île-de-France ou mention « France »), sinon None : seul le pays de
    l'utilisateur compte ici."""
    t = fold(text)
    if not t:
        return None
    if idf_department(t) or re.search(r"\bfrance\b|\bfr\b|\bfra\b", t):
        return "FR"
    return None
