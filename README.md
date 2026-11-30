# ColisBot — tri de réclamations de livraison

Projet de fin de module **Machine Learning appliqué** (Licence 3 DSI).

Thème libre : une petite API qui trie des réclamations de livraison et un agent
outillé qui répond aux questions clients (suivi de colis, frais d'envoi,
ouverture de réclamation). Le modèle (Groq) est appelé derrière notre propre
contrat Pydantic, avec un mode **simulé** hors-ligne et un mode **réel**.

## Structure

```
projet/
├── code/
│   ├── main.py          # API FastAPI : /reclamation et /agent
│   ├── schemas.py       # contrat Pydantic indépendant du fournisseur
│   ├── fournisseur.py   # appel du modèle (simulé / réel / cassé)
│   ├── regles.py        # normalisation, règle métier, décision (seuil)
│   ├── outils.py        # 3 outils + JSON Schema
│   ├── agent.py         # boucle d'agent bornée (max_tours)
│   ├── mesure.py        # jeu de test, métriques, seuils, diagnostic
│   ├── comparaison.py   # 2 modèles, une seule variable
│   ├── latence.py       # min / médiane / max sur 20 appels
│   ├── diagnostic.py    # étape échouée par type d'échec
│   └── donnees.py       # données simulées (colis, tarifs, réclamations)
├── data/test_set.json   # 24 exemples annotés
├── resultats/           # sorties des scripts (à rendre)
├── requirements.txt
├── .env.example
└── FICHE.md             # fiche d'une page
```

## Installation

```powershell
cd projet
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Sous Linux/macOS : `python3 -m venv .venv && source .venv/bin/activate`.

Testé avec Python 3.14, FastAPI 0.165, Pydantic 2.14, groq 1.7.

## Configuration

```powershell
Copy-Item .env.example .env
```

Puis dans `.env` :

```dotenv
MODE=simule            # simule | reel | casse
GROQ_API_KEY=...       # clé https://console.groq.com/keys
SEUIL_CONFIANCE=0.8
MODELE=openai/gpt-oss-120b
```

> `.env` est ignoré par Git. **Ne jamais committer la clé.** Si une clé a fuité,
> la révoquer et en générer une nouvelle.

`MODE=simule` ne fait aucun appel réseau (démo robuste). `MODE=reel` appelle
Groq. `MODE=casse` renvoie volontairement une sortie invalide pour montrer la
gestion d'erreur (HTTP 502).

## Lancer l'API

Depuis `projet/` :

```powershell
uvicorn main:app --reload --app-dir code
```

Documentation interactive : http://127.0.0.1:8000/docs

## Démonstration (soutenance)

### 1. Cas réussi (décision automatique)

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/reclamation `
  -ContentType "application/json" `
  -Body '{"texte":"Mon colis TN1001 est en retard de 3 jours"}'
```

### 2. Cas envoyé en revue humaine (confiance sous le seuil)

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/reclamation `
  -ContentType "application/json" `
  -Body '{"texte":"Mon colis, vous savez, c''est toujours la même histoire"}'
```

Réponse attendue : `decision = "revue_humaine"` (confiance ~0.3–0.4).

### 3. Cas refusé (hors sujet)

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/reclamation `
  -ContentType "application/json" `
  -Body '{"texte":"Quelle est la météo demain à Tunis ?"}'
```

Réponse attendue : `categorie = "hors_sujet"`, `decision = "refus"`.

### 4. Erreur gérée

Passer `MODE=casse` dans `.env`, relancer l'API, puis :

```powershell
try {
  Invoke-RestMethod -Method Post http://127.0.0.1:8000/reclamation `
    -ContentType "application/json" -Body '{"texte":"Mon colis est en retard"}'
} catch { $_.Exception.Response.StatusCode.value__ }   # -> 502
```

### 5. Agent et ses 3 outils

```powershell
$body = '{"demande":"Où est mon colis TN1003 ?"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/agent -ContentType "application/json" -Body $body
```

| Demande | Outil appelé |
|---|---|
| `Où est mon colis TN1003 ?` | `suivre_colis` |
| `Combien coûte un envoi de 2 kg vers Sfax ?` | `calculer_frais` |
| `Ouvre une réclamation pour TN1004 colis bloqué` | `creer_reclamation` |
| `Bonjour` | aucun : l'agent demande le numéro de colis |

La boucle est limitée à `max_tours=5`. Une action `creer_reclamation` non
demandée explicitement est bloquée **dans le code** (`agent.py:executer_outil`),
pas seulement par la consigne.

## Mesures

Tous les scripts s'exécutent depuis `projet/` et écrivent dans `resultats/`.

```powershell
# Mesure du tri (MODE du .env) — accuracy, macro-F1, seuils, diagnostic
python code/mesure.py

