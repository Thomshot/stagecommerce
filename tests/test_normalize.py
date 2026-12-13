import unittest
from datetime import date

from stagecommerce import normalize as nz
from stagecommerce.pipeline import analyse


class Lieu(unittest.TestCase):
    def test_departements(self):
        cases = {
            "Paris 8e": "75", "92100 Boulogne-Billancourt": "92", "Courbevoie (92)": "92", "La Défense": "92",
            "Saint-Ouen-sur-Seine": "93", "Saint-Ouen-l'Aumône, IDF, FR": "95", "Marne-la-Vallée": "77",
            "Vélizy-Villacoublay": "78", "Massy": "91", "Île-de-France": "IDF", "London / Paris": "75",
        }
        for loc, dept in cases.items():
            self.assertEqual(nz.idf_department(loc), dept, loc)

    def test_hors_idf(self):
        for loc in ("Lyon", "Paris, TX", "Bordeaux, France", "Lille", "London"):
            self.assertIsNone(nz.idf_department(loc), loc)

    def test_code_postal(self):
        self.assertEqual(nz.idf_department("", "94200"), "94")
        self.assertIsNone(nz.idf_department("Lyon", "69003"))


class Domaine(unittest.TestCase):
    def test_commerce(self):
        cases = {
            "Stage assistant chef de produit": "marketing", "Stagiaire Contrôleur de gestion": "finance",
            "Stage Business Developer": "commercial", "Stage community manager réseaux sociaux": "communication",
            "Stage chargé de recrutement": "rh", "Stage acheteur junior": "achats", "Ingénieur commercial - stage": "commercial",
            "Stage Bras droit du CEO": "projet", "Stagiaire consultant stratégie": "conseil",
            "Stage conseiller de vente boutique": "commercial", "Juriste droit social stagiaire": "juridique",
        }
        for t, d in cases.items():
            self.assertEqual(nz.classify_domain(t, ""), d, t)

    def test_hors_commerce(self):
        for t in ("Stage développeur web", "Stage ingénieur mécanique", "Stagiaire infirmier", "Data Engineer Intern",
                  "Stage technicien de maintenance"):
            self.assertIsNone(nz.classify_domain(t, ""), t)

    def test_domaine_1j1s(self):
        self.assertEqual(nz.classify_domain("Stagiaire H/F", "", ["marketing"]), "marketing")
        self.assertIsNone(nz.classify_domain("Stagiaire H/F", "", ["développement informatique"]))


class Contrat(unittest.TestCase):
    def test_exclus(self):
        for t in ("Alternance - Chargé marketing", "CDI Commercial", "Apprenticeship - Marketing", "HR Apprentice", "Stage de 3ème découverte", "Apprenti RH"):
            self.assertTrue(nz.is_excluded_contract(t), t)

    def test_stage_ou_alternance(self):
        self.assertFalse(nz.is_excluded_contract("Stage ou alternance - Assistant marketing"))
        self.assertFalse(nz.is_excluded_contract("Stage marketing 2 mois"))

    def test_stage(self):
        self.assertTrue(nz.is_internship("Marketing Intern"))
        self.assertTrue(nz.is_internship("Stagiaire Contrôle de gestion"))
        self.assertFalse(nz.is_internship("Early-stage investor relations manager"))


class Duree(unittest.TestCase):
    def test_mois(self):
        cases = {
            "Stage de 2 à 3 mois à partir de juin": (2, 3), "Durée : 6 mois": (6, 6), "Stage de deux mois": (2, 2),
            "8 semaines de stage": (1.8, 1.8), "stage de 6 mois, 3 mois d'expérience": (6, 6),
            "Stage de 4 à 6 mois": (4, 6), "Stage d'été juillet-août": (2, 2),
        }
        for d, exp in cases.items():
            self.assertEqual(nz.extract_duration("", d), exp, d)

    def test_titre(self):
        self.assertEqual(nz.extract_duration("STAGE 2 mois - Conseiller de vente", ""), (2, 2))

    def test_faux_positifs(self):
        for d in ("5 weeks of paid vacation", "Tous les 3 mois, un séminaire", "Créée il y a 6 mois"):
            self.assertEqual(nz.extract_duration("", d), (None, None), d)


class Dates(unittest.TestCase):
    today = date(2026, 12, 13)

    def test_debut(self):
        self.assertEqual(nz.extract_start("", "Début : janvier 2027", self.today), "2027-01")
        self.assertEqual(nz.extract_start("", "à partir de mars", self.today), "2027-03")
        self.assertIsNone(nz.extract_start("", "Stage marketing", self.today))

    def test_perimee(self):
        self.assertTrue(nz.is_stale("Stage", "à pourvoir en mars 2025", self.today))
        self.assertFalse(nz.is_stale("Stage", "à pourvoir en mars 2027", self.today))
        self.assertFalse(nz.is_stale("Stage", "sans date", self.today))


class Analyse(unittest.TestCase):
    def test_offre_1j1s(self):
        r = {"id": "unjeune:x", "task": "unjeune", "source": "unjeune", "title": "Stagiaire Marketing H/F",
             "company": "ACME", "location": "Paris", "postal_code": "75008", "description": "Stage de 2 mois",
             "domain_hints": ["marketing"]}
        j = analyse(r, date(2026, 12, 13))
        self.assertEqual((j["dept"], j["domain"], j["dur"]), ("75", "marketing", [2, 2]))

    def test_hors_idf_ecarte(self):
        r = {"id": "lever:x", "task": "lever:x", "source": "lever", "title": "Marketing Intern", "company": "ACME",
             "location": "Lyon, France", "country": "FR", "description": ""}
        self.assertIsNone(analyse(r, date(2026, 12, 13)))

    def test_duree_categorisee(self):
        r = {"id": "unjeune:y", "task": "unjeune", "source": "unjeune", "title": "Stage commercial",
             "company": "ACME", "location": "Paris", "description": "", "duration_hint": "3 mois"}
        self.assertEqual(analyse(r, date(2026, 12, 13))["dur"], [3, 3])


if __name__ == "__main__":
    unittest.main()
