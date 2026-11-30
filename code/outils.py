import re
from donnees import COLIS, TARIF_KG, RECLAMATIONS

def suivre_colis(numero_colis):
    if not re.fullmatch(r"TN\d{4}", str(numero_colis)):
        return {"erreur": "numéro de colis invalide (format TN1234)"}
    colis = COLIS.get(numero_colis)
    if colis is None:
        return {"erreur": "colis inconnu"}
    return {"numero_colis": numero_colis, **colis}

ALIAS_DESTINATION = {"gabes": "gabès", "tunis": "tunis", "sfax": "sfax",
                     "sousse": "sousse"}

def calculer_frais(poids_kg, destination):
    dest = str(destination).strip().lower()
    dest = ALIAS_DESTINATION.get(dest, dest)
    tarif = TARIF_KG.get(dest)
    if tarif is None:
        return {"erreur": "destination inconnue"}
    try:
        poids = float(poids_kg)
    except (TypeError, ValueError):
        return {"erreur": "poids invalide"}
    if poids <= 0:
        return {"erreur": "poids invalide"}
    return {"frais_dt": round(3 + tarif * poids, 2)}

def creer_reclamation(numero_colis, motif):
    if suivre_colis(numero_colis).get("erreur"):
        return {"erreur": "colis introuvable, réclamation impossible"}
    RECLAMATIONS.append({"colis": numero_colis, "motif": motif})
    return {"reclamation_id": f"R{len(RECLAMATIONS):04d}", "statut": "créée"}

FONCTIONS = {"suivre_colis": suivre_colis,
             "calculer_frais": calculer_frais,
             "creer_reclamation": creer_reclamation}

def schema(nom, description, proprietes, requis):
    return {"type": "function", "function": {
        "name": nom, "description": description,
        "parameters": {"type": "object", "properties": proprietes,
                       "required": requis}}}

NUMERO = {"type": "string",
          "description": "Numéro du colis, format TN suivi de 4 chiffres, ex. TN1003"}

SCHEMAS = [
    schema("suivre_colis",
           "Donne le statut d'un colis et son nombre de jours depuis l'envoi. "
           "À utiliser pour toute question sur où est un colis ou son retard.",
           {"numero_colis": NUMERO}, ["numero_colis"]),
    schema("calculer_frais",
           "Calcule les frais d'expédition en dinars selon le poids et la "
           "destination. À utiliser pour toute question de prix d'envoi.",
           {"poids_kg": {"type": "number", "description": "Poids en kg, supérieur à 0"},
            "destination": {"type": "string", "description": "Ville : Tunis, Sfax, Sousse ou Gabès"}},
           ["poids_kg", "destination"]),
    schema("creer_reclamation",
           "Ouvre une réclamation officielle pour un colis. À utiliser "
           "UNIQUEMENT si le client demande explicitement d'ouvrir une réclamation.",
           {"numero_colis": NUMERO,
            "motif": {"type": "string", "description": "Motif en une phrase"}},
           ["numero_colis", "motif"]),
]