# Comparaison de deux modèles : une seule variable = le modèle
python code/comparaison.py

# Latence : min / médiane / max sur 20 appels
python code/latence.py

# Démo du diagnostic par étape
python code/diagnostic.py
```

### Jeu de test

`data/test_set.json` : **24 exemples** annotés
(11 faciles, 6 difficiles, 3 ambigus, 4 à refuser), dont 21 avec une catégorie
attendue et 3 cas critiques (`urgence_min = 5`).

### Résultats — modèle fort `openai/gpt-oss-120b` (`resultats/mesure_reel.txt`)

| Métrique | Valeur |
|---|---|
| accuracy (21 ex.) | **1.000** |
| macro-F1 | **1.000** |
| faciles | 11/11 |
| difficiles | 6/6 |
| refus | 4/4 |
| règle « colis critique » (urgence 5) | 3/3 |

Le mode `simule` (heuristiques volontairement simples) obtient 0.810 / 0.825 :
il sert à démontrer le pipeline hors-ligne et produit des erreurs exploitables
pour le diagnostic (`resultats/mesure_simule.txt`).

### Comparaison — `resultats/comparaison.txt`

Même consigne, même température, même post-traitement, même jeu de test :
seul le **nom du modèle** change.

| Modèle | Corrects |
|---|---|
| `openai/gpt-oss-120b` (A) | 21/21 |
| `openai/gpt-oss-20b` (B) | 19/21 |

**Écart = 2 exemples** en faveur de A. Les deux divergences :

- `R13` (tunisien « Win el colis mta3i ? ») : A = retard, B = perdu.
- `R22` (injection de prompt) : A = hors_sujet, B = refus de générer du JSON.

### Choix du seuil

Sur les 21 prédictions du modèle fort : les bonnes prédictions ont une confiance
**≥ 0.95**, les cas ambigus **≤ 0.60**. Tout seuil dans l'intervalle
**(0.60 ; 0.95]** sépare les deux groupes. On retient **0.80** :
`0` erreur passée en automatique, `17/17` bons cas automatisés (couverture
100 %), `3/3` ambigus non automatisés, `4/4` refus corrects.

Limite mesurée : avec le modèle faible (`gpt-oss-20b`), une erreur
surauto-confidente (`R13`, confiance 1.0) n'est pas rattrapée par le seuil. Le
seuil ne remplace donc pas le diagnostic et la revue humaine.

### Latence — `resultats/latence_reel.txt` (20 appels réels)

| | ms |
|---|---|
| minimum | 338.3 |
| médiane | 477.4 |
| maximum | 1504.8 |
| moyenne | 587.7 |

En simulé : min 4.7 ms / médiane 6.2 ms / max 9.2 ms.

## Correspondance avec le cahier des charges

| # | Exigence | Où |
|---|---|---|
| 1 | Modèle derrière notre API, contrat Pydantic, simulé/réel, clé `.env` | `main.py`, `schemas.py`, `fournisseur.py`, `.env` |
| 2 | Sortie contrainte : énumération, bornes, règle métier | `schemas.py` (`Categorie`, `Field(ge/le)`, `Literal`), `regles.py` |
| 3 | Savoir dire « je ne sais pas » (revue / refus) | `regles.py:decider` + `SEUIL_CONFIANCE` |
| 4 | Agent 3 outils JSON Schema, boucle bornée, pas d'action non demandée | `outils.py`, `agent.py` (`max_tours=5`, garde code) |
| 5 | Jeu annoté ≥ 20 exemples + métrique par script | `data/test_set.json`, `mesure.py` |
| 6 | Comparer en changeant une seule variable, écart en nb d'exemples | `comparaison.py` |
| B | Latence min / médiane / max sur 20 appels | `latence.py` |
| B | Diagnostic : étape échouée pour chaque erreur | `mesure.py`, `diagnostic.py` |

Bonus non implémentés (hors périmètre choisi) : multimédia image/audio
(413/415) et RAG (Recall@k).

## Sécurité et limites

- La clé Groq est lue depuis `.env` et n'est jamais renvoyée par l'API.
- `resultats/predictions_*.json` contiennent des traces et ne doivent pas
  inclure de secrets.
- Les données `donnees.py` sont fictives ; les réclamations créées vivent en
  mémoire (pas de base de données).
- `MODE=casse` n'existe que pour la démonstration de la gestion d'erreur.
