"""Publish aggregate numbers only. Keep the 140 manual sources blinded."""

import json
import shutil
from pathlib import Path

from scipy.stats import binomtest


def interval(n, d):
    bounds = binomtest(n, d).proportion_ci(confidence_level=0.95)
    return f"{bounds.low:.1%} – {bounds.high:.1%}"


def main():
    root = Path("artifacts")
    out = Path("reports")
    out.mkdir(exist_ok=True)

    def read(name):
        return json.loads((root / (name + ".json")).read_text())

    train = read("training")
    configs = {
        p.parent.name: json.loads(p.read_text())
        for p in sorted((root / "test").glob("*/metrics.json"))
    }
    raw = configs["fp32-vision"]["always_decide"]
    rows = [("FP32 brut", raw)]
    for name in ("fp32-vision", "fp32-fixed", "int8-vision", "int8-fixed", "fp32-llm", "int8-llm"):
        if name in configs:
            rows.append((name, configs[name]["decisions"]))
    lines = [
        "# The Doubting Eye · Résultats KSDD2",
        "",
        f"Entraînement Metal sur Apple M4 Pro, {len(train['history'])} époques. Le meilleur modèle selon l’AP image de validation vient de l’époque {train['best_epoch']}. Les chiffres ci-dessous portent sur les 1 004 images du test officiel, dont 110 défectueuses.",
        "",
        "## Décisions",
        "",
        "| Politique | Automatiques | Revues | Erreur auto | Défauts acceptés | Taux de fuite | IC exact à 95 % | Deux cibles atteintes |",
        "|---|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for name, d in rows:
        err = 1 - d["automated_accuracy"] if d["automated_accuracy"] is not None else None
        ok = "Oui" if err is not None and err <= 0.05 and d["escape_rate"] <= 0.05 else "Non"
        error = f"{err:.2%}" if err is not None else "n/d"
        lines.append(
            f"| {name} | {d['automated']} ({d['coverage']:.1%}) | {d['n'] - d['automated']} | {error} | {d['escaped']} / {d['defects']} | {d['escape_rate']:.2%} | {interval(d['escaped'], d['defects'])} | {ok} |"
        )
    lines += [
        "",
        "La cible prioritaire est de laisser passer au maximum 5 % des surfaces défectueuses. La seconde porte sur les erreurs parmi les décisions automatiques. Les intervalles binomiaux supposent des images indépendantes. Les mesures de la stratégie fixe ne permettent pas de conclure sur l’utilité du LLM hébergé.",
        "",
        "### Ce que les taux cachent",
        "",
        "Le zoom ne suffit pas à lui seul. En FP32, il corrige quatre propositions et en dégrade vingt-cinq avant le refus. En INT8, il en corrige cinq et en dégrade vingt-six. Le taux de défauts acceptés avec refus reste incertain, avec seulement 110 défauts dans le test.",
        "",
        "Le cas INT8 sans zoom montre une instabilité de calibration. Le seuil retenu sur les prédictions hors pli est proche de 0,00615. Sa couverture passe de 24,7 % en calibration à 4,7 % en test après réajustement du calibrateur. Les 47 verdicts automatiques sont tous des PASS. Une faible erreur globale peut donc coexister avec une charge de revue impraticable.",
        "",
        "Le taux de 4,55 % en INT8 avec zoom correspond à cinq erreurs. Une erreur de plus aurait dépassé la cible. Aucun seuil n’a été modifié après observation du test.",
        "",
        "## Vision avant refus",
        "",
        "| Modèle | AP image | mAP50 | mAP50–95 | Dice | IoU | Précision défaut | Rappel défaut | Précision normal | Rappel normal |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    matrices = []
    for mode in ("fp32", "int8"):
        v = configs[mode + "-vision"]["vision"]
        pc = v["per_class"]
        scores = [v[k] for k in ("image_ap", "ap50", "map50_95", "dice", "iou")] + [
            pc[c][k] for c in ("defect", "normal") for k in ("precision", "recall")
        ]
        lines.append("| " + mode + " | " + " | ".join(f"{n:.3f}" for n in scores) + " |")
        matrices.append(f"- {mode} `{v['confusion']}`")
    lines += [
        "",
        "Matrices de confusion, lignes réelles et colonnes prédites dans l’ordre normal puis défaut. Les boîtes sont dérivées des composantes connexes des masques.",
        "",
        *matrices,
        "",
        "## Réinspection et calibration",
        "",
        "| Variante | Propositions corrigées | Propositions dégradées | Erreurs interceptées | Brier | ECE | Outils en erreur |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, d in rows[1:]:
        lines.append(
            f"| {name} | {d['fixed']} | {d['worsened']} | {d['interception']:.1%} | {d['brier']:.4f} | {d['ece']:.4f} | {d['tool_errors']} / {d['tool_calls']} |"
        )
    lines.extend(
        [
            "",
            "Les courbes balaient les seuils possibles après les refus techniques et les conflits de vues. Les verdicts déployés ajoutent le contrôle individuel du risque. Les chiffres ci-dessus utilisent les politiques figées sur la calibration.",
            "",
            "![Courbes de risque et fiabilité](comparison.png)",
            "",
            "## Quantification et performances",
            "",
            "| ONNX | Taille | FPS | p50 | p95 | RSS max du processus |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for mode in ("fp32", "int8"):
        b = read("bench-" + mode)
        size = read("export")["sizes"]["artifacts/" + mode + ".onnx"]
        lines.append(
            f"| {mode} | {size / 1e6:.2f} Mo | {b['fps']:.1f} | {b['p50_ms']:.2f} ms | {b['p95_ms']:.2f} ms | {b['peak_rss_bytes'] / 1e6:.0f} Mo |"
        )
    lines += [
        "",
        "CPU natif, quatre threads, lot unitaire, 30 passages de chauffe puis 500 mesures par modèle. La mémoire inclut Python et les dépendances.",
        "",
    ]
    for name in ("int8-vision", "int8-fixed"):
        d = configs[name]["fp32_policy_on_int8"]
        lines.append(
            f"- {name} avec calibration FP32 transférée, {d['coverage']:.1%} de couverture et {d['escaped']} défauts acceptés sur 110."
        )
    if (root / "live.json").exists():
        b = read("live")
        lines += [
            "",
            f"API FP32 avec contrôle fixe et MCP local, 50 images de validation après 5 de chauffe. Latence HTTP p50 de {b['p50_ms']:.1f} ms et p95 de {b['p95_ms']:.1f} ms, soit {b['fps']:.1f} images/s. Le traitement inclut le stockage des preuves.",
        ]
    lines += [
        "",
        "Les [écarts appariés](paired.json) mesurent chaque variante face à la vision FP32 calibrée. Les triplets donnent les centiles 2,5, 50 et 97,5 sur 2 000 rééchantillonnages. Les comparaisons à couverture ou erreur communes sont descriptives.",
        "",
    ]
    (out / "RESULTS.md").write_text("\n".join(lines))
    for f in ["comparison.png", "paired.json"]:
        shutil.copyfile(root / "test" / f, out / f)


if __name__ == "__main__":
    main()
