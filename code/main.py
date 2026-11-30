from fastapi import FastAPI, HTTPException
from pydantic import ValidationError
from schemas import ReclamationIn, ReclamationOut, AgentIn
from fournisseur import analyser
from regles import normaliser, appliquer_regles, decider
from agent import executer_agent

app = FastAPI(title="ColisBot")

@app.post("/reclamation", response_model=ReclamationOut)
def trier(rec: ReclamationIn):
    try:
        brut = normaliser(analyser(rec.texte))
        brut = appliquer_regles(rec.texte, brut)
        brut = decider(brut)
        return ReclamationOut(**brut)
    except (ValidationError, KeyError, ValueError):
        raise HTTPException(status_code=502, detail="Réponse du modèle invalide")

@app.post("/agent")
def agent(req: AgentIn):
    return executer_agent(req.demande)