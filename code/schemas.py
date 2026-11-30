from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field

class Categorie(str, Enum):
    retard = "retard"
    perdu = "perdu"
    adresse = "adresse"
    remboursement = "remboursement"
    hors_sujet = "hors_sujet"

class ReclamationIn(BaseModel):
    texte: str = Field(min_length=3, max_length=2000)

class ReclamationOut(BaseModel):
    categorie: Categorie
    urgence: int = Field(ge=1, le=5)
    confiance: float = Field(ge=0.0, le=1.0)
    decision: Literal["auto", "revue_humaine", "refus"] = "auto"
    regle_appliquee: str | None = None

class AgentIn(BaseModel):
    demande: str = Field(min_length=3, max_length=2000)