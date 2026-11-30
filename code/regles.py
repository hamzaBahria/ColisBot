import os
from dotenv import load_dotenv
load_dotenv()
SEUIL = float(os.getenv("SEUIL_CONFIANCE", "0.7"))

MOTS_CRITIQUES = ["médicament", "medicament", "insuline", "périssable",
                  "perissable", "alimentaire", "surgelé"]

def normaliser(brut):
    """Nettoie ce que le modèle a renvoyé (casse, espaces) avant validation."""
    brut = dict(brut)
    brut["categorie"] = str(brut.get("categorie", "")).strip().lower()
    return brut

def appliquer_regles(texte, brut):
    """Règle métier : le code décide à la place du modèle."""
    brut = dict(brut)
    t = texte.lower()
    if any(m in t for m in MOTS_CRITIQUES):
        brut["urgence"] = 5
        brut["regle_appliquee"] = "colis_critique"
    return brut

def decider(brut, seuil=None):
    seuil = SEUIL if seuil is None else seuil
    brut = dict(brut)
    if brut["categorie"] == "hors_sujet":
        brut["decision"] = "refus"
    elif float(brut["confiance"]) < seuil:
        brut["decision"] = "revue_humaine"
    else:
        brut["decision"] = "auto"
    return brut