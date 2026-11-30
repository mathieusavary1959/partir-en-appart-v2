"""Couche de données de l'application Partir en appart! v2 (phase P1).

Ce module ne dépend pas de Streamlit : les tests peuvent l'importer sans
réseau. Il contient les constantes du projet, le chargement des profils,
le hachage des mots de passe, les deux magasins (mémoire et Supabase REST)
et les fonctions métier : inscription, connexion, progression et
réinitialisation du mot de passe par le prof.

Tables Supabase (nouvelles, préfixe appart2_) :
  appart2_comptes  : identifiant, nom_affiche, nom_norm, groupe,
                     cas_numero, mdp_hash, cree_le
  appart2_dossiers : identifiant, donnees (JSON), maj_le
La table de la v1 (dossiers_appart) n'est jamais touchée.
"""
import hashlib
import hmac
import json
import os
import secrets
import unicodedata
import urllib.parse
import urllib.request
from datetime import date as _date, datetime, timedelta as _timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Toronto")

# ---------------------------------------------------------------- constantes
GROUPES = ["502", "505", "507", "508"]
CODE_PROF = "1959"  # Console du prof : phase P3. Aucune interface en P1.
LONGUEUR_MIN_MOT_DE_PASSE = 6

PIECES = ["Ma chambre", "La chambre de mon coloc", "Cuisine", "Salon",
          "Salle de bain", "Entrée et rangement"]

SECTIONS = [
    ("S1", "Mon profil et mes revenus"),
    ("S2", "Mon logement"),
    ("S3", "Mon installation"),
    ("S4", "Mes services et forfaits"),
    ("S5", "Transport et épicerie"),
    ("S6", "Mon budget"),
    ("S7", "Ma réflexion"),
]

SQL_CREATION = [
    """
    CREATE TABLE IF NOT EXISTS appart2_comptes (
        identifiant TEXT PRIMARY KEY,
        nom_affiche TEXT,
        nom_norm TEXT,
        groupe TEXT,
        cas_numero INT,
        mdp_hash TEXT,
        cree_le TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS appart2_dossiers (
        identifiant TEXT PRIMARY KEY,
        donnees JSONB,
        maj_le TEXT
    );
    """,
]

MESSAGE_MAUVAIS_MOT_DE_PASSE = (
    "Mot de passe incorrect. Réessaie, ou demande à ton enseignant "
    "de le réinitialiser."
)


def maintenant_str():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------------- profils
_cache_profils = None


def _chemins_profils():
    candidats = []
    env = os.environ.get("APPART2_PROFILS")
    if env:
        candidats.append(Path(env))
    ici = Path(__file__).resolve().parent
    candidats.append(ici / "profils.json")
    candidats.append(ici.parent / "profils.json")
    return candidats


def charger_profils():
    """Retourne la liste des profils, triée par numéro."""
    global _cache_profils
    if _cache_profils is None:
        for chemin in _chemins_profils():
            if chemin.exists():
                doc = json.loads(chemin.read_text(encoding="utf-8"))
                profils = doc["profils"] if isinstance(doc, dict) else doc
                _cache_profils = sorted(profils, key=lambda p: p["numero"])
                break
        else:
            raise FileNotFoundError(
                "profils.json introuvable (cherché : "
                + ", ".join(str(c) for c in _chemins_profils()) + ")")
    return _cache_profils


def profil_par_numero(numero):
    for p in charger_profils():
        if int(p["numero"]) == int(numero):
            return p
    return None


# ----------------------------------------------------------------------- noms
def normaliser_nom(texte):
    """Minuscules, sans accents, espaces simples. Sert à reconnaître un nom."""
    t = unicodedata.normalize("NFD", (texte or "").strip().lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(t.split())


def nom_normalise_complet(prenom, nom):
    return normaliser_nom(f"{prenom} {nom}")


def nom_affiche(prenom, nom):
    return f"{(prenom or '').strip()} {(nom or '').strip()}".strip()


def identifiant_pour(prenom, nom, groupe):
    slug = nom_normalise_complet(prenom, nom).replace(" ", "-")
    return f"{slug}__{groupe}"


# --------------------------------------------------------------- mots de passe
def hacher_mot_de_passe(mot_de_passe, sel=None):
    """Hachage PBKDF2-SHA256 avec sel aléatoire. Jamais de mot de passe en clair."""
    if sel is None:
        sel = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), sel, 100_000)
    return f"pbkdf2${sel.hex()}${dk.hex()}"


def verifier_mot_de_passe(mot_de_passe, stocke):
    try:
        algo, sel_hex, hash_hex = (stocke or "").split("$")
    except ValueError:
        return False
    if algo != "pbkdf2":
        return False
    dk = hashlib.pbkdf2_hmac("sha256", (mot_de_passe or "").encode("utf-8"),
                             bytes.fromhex(sel_hex), 100_000)
    return hmac.compare_digest(dk.hex(), hash_hex)


# ------------------------------------------------------------------- magasins
class MagasinIndisponible(Exception):
    pass


class MagasinMemoire:
    """Magasin en mémoire : tests locaux et repli si Supabase est injoignable."""
    mode = "memoire"

    def __init__(self):
        self.comptes = {}
        self.dossiers = {}

    def creer_compte(self, compte):
        self.comptes[compte["identifiant"]] = dict(compte)

    def compte_par_identifiant(self, identifiant):
        c = self.comptes.get(identifiant)
        return dict(c) if c else None

    def comptes_par_nom_norm(self, nom_norm):
        return [dict(c) for c in self.comptes.values()
                if c["nom_norm"] == nom_norm]

    def cas_pris(self, groupe, cas_numero):
        return any(c["groupe"] == groupe and int(c["cas_numero"]) == int(cas_numero)
                   for c in self.comptes.values())

    def comptes_du_groupe(self, groupe):
        return [dict(c) for c in self.comptes.values()
                if c["groupe"] == str(groupe)]

    def sauvegarder_dossier(self, identifiant, donnees):
        # Copie profonde par JSON : imite la sérialisation de Supabase et
        # évite que l'appelant modifie le dossier stocké par référence.
        self.dossiers[identifiant] = json.loads(json.dumps(donnees))

    def charger_dossier(self, identifiant):
        d = self.dossiers.get(identifiant)
        return json.loads(json.dumps(d)) if d is not None else None

    def identifiant_par_jeton(self, jeton):
        for identifiant, d in self.dossiers.items():
            if d.get("jeton_session") and d["jeton_session"] == jeton:
                return identifiant
        return None

    def maj_mdp_hash(self, identifiant, nouveau_hash):
        if identifiant in self.comptes:
            self.comptes[identifiant]["mdp_hash"] = nouveau_hash
            return True
        return False


