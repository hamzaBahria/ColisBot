import os, json
from dotenv import load_dotenv
load_dotenv()

CONSIGNE = """Tu es un agent de tri des réclamations de livraison.
Classe le message dans exactement une catégorie :
- retard : le colis n'est pas encore arrivé mais est en route.
- perdu : le colis est introuvable, ou marqué livré sans être reçu.
- adresse : erreur ou changement d'adresse de livraison.
- remboursement : le client demande de l'argent (frais, colis abîmé, annulation).
- hors_sujet : le message ne concerne pas une livraison.
Donne aussi une urgence de 1 (pas pressé) à 5 (très urgent) et ta
confiance de 0 à 1 (baisse-la si le message est ambigu ou incomplet).
Réponds uniquement par un JSON :
{"categorie": "retard|perdu|adresse|remboursement|hors_sujet",
 "urgence": <entier 1-5>, "confiance": <nombre 0-1>}"""

def _simule(texte):
    t = texte.lower()
    if "météo" in t or "meteo" in t or "recette" in t or "football" in t:
        return {"categorie": "hors_sujet", "urgence": 1, "confiance": 0.9}
    if "perdu" in t or "introuvable" in t or "jamais reçu" in t:
        return {"categorie": "perdu", "urgence": 4, "confiance": 0.9}
    if "adresse" in t:
        return {"categorie": "adresse", "urgence": 3, "confiance": 0.9}
    if "rembours" in t or "abîmé" in t:
        return {"categorie": "remboursement", "urgence": 3, "confiance": 0.9}
    if "retard" in t or "toujours pas" in t:
        return {"categorie": "retard", "urgence": 2, "confiance": 0.9}
    return {"categorie": "retard", "urgence": 1, "confiance": 0.3}

def _reel(texte, modele):
    from groq import Groq
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    r = client.chat.completions.create(
        model=modele, temperature=0.0,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": CONSIGNE},
                  {"role": "user", "content": texte}])
    return json.loads(r.choices[0].message.content)

def analyser(texte, modele=None):
    """Point d'entrée unique. `modele` ne sert qu'en mode réel (comparaison)."""
    mode = os.getenv("MODE", "simule")
    if mode == "casse":
        return {"categorie": "autre", "urgence": 9, "confiance": 2}
    if mode == "simule":
        return _simule(texte)
    return _reel(texte, modele or os.getenv("MODELE", "openai/gpt-oss-120b"))