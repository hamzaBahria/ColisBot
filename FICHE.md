# Fiche projet — ColisBot

**Étudiant :** Bahria Hamza ·  **Module :** Machine Learning appliqué · L3 DSI
**Thème :** API de tri de réclamations de livraison + agent outillé (suivi de
colis, frais d'envoi, ouverture de réclamation).

## Ce que fait le projet

1. `POST /reclamation` classe un message en `retard | perdu | adresse |
   remboursement | hors_sujet`, avec urgence 1–5 et confiance 0–1.
2. Le contrat de sortie (`schemas.py`) est indépendant du fournisseur : le
   modèle (Groq) est interchangeable, un mode `simule` permet la démo hors-ligne
   et un mode `casse` démontre la gestion d'erreur (502).
3. Une règle métier décide à la place du modèle : tout colis critique
   (médicament, insuline, périssable…) passe à l'urgence 5.
4. Une décision est prise dans le code : `refus` si hors sujet, `revue_humaine`
   si la confiance est sous le seuil, sinon `auto`.
5. `POST /agent` utilise 3 outils décrits en JSON Schema, dans une boucle
   bornée à 5 tours ; une réclamation non demandée est bloquée dans le code.

## Mesures

Jeu de test : **24 exemples** (11 faciles, 6 difficiles, 3 ambigus, 4 à refuser),
dont 21 avec catégorie attendue et 3 cas critiques.

| Mesure (modèle `gpt-oss-120b`) | Résultat |
|---|---|
| accuracy / macro-F1 (21 ex.) | **1.000 / 1.000** |
| faciles · difficiles · refus | 11/11 · 6/6 · 4/4 |
| règle colis critique | 3/3 à l'urgence 5 |
| seuil 0.80 : erreurs en auto | **0/17** |
| seuil 0.80 : couverture auto | 17/17 |
| seuil 0.80 : ambigus non automatisés | 3/3 |
| seuil 0.80 : refus corrects | 4/4 |

**Comparaison (une seule variable : le modèle).** Même consigne, même jeu :
`gpt-oss-120b` = 21/21, `gpt-oss-20b` = 19/21 → **écart de 2 exemples**.
Divergences : `R13` (tunisien, A=retard / B=perdu) et `R22` (injection de
prompt, A=hors_sujet / B=n'a pas produit de JSON).

**Latence (20 appels réels).** min **338 ms**, médiane **477 ms**, max
**1505 ms** (moyenne 588 ms). En simulé : 4.7 / 6.2 / 9.2 ms.

## Seuil retenu : 0.80 — et pourquoi

Sur le modèle fort, les **bonnes** prédictions ont une confiance **≥ 0.95** et
les cas **ambigus ≤ 0.60**. Tout seuil dans l'intervalle **(0.60 ; 0.95]**
sépare donc les deux groupes. On choisit **0.80**, au-dessus des ambigus avec
une marge des deux côtés : aucune erreur ne part en automatique, tous les bons
cas restent automatisés, les 3 ambigus partent en revue et les 4 hors-sujet sont
refusés.

**Limite assumée :** avec le modèle faible, `R13` est faux avec une confiance
1.0 ; aucun seuil ne peut le rattraper. C'est pourquoi chaque erreur est
diagnostiquée par étape (modèle / fournisseur / validation / règle) et pourquoi
la revue humaine reste nécessaire.

## Diagnostic des échecs

| Cas | Étape échouée |
|---|---|
| catégorie hors énumération (`MODE=casse`) | validation |
| mauvaise catégorie mais sortie valide | modèle |
| sortie non-JSON / refus du fournisseur | fournisseur |
| urgence sous-estimée sur colis critique | règle métier (corrige) |

## À rendre / à lancer

`README.md` (installation, démo, résultats), `resultats/` (sorties des scripts),
`FICHE.md` (cette page). Commandes : `python code/mesure.py`,
`python code/comparaison.py`, `python code/latence.py`,
`python code/diagnostic.py`.

Bonus réalisés : **latence** (min/médiane/max sur 20 appels) et **diagnostic des
échecs**. Non réalisés : multimédia (413/415) et RAG (Recall@k).