class MagasinSupabase:
    """Magasin Supabase, accès REST (même projet que la simulation boursière)."""
    mode = "supabase"

    def __init__(self, url, cle):
        self.base = url.rstrip("/")
        self.cle = cle

    def _req(self, methode, path, data=None, prefer=None):
        req = urllib.request.Request(self.base + path, method=methode,
                                     data=json.dumps(data).encode() if data is not None else None)
        req.add_header("apikey", self.cle)
        req.add_header("Authorization", f"Bearer {self.cle}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if prefer:
            req.add_header("Prefer", prefer)
        try:
            with urllib.request.urlopen(req, timeout=15) as rep:
                corps = rep.read().decode("utf-8")
                return json.loads(corps) if corps else None
        except Exception as e:
            raise MagasinIndisponible(str(e)) from e

    def tester(self):
        try:
            self._req("GET", "/rest/v1/appart2_comptes?select=identifiant&limit=1")
            return True
        except MagasinIndisponible:
            return False

    def creer_compte(self, compte):
        self._req("POST", "/rest/v1/appart2_comptes", compte,
                  prefer="return=representation")

    def compte_par_identifiant(self, identifiant):
        rows = self._req("GET", "/rest/v1/appart2_comptes?identifiant=eq."
                         + urllib.parse.quote(identifiant) + "&select=*")
        return rows[0] if rows else None

    def comptes_par_nom_norm(self, nom_norm):
        return self._req("GET", "/rest/v1/appart2_comptes?nom_norm=eq."
                         + urllib.parse.quote(nom_norm) + "&select=*") or []

    def cas_pris(self, groupe, cas_numero):
        rows = self._req("GET", "/rest/v1/appart2_comptes?groupe=eq."
                         + urllib.parse.quote(str(groupe))
                         + f"&cas_numero=eq.{int(cas_numero)}&select=identifiant")
        return bool(rows)

    def comptes_du_groupe(self, groupe):
        return self._req("GET", "/rest/v1/appart2_comptes?groupe=eq."
                         + urllib.parse.quote(str(groupe))
                         + "&select=*&order=nom_affiche") or []

    def sauvegarder_dossier(self, identifiant, donnees):
        self._req("POST", "/rest/v1/appart2_dossiers",
                  {"identifiant": identifiant, "donnees": donnees,
                   "maj_le": maintenant_str()},
                  prefer="resolution=merge-duplicates,return=representation")

    def charger_dossier(self, identifiant):
        rows = self._req("GET", "/rest/v1/appart2_dossiers?identifiant=eq."
                         + urllib.parse.quote(identifiant) + "&select=donnees")
        return rows[0]["donnees"] if rows else None

    def identifiant_par_jeton(self, jeton):
        champ = urllib.parse.quote("donnees->>jeton_session")
        rows = self._req("GET", "/rest/v1/appart2_dossiers?" + champ
                         + "=eq." + urllib.parse.quote(str(jeton))
                         + "&select=identifiant")
        return rows[0]["identifiant"] if rows else None

    def maj_mdp_hash(self, identifiant, nouveau_hash):
        rows = self._req("PATCH", "/rest/v1/appart2_comptes?identifiant=eq."
                         + urllib.parse.quote(identifiant),
                         {"mdp_hash": nouveau_hash}, prefer="return=representation")
        return bool(rows)


def creer_magasin(config=None):
    """Supabase si la config est présente et joignable, sinon magasin mémoire."""
    config = config or {}
    url = config.get("APPART2_SUPABASE_URL") or os.environ.get("APPART2_SUPABASE_URL")
    cle = config.get("APPART2_SUPABASE_KEY") or os.environ.get("APPART2_SUPABASE_KEY")
    if url and cle:
        magasin = MagasinSupabase(url, cle)
        if magasin.tester():
            return magasin
    return MagasinMemoire()


# ------------------------------------------------------ sessions persistantes
def nouveau_jeton_session(magasin, identifiant):
    """Crée le jeton de session persistante d'un élève et le range dans
    son dossier. Un seul jeton actif : un nouveau remplace l'ancien.
    Le jeton voyage dans l'adresse de la page pour survivre au
    rafraîchissement ; il ne donne accès qu'au dossier de son élève."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        return None
    jeton = secrets.token_urlsafe(24)
    dossier["jeton_session"] = jeton
    magasin.sauvegarder_dossier(identifiant, dossier)
    return jeton


def identifiant_par_jeton(magasin, jeton):
    """Retrouve l'élève derrière un jeton de session. None si le jeton
    est absent, révoqué ou inconnu ; une panne du magasin ne bloque
    jamais l'écran d'accès."""
    if not jeton:
        return None
    try:
        return magasin.identifiant_par_jeton(jeton)
    except Exception:
        return None


def revoquer_jeton_session(magasin, identifiant):
    """Invalide le jeton de session (déconnexion, réinitialisation du
    mot de passe) : l'ancienne adresse ne rouvre plus le dossier."""
    try:
        dossier = magasin.charger_dossier(identifiant)
        if dossier is not None and dossier.get("jeton_session"):
            dossier["jeton_session"] = None
            magasin.sauvegarder_dossier(identifiant, dossier)
    except Exception:
        pass


# ------------------------------------------------------------------- dossiers
def nouveau_dossier(profil):
    return {
        "cas_numero": int(profil["numero"]),
        "progression": {code: "a_faire" for code, _ in SECTIONS},
        "pieces": {piece: "a_faire" for piece in PIECES},
        "solde": float(profil["epargne_depart"]),
        "cree_le": maintenant_str(),
        "completions": {},
        "connexions": [],
        "s1": s1_par_defaut(),
        "s2": s2_par_defaut(),
        "s3": s3_par_defaut(),
        "s4": s4_par_defaut(),
        "s5": s5_par_defaut(),
        "s6": s6_par_defaut(),
        "s7": s7_par_defaut(),
    }


# --- S1 : le profil lu et l'entente de colocation ---

def s1_par_defaut():
    return {"entente": ""}


def obtenir_s1(dossier):
    s1 = (dossier or {}).get("s1")
    if not isinstance(s1, dict):
        return s1_par_defaut()
    defaut = s1_par_defaut()
    for cle, valeur in defaut.items():
        s1.setdefault(cle, valeur)
    return s1


def enregistrer_s1(magasin, identifiant, s1):
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    dossier["s1"] = s1
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def s1_manquants(s1):
    """Ce qu'il manque pour terminer la S1 : une entente de
    colocation écrite pour vrai. Le profil, lui, est affiché par
    l'application : il n'y a rien à recopier."""
    manques = []
    entente = ((s1 or {}).get("entente") or "").strip()
    if not entente:
        manques.append("Écris ton entente de colocation : les heures "
                       "de silence, les tâches, les invités, et la "
                       "règle précise qui règle la particularité de "
                       "ton coloc.")
    elif len(entente) < 100:
        manques.append("Ton entente est trop courte : une vraie "
                       "entente tient en quelques phrases précises "
                       "(silence, tâches, invités, et la règle pour "
                       "la particularité de ton coloc).")
    return manques


def s2_par_defaut():
    """Structure vide de la S2 : 3 annonces à comparer, un choix, une
    justification et la référence de la capture (fidèle à la v1)."""
    return {
        "annonces": [
            {"adresse": "", "loyer": None, "inclusions": "",
             "distance_km": None, "remarque": ""}
            for _ in range(3)
        ],
        "choix": None,
        "justification": "",
        "capture": "",
    }


def obtenir_s2(dossier):
    """La S2 du dossier, complétée par la structure vide si elle manque
    (les dossiers créés en phase P1 n'ont pas encore de S2)."""
    s2 = (dossier or {}).get("s2")
    if not isinstance(s2, dict):
        return s2_par_defaut()
    defaut = s2_par_defaut()
    for cle, valeur in defaut.items():
        s2.setdefault(cle, valeur)
    while len(s2["annonces"]) < 3:
        s2["annonces"].append({"adresse": "", "loyer": None, "inclusions": "",
                                "distance_km": None, "remarque": ""})
    return s2


def enregistrer_s2(magasin, identifiant, s2):
    """Écrit la S2 dans le dossier stocké et retourne le dossier."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    dossier["s2"] = s2
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def s2_manquants(s2):
    """Ce qu'il manque pour terminer la S2 (liste vide = elle est complète)."""
    manques = []
    for i, a in enumerate(s2.get("annonces", []), start=1):
        if not (a.get("adresse") or "").strip() or not a.get("loyer"):
            manques.append(f"Annonce {i} : il faut au moins l'adresse "
                           "ou le secteur, et le loyer.")
    if s2.get("choix") is None:
        manques.append("Choisis une des 3 annonces.")
    if not (s2.get("justification") or "").strip():
        manques.append("Écris ta justification du choix.")
    if not (s2.get("capture") or "").strip():
        manques.append("Écris la référence de ta capture de l'annonce choisie.")
    return manques


def loyer_choisi(s2):
    """Le loyer de l'annonce choisie, ou None si rien n'est choisi."""
    choix = (s2 or {}).get("choix")
    annonces = (s2 or {}).get("annonces", [])
    if choix is None or not (0 <= int(choix) < len(annonces)):
        return None
    return annonces[int(choix)].get("loyer")


# ------------------------------------------------------------------------ S3
PLAFOND_INSTALLATION = 2750.0

# Plancher d'installation (choix de Mathieu, 28 novembre 2026) :
# en dessous de 1 800 $ (part de l'élève), l'appartement n'est pas
# vraiment équipé pour durer. Le plancher ferme la porte au panier
# tout Économique (752 $) sans compliquer la mécanique : la jauge
# affiche une fourchette, de 1 800 $ à 2 750 $. Paniers de preuve :
# milieu raisonnable (10 gros éléments en Standard) = 1 807 $ ;
# tout Standard = 2 626,50 $ ; tout Standard + frigo et cuisinière
# usagés = 2 901,50 $ (concessions requises, voulu).
PLANCHER_INSTALLATION = 1800.0

# Contrainte simple de la S3 (choix de Mathieu, 28 novembre 2026) :
# au plus 3 éléments au niveau Confort dans tout l'appartement
# (les électroménagers ne comptent pas, leur échelle est différente).
MAX_CONFORT_S3 = 3
PIECE_COLOC = "La chambre de mon coloc"

# Catalogue S3 (refonte simplifiée, décisions de Mathieu des 26 et
# 27 novembre 2026) : des menus déroulants, des prix fixes affichés.
# Chaque élément offre 3 niveaux : Économique (usagé), Standard (neuf
# d'entrée de gamme), Confort (neuf supérieur). Les éléments
# optionnels offrent en plus « Je m'en passe » à 0 $. Pièces
# communes : le prix affiché est le prix total, la part de l'élève
# (50 %) est calculée par l'application. Ma chambre : 100 % élève.
# La chambre du coloc : aucun prix, une mention suffit.
# Fourchette d'installation (part de l'élève) : plancher de
# 1 800 $ et plafond de 2 750 $, tranchés le 28 novembre 2026
# (le plafond de 2 500 $ du 27 novembre ne tenait plus avec le
# catalogue enrichi : le panier tout Standard vaut 2 626,50 $).
NIVEAUX_S3 = ("Économique", "Standard", "Confort")
LIBELLE_PASSE = "Je m'en passe"

CATALOGUE_S3 = {
    "Ma chambre": {"partage": False, "elements": [
        ("Lit et matelas", {"Économique": 150, "Standard": 400, "Confort": 750}, False),
        ("Bureau", {"Économique": 60, "Standard": 180, "Confort": 350}, False),
        ("Chaise de bureau", {"Économique": 30, "Standard": 90, "Confort": 200}, False),
        ("Commode", {"Économique": 50, "Standard": 180, "Confort": 320}, False),
        ("Lampe", {"Économique": 15, "Standard": 40, "Confort": 80}, False),
        ("Literie (draps, oreillers et couette)", {"Économique": 35, "Standard": 90, "Confort": 180}, False),
        ("Panier à linge", {"Économique": 8, "Standard": 20, "Confort": 40}, False),
        ("Cintres et rangement de garde-robe", {"Économique": 8, "Standard": 20, "Confort": 45}, False),
        ("Table de chevet", {"Économique": 20, "Standard": 60, "Confort": 130}, True),
        ("Ventilateur", {"Économique": 15, "Standard": 40, "Confort": 85}, True),
        ("Rideaux", {"Économique": 20, "Standard": 50, "Confort": 100}, True),
        ("Miroir", {"Économique": 0, "Standard": 25, "Confort": 60}, True),
        ("Petit rangement", {"Économique": 0, "Standard": 40, "Confort": 120}, False),
    ]},
    "Cuisine": {"partage": True, "elements": [
        ("Table et chaises", {"Économique": 80, "Standard": 300, "Confort": 600}, False),
        ("Batterie de cuisine", {"Économique": 40, "Standard": 120, "Confort": 250}, False),
        ("Vaisselle et ustensiles", {"Économique": 30, "Standard": 90, "Confort": 180}, False),
        ("Micro-ondes", {"Économique": 0, "Standard": 120, "Confort": 220}, False),
        ("Grille-pain", {"Économique": 0, "Standard": 35, "Confort": 70}, True),
        ("Cafetière", {"Économique": 0, "Standard": 40, "Confort": 110}, True),
        ("Poubelle et bac de recyclage", {"Économique": 15, "Standard": 30, "Confort": 60}, False),
        ("Linges et essentiels de cuisine", {"Économique": 20, "Standard": 45, "Confort": 80}, False),
        ("Planche à découper et couteaux", {"Économique": 10, "Standard": 30, "Confort": 70}, False),
        ("Égouttoir à vaisselle", {"Économique": 6, "Standard": 15, "Confort": 35}, False),
        ("Bouilloire", {"Économique": 12, "Standard": 30, "Confort": 65}, True),
        ("Plats de conservation", {"Économique": 8, "Standard": 25, "Confort": 55}, False),
        ("Mélangeur", {"Économique": 20, "Standard": 55, "Confort": 130}, True),
        ("Friteuse à air", {"Économique": 25, "Standard": 80, "Confort": 170}, True),
    ]},
    "Salon": {"partage": True, "elements": [
        ("Divan", {"Économique": 100, "Standard": 450, "Confort": 900}, False),
        ("Table basse", {"Économique": 0, "Standard": 60, "Confort": 150}, True),
        ("Télévision", {"Économique": 0, "Standard": 150, "Confort": 400}, True),
        ("Lampe", {"Économique": 15, "Standard": 45, "Confort": 90}, False),
        ("Tapis", {"Économique": 0, "Standard": 60, "Confort": 160}, True),
        ("Bibliothèque", {"Économique": 0, "Standard": 50, "Confort": 140}, True),
        ("Meuble télé", {"Économique": 20, "Standard": 70, "Confort": 160}, True),
        ("Rideaux", {"Économique": 12, "Standard": 35, "Confort": 80}, True),
        ("Fauteuil", {"Économique": 35, "Standard": 130, "Confort": 300}, True),
        ("Plantes et décoration", {"Économique": 8, "Standard": 30, "Confort": 70}, True),
    ]},
    "Salle de bain": {"partage": True, "elements": [
        ("Rideau de douche et anneaux", {"Économique": 15, "Standard": 30, "Confort": 55}, False),
        ("Tapis de bain", {"Économique": 10, "Standard": 25, "Confort": 45}, False),
        ("Rangement pharmacie", {"Économique": 0, "Standard": 40, "Confort": 110}, False),
        ("Poubelle", {"Économique": 8, "Standard": 18, "Confort": 35}, False),
        ("Serviettes et essentiels", {"Économique": 25, "Standard": 60, "Confort": 110}, False),
        ("Brosse et déboucheur", {"Économique": 5, "Standard": 12, "Confort": 25}, False),
        ("Trousse de premiers soins", {"Économique": 8, "Standard": 22, "Confort": 40}, False),
        ("Balance", {"Économique": 8, "Standard": 22, "Confort": 45}, True),
        ("Porte-serviettes", {"Économique": 8, "Standard": 25, "Confort": 55}, False),
    ]},
    "Entrée et rangement": {"partage": True, "elements": [
        ("Tapis d'entrée", {"Économique": 15, "Standard": 35, "Confort": 70}, False),
        ("Porte-manteaux", {"Économique": 0, "Standard": 30, "Confort": 80}, False),
        ("Rangement à chaussures", {"Économique": 0, "Standard": 35, "Confort": 90}, False),
        ("Aspirateur", {"Économique": 50, "Standard": 130, "Confort": 280}, False),
        ("Balai, vadrouille et produits de départ", {"Économique": 25, "Standard": 55, "Confort": 100}, False),
        ("Trousse d'outils de base", {"Économique": 15, "Standard": 45, "Confort": 95}, False),
        ("Multiprise et rallonge", {"Économique": 6, "Standard": 18, "Confort": 35}, False),
        ("Séchoir à linge", {"Économique": 10, "Standard": 28, "Confort": 55}, False),
        ("Bac de rangement", {"Économique": 6, "Standard": 18, "Confort": 40}, False),
        ("Fer et planche à repasser", {"Économique": 12, "Standard": 40, "Confort": 90}, True),
    ]},
}

# Les électroménagers : partagés (part de l'élève 50 %). La première
# ligne de chaque appareil est le 0 $ : inclus dans le logement ou
# buanderie de l'immeuble, selon l'annonce choisie en S2.
CATALOGUE_ELECTRO = [
    ("Réfrigérateur", {"Inclus dans le logement": 0, "Usagé": 300, "Neuf": 900}, False),
    ("Cuisinière", {"Inclus dans le logement": 0, "Usagé": 250, "Neuf": 800}, False),
    ("Laveuse", {"Buanderie de l'immeuble": 0, "Usagé": 300, "Neuf": 700}, False),
    ("Sécheuse", {"Buanderie de l'immeuble": 0, "Usagé": 300, "Neuf": 700}, False),
    ("Lave-vaisselle", {"Je m'en passe": 0, "Usagé": 250, "Neuf": 650}, True),
    ("Congélateur", {"Je m'en passe": 0, "Usagé": 180, "Neuf": 420}, True),
    ("Climatiseur portatif", {"Je m'en passe": 0, "Usagé": 150, "Neuf": 380}, True),
]


def _fmt_montant(valeur):
    return f"{float(valeur):,.2f}".replace(",", " ").replace(".", ",") + " $"


def choix_possibles(prix, optionnel):
    """Les choix d'un élément du catalogue : ses niveaux, plus
    « Je m'en passe » à 0 $ si l'élément est optionnel."""
    choix = dict(prix)
    if optionnel:
        choix.setdefault(LIBELLE_PASSE, 0)
    return choix


def elements_piece(piece):
    """Les éléments du catalogue pour une pièce (liste vide pour la
    chambre du coloc, qui n'a aucun prix)."""
    return (CATALOGUE_S3.get(piece) or {}).get("elements", [])


def s3_par_defaut():
    """Structure vide de la S3 : un niveau choisi par élément du
    catalogue, les électroménagers, la note sur la chambre du coloc
    et les 3 concessions de fin de section."""
    return {
        "estimation": None,
        "priorites": ["", "", ""],
        "choix": {piece: {} for piece in CATALOGUE_S3},
        "electro": {},
        "note_coloc": "",
        "concessions": [{"quoi": "", "explication": ""}
                         for _ in range(3)],
    }


def obtenir_s3(dossier):
    """La S3 du dossier, complétée par la structure vide si elle
    manque ou si elle vient de l'ancien modèle (articles libres) :
    dans ce cas, on repart du catalogue vide."""
    s3 = (dossier or {}).get("s3")
    if not isinstance(s3, dict) or not isinstance(s3.get("choix"), dict):
        return s3_par_defaut()
    defaut = s3_par_defaut()
    for cle, valeur in defaut.items():
        s3.setdefault(cle, valeur)
    for piece in CATALOGUE_S3:
        if not isinstance(s3["choix"].get(piece), dict):
            s3["choix"][piece] = {}
    if not isinstance(s3.get("electro"), dict):
        s3["electro"] = {}
    priorites = s3.get("priorites")
    if not isinstance(priorites, list):
        priorites = []
    priorites = [str(p or "") for p in priorites[:3]]
    while len(priorites) < 3:
        priorites.append("")
    s3["priorites"] = priorites
    if s3.get("estimation") is not None:
        try:
            s3["estimation"] = float(s3["estimation"])
        except (TypeError, ValueError):
            s3["estimation"] = None
    concessions = s3.get("concessions")
    if not isinstance(concessions, list):
        concessions = []
    while len(concessions) < 3:
        concessions.append({"quoi": "", "explication": ""})
    s3["concessions"] = [
        {"quoi": (c or {}).get("quoi", ""),
         "explication": (c or {}).get("explication", "")}
        for c in concessions[:3]]
    return s3


def enregistrer_s3(magasin, identifiant, s3):
    """Écrit la S3 dans le dossier stocké et retourne le dossier."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    dossier["s3"] = s3
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def _part(partage, prix):
    return float(prix) / 2 if partage else float(prix)


def totaux_piece(s3, piece):
    """(total des prix, part de l'élève) pour une pièce, selon les
    niveaux choisis dans le catalogue."""
    infos = CATALOGUE_S3.get(piece) or {}
    choix = (s3.get("choix") or {}).get(piece) or {}
    total = 0.0
    part = 0.0
    for nom, prix, optionnel in infos.get("elements", []):
        niveau = choix.get(nom)
        montant = choix_possibles(prix, optionnel).get(niveau)
        if montant is None:
            continue
        total += float(montant)
        part += _part(infos.get("partage", False), montant)
    return total, part


def totaux_electro(s3):
    """(total des électroménagers choisis, part de l'élève = 50 %)."""
    choix = s3.get("electro") or {}
    total = 0.0
    for nom, prix, _optionnel in CATALOGUE_ELECTRO:
        montant = prix.get(choix.get(nom))
        if montant is not None:
            total += float(montant)
    return total, total / 2


def total_installation(s3):
    """La part de l'élève pour toute l'installation : les 5 pièces
    facturables (la chambre du coloc coûte 0 $) + la part électro."""
    total = totaux_electro(s3)[1]
    for piece in CATALOGUE_S3:
        total += totaux_piece(s3, piece)[1]
    return _arrondir2(total)


def totaux_s3(s3):
    """Le détail de l'installation S3 : la part de l'élève par pièce,
    la part électroménagers et le total (comparé au plafond)."""
    pieces = {}
    for piece in CATALOGUE_S3:
        pieces[piece] = _arrondir2(totaux_piece(s3, piece)[1])
    return {"pieces": pieces,
            "electro_part": _arrondir2(totaux_electro(s3)[1]),
            "total": total_installation(s3)}


def compter_confort(s3):
    """Le nombre d'éléments au niveau Confort dans les pièces du
    catalogue (les électroménagers ne comptent pas)."""
    choix = (s3 or {}).get("choix") or {}
    total = 0
    for piece in CATALOGUE_S3:
        for niveau in (choix.get(piece) or {}).values():
            if niveau == "Confort":
                total += 1
    return total


def s3_manquants(s3):
    """Ce qu'il manque pour terminer la S3 (liste vide = complète).

    Il faut : un niveau choisi pour chaque élément du catalogue et
    chaque électroménager, le total de l'installation sous le
    entre le plancher de 1 800 $ et le plafond de 2 750 $ (part de
    l'élève), et les 3 concessions
    écrites et expliquées.
    """
    manques = []
    s3 = s3 or {}
    estimation = s3.get("estimation")
    if not estimation or float(estimation) <= 0:
        manques.append(
            "Avant de choisir : écris ton estimation du coût total "
            "de ton installation (ta part), avant de regarder les "
            "prix.")
    for i, priorite in enumerate(s3.get("priorites") or [], start=1):
        if not str(priorite or "").strip():
            manques.append(
                f"Priorité {i} : nomme une chose où tu ne veux pas "
                "couper, en tes mots.")
    choix = s3.get("choix") or {}
    for piece, infos in CATALOGUE_S3.items():
        manquants = [nom for nom, _p, _o in infos["elements"]
                     if not (choix.get(piece) or {}).get(nom)]
        if manquants:
            manques.append(
                f"{piece} : choisis un niveau pour "
                + ", ".join(manquants[:3])
                + ("..." if len(manquants) > 3 else "")
                + f" ({len(manquants)} élément"
                f"{'s' if len(manquants) > 1 else ''} sans choix).")
    choix_electro = s3.get("electro") or {}
    manquants_e = [nom for nom, _p, _o in CATALOGUE_ELECTRO
                   if not choix_electro.get(nom)]
    if manquants_e:
        manques.append(
            "Électroménagers : choisis une option pour "
            + ", ".join(manquants_e) + ".")
    nb_confort = compter_confort(s3)
    if nb_confort > MAX_CONFORT_S3:
        manques.append(
            f"Tu as {nb_confort} éléments au niveau Confort : "
            f"le maximum est de {MAX_CONFORT_S3} dans tout "
            "l'appartement. Baisse le niveau des autres, puis "
            "explique ton choix dans tes concessions.")
    total = total_installation(s3)
    if 0 < total < PLANCHER_INSTALLATION:
        manques.append(
            f"Ton installation coûte {_fmt_montant(total)} (ta part), "
            f"sous le plancher de "
            f"{_fmt_montant(PLANCHER_INSTALLATION)} : en dessous, "
            "l'appartement n'est pas vraiment équipé pour durer. "
            "Améliore le niveau de quelques éléments qui comptent "
            "pour toi.")
    if total > PLAFOND_INSTALLATION:
        manques.append(
            f"Ton installation coûte {_fmt_montant(total)} (ta part), "
            f"au-dessus du plafond de "
            f"{_fmt_montant(PLAFOND_INSTALLATION)} : baisse le niveau "
            "d'un élément ou laisse tomber un optionnel, puis "
            "explique ton choix dans tes concessions.")
    for i, concession in enumerate(s3.get("concessions") or [],
                                   start=1):
        if not (concession.get("quoi") or "").strip():
            manques.append(
                f"Concession {i} : nomme l'élément baissé de niveau "
                "ou laissé tomber.")
        elif not (concession.get("explication") or "").strip():
            manques.append(
                f"Concession {i} : explique pourquoi tu as fait ce "
                "choix, en tes mots.")
    return manques


# Tarif D d'Hydro-Québec au 1er avril 2026 (constantes.md, fidèle à la v1) :
# redevance d'accès 0,46154 $ par jour, calculée sur 30 jours ; tranche 1
# à 0,07065 $/kWh jusqu'à 1 200 kWh (40 kWh par jour) ; tranche 2 à
# 0,11142 $/kWh au-delà ; taxes de 14,975 %.
TARIF_D = {
    "acces_jour": 0.46154,
    "jours": 30,
    "tranche1_taux": 0.07065,
    "tranche1_max_kwh": 1200,
    "tranche2_taux": 0.11142,
    "taxes": 0.14975,
}
BAREME_KWH = {"petit": 1050, "moyen": 1350, "grand": 1700}
TAILLES_ELEC = ["petit", "moyen", "grand", "manuel"]


def _arrondir2(valeur):
    """Arrondi monétaire à 2 décimales, moitié vers le haut, comme le
    Math.round de la v1 (le round de Python descendrait 66,305 à 66,30
    alors que la référence des constantes est 66,31)."""
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(str(float(valeur))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP))


def s4_par_defaut():
    """Structure vide de la S4 (fidèle à la v1) : l'électricité (taille
    ou saisie manuelle des kWh), internet (prix pour l'appartement,
    partagé), le cellulaire et l'assurance (personnels)."""
    return {
        "electricite": {"taille": "", "kwh_manuel": None,
                        "estimation": None},
        "internet": {"fournisseur": "", "prix": None, "capture": ""},
        "cellulaire": {"fournisseur": "", "prix": None, "capture": ""},
        "assurance": {"compagnie": "", "prix": None},
        "explication_elec": "",
    }


def obtenir_s4(dossier):
    """La S4 du dossier, complétée par la structure vide si elle manque
    (les dossiers créés avant la S4 n'en ont pas)."""
    s4 = (dossier or {}).get("s4")
    if not isinstance(s4, dict):
        return s4_par_defaut()
    defaut = s4_par_defaut()
    for cle, valeur in defaut.items():
        s4.setdefault(cle, valeur)
        if isinstance(valeur, dict) and isinstance(s4[cle], dict):
            for sous_cle, sous_valeur in valeur.items():
                s4[cle].setdefault(sous_cle, sous_valeur)
    return s4


def enregistrer_s4(magasin, identifiant, s4):
    """Écrit la S4 dans le dossier stocké et retourne le dossier.
    L'estimation d'électricité, une fois posée, est VERROUILLÉE :
    aucun enregistrement ne peut la remplacer (demande de Mathieu,
    28 nov. 2026 : l'élève estime avant de voir le calcul et ne
    peut pas refaire son estimation à l'envers)."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    ancienne = obtenir_s4(dossier)["electricite"].get("estimation")
    if ancienne is not None:
        s4.setdefault("electricite", {})["estimation"] = ancienne
    dossier["s4"] = s4
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def resoudre_kwh(electricite):
    """La consommation mensuelle en kWh selon la taille choisie, ou la
    saisie manuelle (fidèle au resoudreKwh de la v1)."""
    elec = electricite or {}
    taille = elec.get("taille") or ""
    if taille == "manuel":
        return float(elec.get("kwh_manuel") or 0)
    if taille in BAREME_KWH:
        return float(BAREME_KWH[taille])
    return 0.0


def calculer_electricite(kwh):
    """Le calcul complet du tarif D, démarche comprise (fidèle au
    calculerElectricite de la v1, mêmes arrondis). La part est la
    moitié : l'électricité est un coût partagé avec le coloc."""
    k = max(0.0, float(kwh or 0))
    if k <= 0:
        return {"kwh": 0, "acces": 0.0, "tranche1_kwh": 0,
                "tranche1": 0.0, "tranche2_kwh": 0, "tranche2": 0.0,
                "sous_total": 0.0, "taxes": 0.0, "total": 0.0, "part": 0.0}
    acces_brut = TARIF_D["acces_jour"] * TARIF_D["jours"]
    t1_kwh = min(k, TARIF_D["tranche1_max_kwh"])
    t2_kwh = max(0.0, k - TARIF_D["tranche1_max_kwh"])
    t1_brut = t1_kwh * TARIF_D["tranche1_taux"]
    t2_brut = t2_kwh * TARIF_D["tranche2_taux"]
    sous_total = _arrondir2(acces_brut + t1_brut + t2_brut)
    total = _arrondir2(sous_total * (1 + TARIF_D["taxes"]))
    return {
        "kwh": int(k) if float(k).is_integer() else k,
        "acces": _arrondir2(acces_brut),
        "tranche1_kwh": int(t1_kwh) if float(t1_kwh).is_integer() else t1_kwh,
        "tranche1": _arrondir2(t1_brut),
        "tranche2_kwh": int(t2_kwh) if float(t2_kwh).is_integer() else t2_kwh,
        "tranche2": _arrondir2(t2_brut),
        "sous_total": sous_total,
        "taxes": _arrondir2(sous_total * TARIF_D["taxes"]),
        "total": total,
        "part": _arrondir2(total / 2),
    }


def totaux_s4(s4):
    """Les montants mensuels de la S4, en parts de l'élève : électricité
    et internet partagés à 50 %, cellulaire et assurance personnels.
    C'est ce qui sort de son compte chaque mois (base du budget S6)."""
    s4 = s4 or {}
    elec = calculer_electricite(resoudre_kwh(s4.get("electricite")))
    internet_total = float((s4.get("internet") or {}).get("prix") or 0)
    internet_part = _arrondir2(internet_total / 2)
    cellulaire = _arrondir2(float((s4.get("cellulaire") or {}).get("prix") or 0))
    assurance = _arrondir2(float((s4.get("assurance") or {}).get("prix") or 0))
    return {
        "electricite_total": elec["total"],
        "electricite_part": elec["part"],
        "internet_total": _arrondir2(internet_total),
        "internet_part": internet_part,
        "cellulaire": cellulaire,
        "assurance": assurance,
        "total_mensuel_part": _arrondir2(
            elec["part"] + internet_part + cellulaire + assurance),
    }


def s4_manquants(s4):
    """Ce qu'il manque pour terminer la S4 (fidèle aux contrôles de la
    v1 : taille d'électricité, captures internet et cellulaire)."""
    manques = []
    s4 = s4 or {}
    elec = s4.get("electricite") or {}
    if elec.get("estimation") is None:
        manques.append("Électricité : écris d'abord ton estimation "
                       "de ta part par mois. Elle débloque le reste "
                       "de la section et ne pourra plus être changée.")
    taille = elec.get("taille") or ""
    if not taille:
        manques.append("Électricité : choisis la taille de ton "
                       "appartement, le calcul du tarif D n'est pas fait.")
    elif taille == "manuel" and resoudre_kwh(elec) <= 0:
        manques.append("Électricité : ta saisie manuelle est à 0 kWh, "
                       "aucun calcul n'est possible.")
    if taille and resoudre_kwh(elec) > 0:
        if not (s4.get("explication_elec") or "").strip():
            manques.append("Électricité : explique l'écart entre ton "
                           "estimation et le résultat du calcul "
                           "(ou réponds à la question « et si »).")
    internet = s4.get("internet") or {}
    if not (internet.get("fournisseur") or "").strip():
        manques.append("Internet : écris le nom du fournisseur.")
    if not internet.get("prix"):
        manques.append("Internet : écris le prix mensuel pour l'appartement.")
    if not (internet.get("capture") or "").strip():
        manques.append("Internet : écris la référence de ta capture du forfait.")
    cellulaire = s4.get("cellulaire") or {}
    if not (cellulaire.get("fournisseur") or "").strip():
        manques.append("Cellulaire : écris le nom du fournisseur.")
    if not cellulaire.get("prix"):
        manques.append("Cellulaire : écris le prix mensuel de ton forfait.")
    if not (cellulaire.get("capture") or "").strip():
        manques.append("Cellulaire : écris la référence de ta capture du forfait.")
    assurance = s4.get("assurance") or {}
    if not (assurance.get("compagnie") or "").strip():
        manques.append("Assurance habitation : écris le nom de la compagnie.")
    if not assurance.get("prix"):
        manques.append("Assurance habitation : écris le prix mensuel.")
    return manques


def nom_section(code_section):
    for code, nom in SECTIONS:
        if code == code_section:
            return nom
    return code_section


def section_courante(dossier):
    """Première section pas encore terminée, ou None si tout est fait."""
    progression = (dossier or {}).get("progression", {})
    for code, _ in SECTIONS:
        if progression.get(code) != "fait":
            return code
    return None


def definir_progression(magasin, identifiant, code_section, etat):
    """Met à jour l'état d'une section dans le dossier stocké, et le retourne."""
    if code_section not in [c for c, _ in SECTIONS]:
        raise ValueError(f"Section inconnue : {code_section}")
    if etat not in ("a_faire", "en_cours", "fait"):
        raise ValueError(f"État inconnu : {etat}")
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    dossier.setdefault("progression", {})[code_section] = etat
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


# --------------------------------------------------------------------- métier
def inscrire(magasin, prenom, nom, groupe, cas_numero,
             mot_de_passe, confirmation):
    """Inscription d'un élève. Retourne un dict ok / message / identifiant."""
    def refus(message):
        return {"ok": False, "message": message, "identifiant": None}

    if not (prenom or "").strip() or not (nom or "").strip():
        return refus("Écris ton prénom et ton nom de famille.")
    if groupe not in GROUPES:
        return refus("Choisis ton groupe dans la liste.")
    try:
        cas = int(cas_numero)
    except (TypeError, ValueError):
        return refus("Ce numéro de cas n'existe pas : vérifie le numéro pigé en classe.")
    profil = profil_par_numero(cas)
    if profil is None:
        return refus("Ce numéro de cas n'existe pas : vérifie le numéro pigé en classe.")
    if len(mot_de_passe or "") < LONGUEUR_MIN_MOT_DE_PASSE:
        return refus("Ton mot de passe est trop court : il faut au moins "
                     f"{LONGUEUR_MIN_MOT_DE_PASSE} caractères.")
    if mot_de_passe != confirmation:
        return refus("Les deux mots de passe ne sont pas pareils. "
                     "Écris le même mot de passe deux fois.")

    identifiant = identifiant_pour(prenom, nom, groupe)
    nom_norm = nom_normalise_complet(prenom, nom)
    for autre in magasin.comptes_par_nom_norm(nom_norm):
        if autre["groupe"] == groupe:
            return refus("Tu as déjà un compte. Va dans « Je me connecte ».")
    if magasin.cas_pris(groupe, cas):
        return refus("Ce cas est déjà pris dans ton groupe, vérifie ton numéro.")

    compte = {
        "identifiant": identifiant,
        "nom_affiche": nom_affiche(prenom, nom),
        "nom_norm": nom_norm,
        "groupe": groupe,
        "cas_numero": cas,
        "mdp_hash": hacher_mot_de_passe(mot_de_passe),
        "cree_le": maintenant_str(),
    }
    magasin.creer_compte(compte)
    magasin.sauvegarder_dossier(identifiant, nouveau_dossier(profil))
    return {"ok": True, "message": "Ton compte est créé. Bienvenue dans ton appart!",
            "identifiant": identifiant}


def connecter(magasin, prenom, nom, mot_de_passe):
    """Connexion. Retourne un dict ok / message / compte / dossier."""
    nom_norm = nom_normalise_complet(prenom, nom)
    candidats = magasin.comptes_par_nom_norm(nom_norm)
    if not candidats:
        return {"ok": False,
                "message": "On ne trouve pas ton compte. Vérifie ton nom, "
                           "ou inscris-toi si c'est ta première fois.",
                "compte": None, "dossier": None}
    for compte in candidats:
        if verifier_mot_de_passe(mot_de_passe, compte["mdp_hash"]):
            dossier = magasin.charger_dossier(compte["identifiant"])
            return {"ok": True, "message": "Bon retour dans ton appart!",
                    "compte": compte, "dossier": dossier}
    return {"ok": False, "message": MESSAGE_MAUVAIS_MOT_DE_PASSE,
            "compte": None, "dossier": None}


def reinitialiser_mot_de_passe(magasin, identifiant, nouveau_mot_de_passe):
    """Réinitialisation par le prof (fonction testable, interface en phase P3)."""
    if len(nouveau_mot_de_passe or "") < LONGUEUR_MIN_MOT_DE_PASSE:
        return False, ("Le nouveau mot de passe est trop court : il faut "
                       f"au moins {LONGUEUR_MIN_MOT_DE_PASSE} caractères.")
    if magasin.compte_par_identifiant(identifiant) is None:
        return False, "Compte introuvable."
    ok = magasin.maj_mdp_hash(identifiant, hacher_mot_de_passe(nouveau_mot_de_passe))
    if ok:
        revoquer_jeton_session(magasin, identifiant)
    return (True, "Mot de passe réinitialisé.") if ok else (False, "Échec de la réinitialisation.")


# ---------------------------------------------------------------- S5
# Fidèle à la v1 (src/outil-template.html) : transport {mode, cout,
# justification} ; menus de 7 jours x 4 repas, chaque repas {nom,
# ingredients: [{nom, prix, portionsAchat, portionsUtilisees}]}.
# Coût d'un ingrédient : prix x portions utilisées / portions de l'achat.

JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi",
         "Dimanche"]
TYPES_REPAS = [("dejeuner", "Déjeuner"), ("diner", "Dîner"),
               ("souper", "Souper"), ("collations", "Collations")]
MODES_TRANSPORT = {
    "a-pied": "À pied",
    "velo": "Vélo",
    "autobus-sttr": "Autobus STTR",
    "auto": "Auto",
}
REPERE_STTR = 81.0
FOURCHETTE_EPICERIE = (120.0, 190.0)


def _repas_vide():
    return {"nom": "", "ingredients": []}


def s5_par_defaut():
    return {
        "estimations": {"epicerie_semaine": None, "transport_mois": None},
        "explications": {"epicerie": "", "transport": ""},
        "transport": {"mode": "", "cout": None, "justification": ""},
        "menus": [
            {"jour": jour,
             **{code: _repas_vide() for code, _ in TYPES_REPAS}}
            for jour in JOURS
        ],
    }


def obtenir_s5(dossier):
    """S5 du dossier, avec migration à la volée si elle manque ou si un
    jour / un repas manque (dossiers créés avant la S5)."""
    s5 = dossier.get("s5")
    if not isinstance(s5, dict):
        s5 = s5_par_defaut()
        dossier["s5"] = s5
        return s5
    if not isinstance(s5.get("transport"), dict):
        s5["transport"] = {"mode": "", "cout": None, "justification": ""}
    if not isinstance(s5.get("estimations"), dict):
        s5["estimations"] = {"epicerie_semaine": None,
                             "transport_mois": None}
    else:
        s5["estimations"].setdefault("epicerie_semaine", None)
        s5["estimations"].setdefault("transport_mois", None)
    if not isinstance(s5.get("explications"), dict):
        s5["explications"] = {"epicerie": "", "transport": ""}
    else:
        s5["explications"].setdefault("epicerie", "")
        s5["explications"].setdefault("transport", "")
    menus = s5.get("menus")
    if not isinstance(menus, list) or len(menus) != len(JOURS):
        s5["menus"] = s5_par_defaut()["menus"]
        return s5
    for i, jour in enumerate(JOURS):
        if not isinstance(menus[i], dict):
            menus[i] = {"jour": jour,
                        **{c: _repas_vide() for c, _ in TYPES_REPAS}}
            continue
        menus[i]["jour"] = jour
        for code, _ in TYPES_REPAS:
            repas = menus[i].get(code)
            if not isinstance(repas, dict):
                menus[i][code] = _repas_vide()
            else:
                repas.setdefault("nom", "")
                if not isinstance(repas.get("ingredients"), list):
                    repas["ingredients"] = []
    return s5


def enregistrer_s5(magasin, identifiant, s5):
    """Écrit la S5 dans le dossier et le sauvegarde. Renvoie le dossier.
    Les deux estimations (épicerie, transport), une fois posées,
    sont VERROUILLÉES, comme celle de la S4 (28 nov. 2026)."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError("Dossier introuvable pour " + str(identifiant))
    anciennes = obtenir_s5(dossier).get("estimations") or {}
    nouvelles = s5.setdefault("estimations", {})
    for cle in ("epicerie_semaine", "transport_mois"):
        if anciennes.get(cle) is not None:
            nouvelles[cle] = anciennes[cle]
    dossier["s5"] = s5
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def cout_ingredient(ligne):
    """Coût réel d'un ingrédient : prix x portions utilisées / portions
    de l'achat (arrondi au cent, comme la v1). Sans portions d'achat,
    on prend les portions utilisées ; sans portion utilisée, 0."""
    if not ligne:
        return 0.0
    prix = float(ligne.get("prix") or 0)
    pa = float(ligne.get("portionsAchat") or 0)
    pu = float(ligne.get("portionsUtilisees") or 0)
    if pa <= 0:
        pa = pu if pu > 0 else 1.0
    if pu <= 0:
        return 0.0
    return _arrondir2(prix * pu / pa)


def calculer_epicerie(menus):
    """Totaux de la semaine type : achats inscrits (prix bruts),
    nourriture utilisée (au prorata des portions), part de l'élève
    (50 %) et part mensuelle (semaine x 4,33)."""
    achats = 0.0
    utilisee = 0.0
    for jour in menus or []:
        if not isinstance(jour, dict):
            continue
        for code, _ in TYPES_REPAS:
            repas = jour.get(code) or {}
            for ligne in repas.get("ingredients") or []:
                if not isinstance(ligne, dict):
                    continue
                achats += float(ligne.get("prix") or 0)
                utilisee += cout_ingredient(ligne)
    achats = _arrondir2(achats)
    utilisee = _arrondir2(utilisee)
    semaine_part = _arrondir2(utilisee / 2)
    return {
        "achats_totale": achats,
        "semaine_utilisee": utilisee,
        "semaine_part": semaine_part,
        "mois_part": _arrondir2(semaine_part * 4.33),
        "mois_total": _arrondir2(utilisee * 4.33),
    }


def s5_manquants(s5):
    """Ce qui manque pour déclarer la S5 terminée, dans l'ordre de la
    page : transport, puis les menus (règles de la v1 : aucune case de
    repas vide, chaque repas a ses ingrédients chiffrés avec portions,
    jamais de prix à 0 $)."""
    manques = []
    estimations = (s5 or {}).get("estimations") or {}
    explications = (s5 or {}).get("explications") or {}
    if estimations.get("epicerie_semaine") is None:
        manques.append("Épicerie : avant de planifier, estime le coût "
                       "d'une semaine d'épicerie pour 2 personnes. "
                       "Ton estimation se verrouille et débloque le "
                       "reste de la section.")
    if estimations.get("transport_mois") is None:
        manques.append("Transport : avant de choisir, estime combien "
                       "te déplacer te coûtera par mois. Ton estimation "
                       "se verrouille et débloque le reste de la "
                       "section.")
    if not (explications.get("epicerie") or "").strip():
        manques.append("Épicerie : explique l'écart entre ton "
                       "estimation et le total de ta semaine type "
                       "(ou réponds à la question « et si »).")
    if not (explications.get("transport") or "").strip():
        manques.append("Transport : explique l'écart entre ton "
                       "estimation et le coût de la passe choisie "
                       "(ou réponds à la question « et si »).")
    transport = (s5 or {}).get("transport") or {}
    if not (transport.get("mode") or ""):
        manques.append("Le mode de transport n'est pas choisi.")
    repas_vides, sans_ingredients, prix_zero, portions = [], [], [], []
    for jour in (s5 or {}).get("menus") or []:
        if not isinstance(jour, dict):
            continue
        for code, libelle in TYPES_REPAS:
            repas = jour.get(code) or {}
            etiquette = f"{jour.get('jour', '?')} · {libelle.lower()}"
            if not (repas.get("nom") or "").strip():
                repas_vides.append(etiquette)
                continue
            lignes = [l for l in repas.get("ingredients") or []
                      if isinstance(l, dict)
                      and ((l.get("nom") or "").strip()
                           or (l.get("prix") or 0) > 0)]
            if not lignes:
                sans_ingredients.append(etiquette)
                continue
            for l in lignes:
                nom = (l.get("nom") or "?").strip()
                if (l.get("nom") or "").strip() and not (l.get("prix") or 0):
                    prix_zero.append(f"{etiquette} : {nom}")
                pa = l.get("portionsAchat") or 0
                pu = l.get("portionsUtilisees") or 0
                if pa < 1:
                    portions.append(f"{etiquette} : portions de l'achat "
                                    f"manquantes pour « {nom} »")
                elif pu > pa:
                    portions.append(f"{etiquette} : plus de portions "
                                    f"utilisées qu'achetées pour « {nom} »")
                elif pu <= 0:
                    portions.append(f"{etiquette} : aucune portion "
                                    f"utilisée pour « {nom} »")
    if repas_vides:
        manques.append(
            f"{len(repas_vides)} case(s) de repas encore vide(s) "
            f"(aucune ne peut rester vide) : "
            + " ; ".join(repas_vides[:3])
            + (" ; ..." if len(repas_vides) > 3 else ""))
    if sans_ingredients:
        manques.append(
            f"{len(sans_ingredients)} repas sans aucun ingrédient : "
            + " ; ".join(sans_ingredients[:3])
            + (" ; ..." if len(sans_ingredients) > 3 else ""))
    if prix_zero:
        manques.append("Prix à 0 $ : " + " ; ".join(prix_zero[:3])
                       + (" ; ..." if len(prix_zero) > 3 else ""))
    if portions:
        manques.append("Portions à vérifier : " + " ; ".join(portions[:3])
                       + (" ; ..." if len(portions) > 3 else ""))
    return manques


def _montants_section(dossier, code):
    """Les montants mensuels qu'une section alimente, calculés sur son
    contenu actuel. Sert d'instantané à la complétion."""
    try:
        if code == "S2":
            s2 = obtenir_s2(dossier)
            choix = s2.get("choix")
            annonces = s2.get("annonces") or []
            if choix is not None and 0 <= int(choix) < len(annonces):
                loyer = float(annonces[int(choix)].get("loyer") or 0)
                if loyer > 0:
                    return {"loyer_total": loyer,
                            "loyer_part": _arrondir2(loyer / 2)}
            return {}
        if code == "S3":
            t = totaux_s3(dossier.get("s3") or s3_par_defaut())
            return {"installation": float(t["total"])}
        if code == "S4":
            t = totaux_s4(obtenir_s4(dossier))
            return {"elec_part": t["electricite_part"],
                    "internet_part": t["internet_part"],
                    "cellulaire": t["cellulaire"],
                    "assurance": t["assurance"]}
        if code == "S5":
            s5 = obtenir_s5(dossier)
            t = calculer_epicerie(s5["menus"])
            cout = s5["transport"].get("cout")
            return {"epicerie_mois_part": t["mois_part"],
                    "transport": float(cout) if cout else 0.0}
        if code == "S6":
            s6 = obtenir_s6(dossier)
            return {"plus_gros_poste": s6.get("plus_gros_poste") or ""}
    except Exception:
        return {}
    return {}


def journaliser_connexion(magasin, identifiant, mode):
    """Consigne une connexion de l'élève dans le journal de bord de
    son dossier : la preuve, pour l'enseignant et les parents, des
    moments où l'élève s'est connecté (demande de Mathieu,
    28 nov. 2026). Au plus une entrée par tranche de 15 minutes
    (les rafraîchissements ne noient pas le journal), et on garde
    les 300 dernières entrées. Le journal commence le jour de sa
    mise en service : il ne dit rien des connexions d'avant."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        return
    journal = dossier.get("connexions")
    if not isinstance(journal, list):
        journal = []
    maintenant = datetime.now(TZ)
    if journal:
        try:
            derniere = datetime.strptime(
                journal[-1]["quand"], "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=TZ)
            if (maintenant - derniere).total_seconds() < 900:
                return
        except Exception:
            pass
    journal.append({"quand": maintenant.strftime("%Y-%m-%d %H:%M:%S"),
                    "mode": mode})
    dossier["connexions"] = journal[-300:]
    magasin.sauvegarder_dossier(identifiant, dossier)


def resume_connexions(dossier):
    """(nombre, première, dernière) des connexions consignées d'un
    dossier ; (0, None, None) si le journal est vide."""
    journal = (dossier or {}).get("connexions")
    if not isinstance(journal, list) or not journal:
        return 0, None, None
    return (len(journal), journal[0].get("quand"),
            journal[-1].get("quand"))


def marquer_section_faite(magasin, identifiant, code_section):
    """Marque la section terminée ET consigne sa complétion : la date
    réelle et un instantané de ses montants, dans le dossier même.
    Aucune date imposée : l'élève avance à son rythme (les jalons
    ont été retirés le 28 novembre 2026, à sa demande)."""
    if code_section not in [c for c, _ in SECTIONS]:
        raise ValueError(f"Section inconnue : {code_section}")
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    dossier.setdefault("progression", {})[code_section] = "fait"
    completions = dossier.setdefault("completions", {})
    precedente = completions.get(code_section) or {}
    completions[code_section] = {
        "date": precedente.get("date") or _date.today().isoformat(),
        "montants": _montants_section(dossier, code_section),
    }
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


# --- Journal du prof (console) ---

def _paie_profil(profil):
    profil = profil or {}
    return (float(profil.get("revenu_net_mensuel") or 0)
            + float(profil.get("autre_revenu_mensuel") or 0)
            + float(profil.get("aide_parents_mensuelle") or 0))


def consigner_prof(magasin, texte, aujourdhui=None):
    if aujourdhui is None:
        aujourdhui = _date.today()
    elif isinstance(aujourdhui, str):
        aujourdhui = _date.fromisoformat(aujourdhui)
    journal = magasin.charger_dossier("__journal_prof") or \
        {"type": "journal_prof", "entrees": []}
    journal.setdefault("entrees", []).append(
        {"date": aujourdhui.isoformat(), "texte": texte})
    magasin.sauvegarder_dossier("__journal_prof", journal)


def lire_journal_prof(magasin):
    journal = magasin.charger_dossier("__journal_prof") or {}
    return list(journal.get("entrees") or [])


def s6_par_defaut():
    return {"estimation_solde": None, "explication_ecart": "",
            "plus_gros_poste": "", "ajustement": "",
            "justification": "", "imprevu_numero": None,
            "imprevu_montant": None, "imprevu_explication": ""}


def obtenir_s6(dossier):
    s6 = (dossier or {}).get("s6")
    if not isinstance(s6, dict):
        return s6_par_defaut()
    defaut = s6_par_defaut()
    for cle, valeur in defaut.items():
        s6.setdefault(cle, valeur)
    return s6


# Carte d'imprévu intégrée à la plateforme pour un cas précis :
# l'élève la reçoit dans le jeu plutôt que de la piger en classe.
# Clé : le numéro du cas. La carte 31 a été créée le 30 novembre
# 2026 pour le cas 31 (Charlot), qui essaie le jeu avant les
# autres ; son texte est identique à la carte papier remise
# à Mathieu. Les autres cas n'ont pas de carte intégrée : leurs
# élèves pigent une carte papier en classe et l'inscrivent.
CARTE_IMPREVU_PAR_CAS = {
    31: {"numero": 31, "titre": "Bicyclette à réparer",
         "texte": "La chaîne de ta bicyclette casse et la roue "
                  "arrière est voilée. C'est ton moyen de "
                  "transport pour te rendre au cégep et à ton "
                  "travail, alors la réparation ne peut pas "
                  "attendre.",
         "montant": 215.0, "type": "Coût personnel"},
}


def carte_imprevu_pour_cas(numero_cas):
    """La carte d'imprévu intégrée au cas, ou None s'il n'en a pas."""
    try:
        return CARTE_IMPREVU_PAR_CAS.get(int(numero_cas))
    except (TypeError, ValueError):
        return None


