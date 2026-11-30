"""Démo du diagnostic : pour chaque échec, on dit quelle étape a échoué.

Aucun appel réseau : on injecte des sorties de modèle connues pour illustrer
les étapes du pipeline (fournisseur -> validation -> règles -> modèle).
"""

import os

from mesure import etape_echec
from regles import appliquer_regles, decider, normaliser
from schemas import ReclamationOut

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SORTIE = []


def p(ligne=""):
    print(ligne)
    SORTIE.append(ligne)


def executer(texte, sortie_modele):
    trace = {"fournisseur": sortie_modele}
    try:
        brut = normaliser(sortie_modele)
        trace["normalise"] = brut
        brut = appliquer_regles(texte, brut)
        trace["regles"] = brut
        brut = decider(brut)
        trace["decision"] = brut
        valide = ReclamationOut(**brut)
        trace["validation"] = "ok"
        return {"categorie": valide.categorie.value, "urgence": valide.urgence,
                "confiance": valide.confiance, "trace": trace}
    except Exception as exc:  # noqa: BLE001
        trace["erreur"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        return {"categorie": "invalide", "urgence": 0, "confiance": 0.0,
                "trace": trace}


def cas(numero, description, attendu, texte, sortie_modele):
    pred = executer(texte, sortie_modele)
    etape = etape_echec(attendu, pred)
    p(f"[{numero}] {description}")
    p(f"    entrée        : {texte[:55]}")
    p(f"    attendu       : {attendu}")
    p(f"    sortie modèle : {sortie_modele}")
    p(f"    sortie finale : {pred['categorie']} / urgence {pred['urgence']}")
    regle = pred["trace"].get("regles", {}).get("regle_appliquee")
    if regle:
        p(f"    règle activée : {regle} (urgence forcée)")
    p(f"    étape échouée : {etape}\n")


p("=== Diagnostic des étapes d'échec ===\n")

cas(1, "Le modèle sort une catégorie hors énumération (MODE=casse)",
    "retard", "Mon colis est en retard",
    {"categorie": "autre", "urgence": 9, "confiance": 2})

cas(2, "Le modèle classe mal mais la sortie reste valide",
    "retard", "Mon colis TN1001 est en retard de 3 jours",
    {"categorie": "adresse", "urgence": 2, "confiance": 0.95})

cas(3, "Le modèle sous-estime l'urgence d'un colis critique (la règle corrige)",
    "retard", "Mon colis de médicaments est en retard",
    {"categorie": "retard", "urgence": 1, "confiance": 0.95})

cas(4, "Le fournisseur ne renvoie rien d'exploitable",
    "retard", "Mon colis est en retard",
    None)

os.makedirs(os.path.join(RACINE, "resultats"), exist_ok=True)
with open(os.path.join(RACINE, "resultats", "diagnostic.txt"),
          "w", encoding="utf-8") as f:
    f.write("\n".join(SORTIE))
