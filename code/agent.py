import os, re, json
from types import SimpleNamespace as NS
from dotenv import load_dotenv
from outils import FONCTIONS, SCHEMAS
load_dotenv()

MODELE = "openai/gpt-oss-120b"
CONSIGNE_AGENT = """Tu es l'assistant de réclamations d'une société de livraison.
Utilise les outils pour répondre avec des faits, jamais de mémoire.
Si le numéro de colis manque, demande-le au client, n'invente rien.
Si la question ne concerne pas la livraison, dis poliment que tu ne peux pas aider."""

MOTS_DEMANDE_RECLAMATION = ["réclamation", "reclamation", "ouvre", "ouvrir",
                            "crée", "créer", "cree", "signaler", "signale"]

def executer_outil(nom, arguments, demande):
    if nom not in FONCTIONS:
        return {"erreur": f"outil inconnu : {nom}"}
    if nom == "creer_reclamation" and not any(
            m in demande.lower() for m in MOTS_DEMANDE_RECLAMATION):
        return {"erreur": "action non demandée par le client"}   # garde dans le CODE
    try:
        return FONCTIONS[nom](**arguments)
    except TypeError:
        return {"erreur": "arguments manquants ou invalides"}

def _llm_simule(messages, schemas):
    if messages[-1]["role"] == "tool":
        return NS(content="Résultat : " + messages[-1]["content"], tool_calls=None)
    demande = messages[1]["content"]
    t = demande.lower()
    m = re.search(r"TN\d{4}", demande)

    if any(w in t for w in ("frais", "prix", "coût", "cout", "tarif")):
        poids = re.search(r"(\d+(?:[.,]\d+)?)\s*kg", t)
        dest = next((d for d in ("tunis", "sfax", "sousse", "gabès", "gabes")
                     if d in t), None)
        if poids and dest:
            appel = NS(id="call_1", function=NS(
                name="calculer_frais",
                arguments=json.dumps({"poids_kg": float(poids.group(1).replace(",", ".")),
                                      "destination": dest})))
            return NS(content=None, tool_calls=[appel])

    if m and any(w in t for w in MOTS_DEMANDE_RECLAMATION):
        appel = NS(id="call_1", function=NS(
            name="creer_reclamation",
            arguments=json.dumps({"numero_colis": m.group(0), "motif": demande.strip()})))
        return NS(content=None, tool_calls=[appel])

    if m:
        appel = NS(id="call_1", function=NS(
            name="suivre_colis", arguments=json.dumps({"numero_colis": m.group(0)})))
        return NS(content=None, tool_calls=[appel])
    return NS(content="Pouvez-vous me donner votre numéro de colis ?", tool_calls=None)

def _llm_reel(messages, schemas, modele):
    from groq import Groq
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    r = client.chat.completions.create(
        model=modele, temperature=0.0, messages=messages,
        tools=schemas, tool_choice="auto")
    return r.choices[0].message

def appel_llm(messages, schemas, modele):
    if os.getenv("MODE", "simule") == "simule":
        return _llm_simule(messages, schemas)
    return _llm_reel(messages, schemas, modele)

def message_assistant(msg):
    out = {"role": "assistant", "content": msg.content}
    if msg.tool_calls:
        out["tool_calls"] = [{"id": a.id, "type": "function",
                              "function": {"name": a.function.name,
                                           "arguments": a.function.arguments}}
                             for a in msg.tool_calls]
    return out

def executer_agent(demande, modele=MODELE, schemas=SCHEMAS, max_tours=5):
    messages = [{"role": "system", "content": CONSIGNE_AGENT},
                {"role": "user", "content": demande}]
    appels = []
    for tour in range(1, max_tours + 1):
        msg = appel_llm(messages, schemas, modele)
        messages.append(message_assistant(msg))
        if not msg.tool_calls:
            return {"reponse": (msg.content or "").strip(), "appels": appels,
                    "tours": tour, "abandon": False}
        for appel in msg.tool_calls:
            try:
                arguments = json.loads(appel.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = {}
                resultat = {"erreur": "arguments illisibles (JSON invalide)"}
            else:
                resultat = executer_outil(appel.function.name, arguments, demande)
            appels.append({"outil": appel.function.name,
                           "arguments": arguments, "resultat": resultat})
            messages.append({"role": "tool", "tool_call_id": appel.id,
                             "content": json.dumps(resultat, ensure_ascii=False)})
    return {"reponse": "", "appels": appels, "tours": max_tours, "abandon": True}