def enregistrer_s6(magasin, identifiant, s6):
    """Écrit la S6. L'estimation du solde, une fois posée, est
    VERROUILLÉE, comme celles des S4 et S5 (28 nov. 2026)."""
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    ancienne = obtenir_s6(dossier).get("estimation_solde")
    if ancienne is not None:
        s6["estimation_solde"] = ancienne
    dossier["s6"] = s6
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def revenus_mensuels(profil):
    """Les revenus mensuels du profil : paie nette + aide des
    parents + autre revenu."""
    return _arrondir2(float(profil["revenu_net_mensuel"])
                      + float(profil["aide_parents_mensuelle"])
                      + float(profil["autre_revenu_mensuel"]))


def budget_mensuel(dossier, profil):
    """Le budget assemblé par l'application à partir des sections
    S2 à S5 : le mois type (chaque poste en part de l'élève), le
    premier mois (loyer complet à l'entrée + installation) et
    l'année (solde mensuel x 12). C'est la base de la S6."""
    loyer = float(loyer_choisi(obtenir_s2(dossier)) or 0)
    loyer_part = _arrondir2(loyer / 2)
    t4 = totaux_s4(obtenir_s4(dossier))
    s5 = obtenir_s5(dossier)
    epicerie = calculer_epicerie(s5["menus"])
    transport = float((s5.get("transport") or {}).get("cout") or 0)
    postes = [
        ("Loyer", loyer_part),
        ("Électricité", t4["electricite_part"]),
        ("Internet", t4["internet_part"]),
        ("Cellulaire", t4["cellulaire"]),
        ("Assurance habitation", t4["assurance"]),
        ("Épicerie", epicerie["mois_part"]),
        ("Transport", _arrondir2(transport)),
    ]
    total_depenses = _arrondir2(sum(m for _n, m in postes))
    revenus = revenus_mensuels(profil)
    solde = _arrondir2(revenus - total_depenses)
    installation = total_installation(obtenir_s3(dossier))
    premier_mois = _arrondir2(loyer + installation
                              + (total_depenses - loyer_part))
    return {
        "postes": postes,
        "total_depenses": total_depenses,
        "revenus": revenus,
        "solde_mensuel": solde,
        "installation": installation,
        "loyer_total": _arrondir2(loyer),
        "premier_mois_sorties": premier_mois,
        "solde_annuel": _arrondir2(solde * 12),
        "epargne_depart": float(profil["epargne_depart"]),
    }


