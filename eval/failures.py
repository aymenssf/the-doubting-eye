"""Audit the fixed recheck against actual vision errors without unblinding review cases."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

from app.vision.data import load, mask, rows
from app.vision.inference import Predictor, annotated, recheck


def load_results(name):
    return json.loads(Path(f"artifacts/test/{name}/records.json").read_text())


def triptych(engine, row, output):
    im = load(row)
    p = engine(im)
    gt = np.asarray(mask(row)) > 0
    views = [im, annotated(im, gt), annotated(im, p)]
    if len(row["observations"]) > 1:
        zoom, _ = recheck(engine, im, p, "zoom")
        views.append(annotated(im, zoom))
    w, h = im.size
    out = Image.new("RGB", (len(views) * (w + 8) - 8, h), "#142331")
    for j, image in enumerate(views):
        out.paste(image, (j * (w + 8), 0))
    out.save(output)
    return int(gt.sum()), int((gt & (p >= 0.5)).sum())


def report():
    engine = Predictor("fp32")
    hidden = {r["sha256"] for r in rows("cases")}
    fixed = load_results("fp32-fixed")
    errors = [
        r
        for r in fixed
        if r["sha256"] not in hidden and (r["observations"][0]["score"] >= 0.5) != bool(r["label"])
    ]
    # Include the strongest misses of each type, then fill to ten.
    fp = sorted([r for r in errors if not r["label"]], key=lambda r: -r["observations"][0]["score"])
    fn = sorted([r for r in errors if r["label"]], key=lambda r: r["observations"][0]["score"])
    chosen = (fn[:5] + fp[:5] + fn[5:] + fp[5:])[:10]
    folder = Path("reports/failures")
    folder.mkdir(exist_ok=True, parents=True)
    lines = [
        "# Erreurs de la première détection",
        "Cas de test hors revue humaine. De gauche à droite, image brute, annotation, prédiction puis zoom si déclenché. Les causes visuelles restent des hypothèses. Les interventions sont celles du protocole figé avant le test.",
        "Images KSDD2 de Kolektor Group et ViCoS, adaptées avec superpositions. [Source](https://www.vicos.si/resources/kolektorsdd2/) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).",
    ]
    for i, r in enumerate(chosen, 1):
        name = f"case-{i:02}.png"
        size, hit = triptych(engine, r, folder / name)
        obs = r["observations"]
        first = obs[0]["score"]
        typ = "Défaut manqué" if size else "Fausse alerte"
        if size:
            why = f"Le masque de référence occupe {size} pixels. La prédiction en recouvre {hit}. Le score des 16 pixels les plus suspects reste sous 0,50."
        else:
            why = f"Le modèle segmente {obs[0]['area']} pixels sur une surface sans annotation de défaut."
        action = (
            f"Le zoom donne {obs[1]['score']:.3f}. "
            if len(obs) > 1
            else "Le score initial est inférieur à 0,10. Le contrôle fixe ne déclenche aucun zoom. "
        )
        if r["decision"] == "REVIEW":
            action += "La politique suspend le verdict et demande une revue humaine."
        elif (r["decision"] == "FAIL") == bool(size):
            action += "La nouvelle décision corrige l’erreur initiale."
        else:
            action += "L’erreur subsiste malgré la politique de refus. Aucune correction validée."
        lines.extend(
            [
                f"## {i:02} · {typ} · {r['file']}",
                f"![Comparaison du cas {i}]({name})",
                f"Score initial {first:.3f}. {why}",
                action + f" Verdict final **{r['decision']}**.",
            ]
        )
    (folder / "README.md").write_text("\n\n".join(lines) + "\n")
    print(len(chosen), "failures documented")


if __name__ == "__main__":
    report()
