import argparse
import json
import os
import time

from fournisseur import analyser
from regles import SEUIL, appliquer_regles, decider, normaliser
from schemas import ReclamationOut

CATS = ["retard", "perdu", "adresse", "remboursement", "hors_sujet"]
SEUILS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.96]
RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MODE = os.getenv("MODE", "simule")
SORTIE = []


def p(ligne=""):
    print(ligne)
    SORTIE.append(ligne)


def predire(texte, modele=None):
    """Rejoue chaque étape et garde une trace pour diagnostiquer les échecs."""
    trace = {}
    for essai in range(3):
        try:
            brut = analyser(texte, modele=modele)
            trace["fournisseur"] = dict(brut)
            norm = normaliser(brut)
            trace["normalise"] = dict(norm)
            reg = appliquer_regles(texte, norm)
            trace["regles"] = dict(reg)
            dec = decider(reg)
            trace["decision"] = dict(dec)
            valide = ReclamationOut(**dec)
            trace["validation"] = "ok"
            return {
                "categorie": valide.categorie.value,
                "urgence": valide.urgence,
                "confiance": valide.confiance,
                "decision": valide.decision,
                "trace": trace,
            }
        except Exception as exc:  # noqa: BLE001 - on trace puis on réessaie
            trace["erreur"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            if essai < 2:
                time.sleep(3 * (essai + 1))
    return {
        "categorie": "invalide",
        "urgence": 0,
        "confiance": 0.0,
        "decision": "refus",
        "trace": trace,
    }


def etape_echec(attendu, pred):
    """Répond à « quelle étape a échoué ? » pour une erreur donnée."""
    trace = pred.get("trace", {})
    if pred["categorie"] == "invalide":
        if "ValidationError" in trace.get("erreur", ""):
            return "validation (sortie hors énumération / bornes)"
        return "fournisseur (exception, aucune sortie exploitable)"
    brute = trace.get("fournisseur") or {}
    cat_brute = str(brute.get("categorie", "")).strip().lower()
    if cat_brute not in CATS:
        return "validation (catégorie hors énumération)"
    if pred["categorie"] != attendu:
        if cat_brute == attendu:
            return "règle métier (a écrasé la catégorie)"
        return "modèle (mauvaise classification)"
    return "aucune (prédiction correcte)"


def f1_macro(vrais, preds, classes):
    scores = []
    for c in classes:
        tp = sum(1 for v, q in zip(vrais, preds) if v == c and q == c)
        fp = sum(1 for v, q in zip(vrais, preds) if v != c and q == c)
        fn = sum(1 for v, q in zip(vrais, preds) if v == c and q != c)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        scores.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return sum(scores) / len(scores)


def main():
    ap = argparse.ArgumentParser(description="Mesure le tri des réclamations.")
    ap.add_argument("--modele", default=None,
                    help="Modèle réel à évaluer (défaut : MODELE du .env)")
    args = ap.parse_args()

    chemin = os.path.join(RACINE, "data", "test_set.json")
    with open(chemin, encoding="utf-8") as f:
        data = json.load(f)
    preds = [predire(e["texte"], args.modele) for e in data]

    modele_affiche = args.modele or os.getenv("MODELE", "openai/gpt-oss-120b")
    p(f"MODE = {MODE} | modèle = {modele_affiche} | {len(data)} exemples")

    # 1. Classification
    avec_cat = [(e, pr) for e, pr in zip(data, preds) if e["categorie"] is not None]
    vrais = [e["categorie"] for e, _ in avec_cat]
    pred_c = [pr["categorie"] for _, pr in avec_cat]
    acc = sum(v == c for v, c in zip(vrais, pred_c)) / len(vrais)
    p(f"\n== 1. Classification ({len(vrais)} exemples avec catégorie) ==")
    p(f"accuracy : {acc:.3f}   macro-F1 : {f1_macro(vrais, pred_c, CATS):.3f}")
    for t in ("facile", "difficile", "refus"):
        sous = [(v, c) for (e, _), v, c in zip(avec_cat, vrais, pred_c) if e["type"] == t]
        p(f"  {t:<10}: {sum(v == c for v, c in sous)}/{len(sous)}")

    erreurs = [((e, pr), v, c) for (e, pr), v, c in zip(avec_cat, vrais, pred_c)
               if v != c]
    p(f"erreurs : {len(erreurs)}")
    for (e, pr), v, c in erreurs:
        p(f"  {e['id']} attendu={v} prédit={c} confiance={pr['confiance']} "
          f"| étape échouée = {etape_echec(v, pr)} | {e['texte'][:55]}")

    # 2. Règle métier
    regles = [(e, pr) for e, pr in zip(data, preds) if "urgence_min" in e]
    ok = sum(pr["urgence"] >= e["urgence_min"] for e, pr in regles)
    p(f"\n== 2. Règle métier (colis critiques) ==\nurgence = 5 : {ok}/{len(regles)}")

    # 3. Seuil de confiance
    normaux = [(e, pr) for e, pr in zip(data, preds) if e["type"] in ("facile", "difficile")]
    ambigus = [(e, pr) for e, pr in zip(data, preds) if e["type"] == "ambigu"]
    refus = [(e, pr) for e, pr in zip(data, preds) if e["type"] == "refus"]
    p("\n== 3. Seuil de confiance ==")
    p("seuil | erreurs en auto | corrects en revue | couverture auto | ambigus non auto | refus corrects")
    for s in SEUILS:
        def dec(pr):
            return decider(dict(pr), s)["decision"]

        err_auto = sum(pr["categorie"] != e["categorie"] and dec(pr) == "auto"
                       for e, pr in normaux)
        corr_h = sum(pr["categorie"] == e["categorie"] and dec(pr) == "revue_humaine"
                     for e, pr in normaux)
        auto = sum(dec(pr) == "auto" for e, pr in normaux)
        amb = sum(dec(pr) != "auto" for e, pr in ambigus)
        ref = sum(dec(pr) == "refus" for e, pr in refus)
        p(f"{s:<5} | {err_auto}/{len(normaux)} | {corr_h}/{len(normaux)} | "
          f"{auto}/{len(normaux)} | {amb}/{len(ambigus)} | {ref}/{len(refus)}")

    # 3.b Justification du seuil à partir des mesures
    conf_correctes = [pr["confiance"] for e, pr in normaux if pr["categorie"] == e["categorie"]]
    conf_ambigues = [pr["confiance"] for e, pr in ambigus]
    if conf_correctes and conf_ambigues:
        mini, maxi = min(conf_correctes), max(conf_ambigues)
        p("\n-- Justification du seuil --")
        p(f"confiance des bonnes prédictions : min = {mini:.2f}")
        p(f"confiance des cas ambigus        : max = {maxi:.2f}")
        if maxi < mini:
            p(f"intervalle sûr = ({maxi:.2f}, {mini:.2f}] : tout seuil ici sépare les deux groupes")
            p(f"seuil retenu = {SEUIL:.2f} (dans l'intervalle, marge au-dessus des ambigus)")
        else:
            p("pas de séparation nette : le seuil ne suffit pas seul, garder la revue humaine")
        p(f"seuil utilisé par l'API : {SEUIL:.2f} (variable SEUIL_CONFIANCE)")

    os.makedirs(os.path.join(RACINE, "resultats"), exist_ok=True)
    suffixe = MODE if not args.modele else f"{MODE}_{args.modele.replace('/', '-')}"
    with open(os.path.join(RACINE, "resultats", f"mesure_{suffixe}.txt"),
              "w", encoding="utf-8") as f:
        f.write("\n".join(SORTIE))
    with open(os.path.join(RACINE, "resultats", f"predictions_{suffixe}.json"),
              "w", encoding="utf-8") as f:
        json.dump(preds, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
