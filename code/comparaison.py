import argparse
import json
import os
import time

from fournisseur import analyser

CATS = ["retard", "perdu", "adresse", "remboursement", "hors_sujet"]
RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SORTIE = []


def p(ligne=""):
    print(ligne)
    SORTIE.append(ligne)


def categorie_modele(texte, modele, essais=4):
    """Retourne (catégorie, raison d'échec éventuelle)."""
    for i in range(essais):
        try:
            brut = analyser(texte, modele=modele)
            cat = str(brut.get("categorie", "")).strip().lower()
            if cat not in CATS:
                return "invalide", "catégorie hors énumération"
            return cat, None
        except Exception as exc:  # noqa: BLE001 - quota, réseau...
            message = str(exc)
            if "json_validate_failed" in message or "Failed to generate JSON" in message:
                return "invalide", "refus de génération (sortie non-JSON)"
            if i < essais - 1:
                attente = 8 * (i + 1)
                print(f"    (attente {attente}s : {type(exc).__name__})")
                time.sleep(attente)
    return "invalide", "erreur répétée côté fournisseur"


def evaluer(data, modele):
    lignes = []
    for e in data:
        obtenu, raison = categorie_modele(e["texte"], modele)
        lignes.append({"id": e["id"], "attendu": e["categorie"],
                       "obtenu": obtenu, "ok": obtenu == e["categorie"],
                       "raison": raison})
        time.sleep(0.25)  # respecter les limites de débit Groq
    return lignes


def main():
    ap = argparse.ArgumentParser(
        description="Compare deux modèles en ne changeant QUE le modèle.")
    ap.add_argument("--modele-a", default=os.getenv("MODELE_FORT", "openai/gpt-oss-120b"))
    ap.add_argument("--modele-b", default=os.getenv("MODELE_FAIBLE", "openai/gpt-oss-20b"))
    args = ap.parse_args()
    if args.modele_a == args.modele_b:
        raise SystemExit("Les deux modèles doivent être différents.")
    if os.getenv("MODE", "simule") != "reel":
        p("ATTENTION : MODE != reel ; en simulé, le modèle choisi est ignoré.")

    chemin = os.path.join(RACINE, "data", "test_set.json")
    with open(chemin, encoding="utf-8") as f:
        data = [e for e in json.load(f) if e["categorie"] is not None]

    p(f"Comparaison sur {len(data)} exemples — une seule variable : le modèle")
    p(f"A = {args.modele_a}")
    p(f"B = {args.modele_b}\n")

    lignes_a = evaluer(data, args.modele_a)
    lignes_b = evaluer(data, args.modele_b)
    ca = sum(x["ok"] for x in lignes_a)
    cb = sum(x["ok"] for x in lignes_b)

    p(f"{args.modele_a} : {ca}/{len(data)} corrects")
    p(f"{args.modele_b} : {cb}/{len(data)} corrects")
    ecart = ca - cb
    if ecart == 0:
        p("écart = 0 exemple")
    else:
        favori = args.modele_a if ecart > 0 else args.modele_b
        p(f"écart = {abs(ecart)} exemple(s) en faveur de {favori}")

    types = {}
    for e, a, b in zip(data, lignes_a, lignes_b):
        t = e["type"]
        types.setdefault(t, [0, 0, 0])
        types[t][0] += 1
        types[t][1] += a["ok"]
        types[t][2] += b["ok"]
    p("\npar type        : n | A corrects | B corrects")
    for t, (n, x, y) in types.items():
        p(f"{t:<15} : {n:>2} | {x:>10} | {y:>10}")

    diff = [(e, a, b) for e, a, b in zip(data, lignes_a, lignes_b) if a["ok"] != b["ok"]]
    p(f"\nexemples où les modèles divergent ({len(diff)}) :")
    if not diff:
        p("  aucun")
    for e, a, b in diff:
        detail = ""
        if a["raison"]:
            detail += f" [A: {a['raison']}]"
        if b["raison"]:
            detail += f" [B: {b['raison']}]"
        p(f"  {e['id']} attendu={e['categorie']:<13} "
          f"A={a['obtenu']:<13} B={b['obtenu']:<13}{detail} | {e['texte'][:45]}")

    doubles = [(e, a, b) for e, a, b in zip(data, lignes_a, lignes_b)
               if not a["ok"] and not b["ok"]]
    p(f"\ncas difficiles ratés par les DEUX modèles ({len(doubles)}) :")
    if not doubles:
        p("  aucun")
    for e, a, b in doubles:
        p(f"  {e['id']} attendu={e['categorie']} A={a['obtenu']} B={b['obtenu']} "
          f"| {e['texte'][:45]}")

    os.makedirs(os.path.join(RACINE, "resultats"), exist_ok=True)
    with open(os.path.join(RACINE, "resultats", "comparaison.txt"),
              "w", encoding="utf-8") as f:
        f.write("\n".join(SORTIE))
    with open(os.path.join(RACINE, "resultats", "comparaison.json"),
              "w", encoding="utf-8") as f:
        json.dump({"modele_a": args.modele_a, "modele_b": args.modele_b,
                   "corrects_a": ca, "corrects_b": cb, "total": len(data),
                   "ecart": ecart, "details": {"a": lignes_a, "b": lignes_b}},
                  f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