def s6_manquants(s6, budget):
    """Ce qu'il manque pour terminer la S6 : l'estimation du solde,
    l'explication de l'écart, le plus gros poste identifié et, si
    le budget est déficitaire, un ajustement choisi et justifié."""
    manques = []
    s6 = s6 or {}
    if s6.get("estimation_solde") is None:
        manques.append("Estime d'abord ton solde mensuel (ce qu'il "
                       "te restera à la fin d'un mois type). Ton "
                       "estimation se verrouille et débloque le "
                       "budget.")
    if not (s6.get("explication_ecart") or "").strip():
        manques.append("Explique l'écart entre ton estimation et le "
                       "budget calculé par l'application.")
    if not (s6.get("plus_gros_poste") or "").strip():
        manques.append("Identifie ton plus gros poste de dépense.")
    if not s6.get("imprevu_numero"):
        manques.append("Inscris le numéro de ta carte d'imprévu "
                       "pigée en classe.")
    if not s6.get("imprevu_montant"):
        manques.append("Inscris le montant de ton imprévu.")
    if not (s6.get("imprevu_explication") or "").strip():
        manques.append("Explique comment tu absorberais ton "
                       "imprévu : d'où vient l'argent, et ce que "
                       "ça change à ton solde.")
    if budget and budget.get("solde_mensuel", 0) < 0:
        if not (s6.get("ajustement") or "").strip():
            manques.append("Ton budget est déficitaire : choisis un "
                           "ajustement concret pour le rééquilibrer.")
        if not (s6.get("justification") or "").strip():
            manques.append("Justifie ton ajustement : pourquoi ce "
                           "choix-là, et qu'est-ce qu'il change ?")
    return manques


# --- S7 : la réflexion, le mot de la fin ---

def s7_par_defaut():
    return {"appris": "", "decision_couteuse": "", "conseil": ""}


def obtenir_s7(dossier):
    s7 = (dossier or {}).get("s7")
    if not isinstance(s7, dict):
        return s7_par_defaut()
    defaut = s7_par_defaut()
    for cle, valeur in defaut.items():
        s7.setdefault(cle, valeur)
    return s7


def enregistrer_s7(magasin, identifiant, s7):
    dossier = magasin.charger_dossier(identifiant)
    if dossier is None:
        raise ValueError(f"Dossier introuvable : {identifiant}")
    dossier["s7"] = s7
    magasin.sauvegarder_dossier(identifiant, dossier)
    return dossier


def s7_manquants(s7):
    manques = []
    if not (s7.get("appris") or "").strip():
        manques.append("ce que l'argent t'a appris")
    if not (s7.get("decision_couteuse") or "").strip():
        manques.append("ta décision la plus coûteuse")
    if not (s7.get("conseil") or "").strip():
        manques.append("ton conseil à ton moi de mars")
    return manques
