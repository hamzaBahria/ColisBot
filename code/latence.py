import argparse
import os
import statistics
import time
import warnings

warnings.filterwarnings(
    "ignore", message="Using `httpx` with `starlette.testclient`.*")

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

TEXTES = [
    "Mon colis TN1001 est en retard de 3 jours",
    "Le colis est marqué livré mais je ne l'ai jamais reçu",
    "Je veux changer mon adresse de livraison",
    "Je veux être remboursé, le colis est arrivé abîmé",
    "Mon colis de médicaments est en retard",
    "Quelle est la météo demain à Tunis ?",
    "Mon colis n'est toujours pas arrivé, il devait venir lundi",
    "Remboursez-moi les frais de livraison, j'ai annulé ma commande",
]


def main():
    ap = argparse.ArgumentParser(
        description="Mesure la latence de /reclamation sur N appels.")
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()
    mode = os.getenv("MODE", "simule")

    client = TestClient(app)
    client.post("/reclamation", json={"texte": TEXTES[0]})  # échauffement, non compté

    durees, erreurs = [], 0
    for i in range(args.n):
        texte = TEXTES[i % len(TEXTES)]
        debut = time.perf_counter()
        reponse = client.post("/reclamation", json={"texte": texte})
        duree = (time.perf_counter() - debut) * 1000
        if reponse.status_code == 200:
            durees.append(duree)
        else:
            erreurs += 1

    if not durees:
        print("Aucun appel réussi.")
        return

    durees.sort()
    mini = durees[0]
    mediane = statistics.median(durees)
    maxi = durees[-1]
    moyenne = statistics.mean(durees)

    lignes = [
        f"MODE = {mode} | {len(durees)} appels réussis | {erreurs} erreur(s) | "
        f"NORME = min / médiane / max (guide)",
        "",
        f"minimum : {mini:.1f} ms",
        f"médiane : {mediane:.1f} ms",
        f"maximum : {maxi:.1f} ms",
        f"moyenne : {moyenne:.1f} ms",
    ]
    print("\n".join(lignes))

    racine = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    os.makedirs(os.path.join(racine, "resultats"), exist_ok=True)
    with open(os.path.join(racine, "resultats", f"latence_{mode}.txt"),
              "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))


if __name__ == "__main__":
    main()
