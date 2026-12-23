"""Generate a captioned, silent two-minute walkthrough from actual experiment artifacts."""

import json
import subprocess
import textwrap
from pathlib import Path

import numpy as np
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.vision.data import load, mask, rows
from app.vision.inference import Predictor, annotated, recheck
from eval.failures import load_results

D = Path("artifacts/frames")
BG = "#101e2b"
TEXT = "#f6f7ed"
MUTED = "#b5c6cf"
GREEN = "#89e6bf"
ORANGE = "#ffae72"


def font(size, bold=False):
    return ImageFont.truetype(
        font_manager.findfont(
            font_manager.FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal")
        ),
        size,
    )


def frame(i, kicker, title, body, stat, legend, visual=None):
    canvas = Image.new("RGB", (1600, 900), BG)
    draw = ImageDraw.Draw(canvas)

    def write(x, y, s, size=30, c=TEXT, b=False):
        draw.text((x, y), s, font=font(size, b), fill=c, spacing=13)

    write(72, 52, "THE DOUBTING EYE     /     KSDD2", 23, GREEN, True)
    write(1410, 52, f"{i:02}  /  12", 23, MUTED)
    draw.line((72, 115, 1528, 115), fill="#345061", width=2)
    write(72, 172, kicker.upper(), 23, ORANGE, True)
    write(72, 226, textwrap.fill(title, 24), 49, TEXT, True)
    write(72, 405, textwrap.fill(body, 38), 29, MUTED)
    write(72, 675, stat, 46, GREEN, True)
    write(72, 750, legend, 23, MUTED)
    if visual:
        im = ImageOps.contain(visual, (770, 590))
        canvas.paste(im, (1150 - im.width // 2, 475 - im.height // 2))
    else:
        for j, (word, color) in enumerate([("PASS", GREEN), ("FAIL", ORANGE), ("REVIEW", TEXT)]):
            y = 200 + 180 * j
            draw.rounded_rectangle((830, y, 1528, y + 143), radius=18, fill="#1b3345")
            write(882, y + 35, word, 54, color, True)
    write(
        72,
        839,
        "Kolektor Group  /  ViCoS Lab     •     KSDD2     •     CC BY-NC-SA 4.0     •     Masques et annotations ajoutés",
        19,
        MUTED,
    )
    canvas.save(D / f"{i:02}.png")


def main():
    D.mkdir(parents=True, exist_ok=True)
    Path("reports").mkdir(exist_ok=True)
    engine = Predictor("fp32")
    hidden = {r["sha256"] for r in rows("cases")}
    items = [r for r in load_results("fp32-fixed") if r["sha256"] not in hidden]
    success = max(
        (r for r in items if r["label"] and r["decision"] == "FAIL"),
        key=lambda r: r["observations"][0]["area"],
    )
    review = max(
        (r for r in items if r["reason"] == "CONFLICT"), key=lambda r: r["observations"][0]["area"]
    )
    failure = next(
        (r for r in items if r["label"] and r["decision"] == "PASS"),
        next(r for r in items if r["label"] and r["observations"][0]["score"] < 0.5),
    )

    def panel(r, zoom=False):
        im = load(r)
        p = engine(im)
        if zoom:
            p, _ = recheck(engine, im, p, "zoom")
        views = [im, annotated(im, p), annotated(im, np.asarray(mask(r)) > 0)]
        out = Image.new("RGB", (780, 710), BG)
        for j, (v, lab) in enumerate(
            zip(views, ["Entrée", "Zoom" if zoom else "Modèle", "Référence"], strict=True)
        ):
            out.paste(v, (j * 260, 40))
            ImageDraw.Draw(out).text((j * 260, 0), lab, font=font(24, True), fill=TEXT)
        return out

    def read(name):
        return json.loads(Path("artifacts/" + name + ".json").read_text())

    a = read("test/fp32-vision/metrics")
    b = read("test/fp32-fixed/metrics")["decisions"]
    c = read("test/int8-vision/metrics")["decisions"]
    fixed = read("test/int8-fixed/metrics")["decisions"]
    fp = read("bench-fp32")
    q = read("bench-int8")
    frame(
        1,
        "Inspection de surface",
        "Quand faut-il demander de l’aide ?",
        "Une pièce défectueuse acceptée à tort est notre erreur prioritaire. Voici ce que mesure le prototype local.",
        "1 004 images",
        "Test officiel  /  110 surfaces défectueuses",
    )
    frame(
        2,
        "01  /  Détection",
        "Localiser le défaut",
        "Un U-Net avec encodeur ResNet-18 attribue un score à chaque pixel. La zone orange montre la prédiction.",
        f"{success['observations'][0]['score']:.3f}",
        "Score initial  /  16 pixels les plus suspects",
        panel(success),
    )
    frame(
        3,
        "02  /  Vérification",
        "Revoir la zone suspecte",
        "Pour cette comparaison, LangGraph applique une règle fixe. Le zoom agrandit la région et relance la détection.",
        success["decision"],
        "Décision après vérification",
        panel(success, True),
    )
    frame(
        4,
        "03  /  Politique",
        "Deux limites de risque",
        "Le serveur MCP fournit les règles. On vise au plus 5 % de défauts acceptés et 5 % d’erreurs parmi les verdicts automatiques.",
        "466 images",
        "Calibration distincte du test",
    )
    frame(
        5,
        "04  /  Désaccord",
        "Pourquoi s’abstenir ?",
        "Sur cette image, la première passe ne suffit pas pour arrêter une décision. Comparons les deux observations.",
        f"{review['observations'][0]['score']:.3f}",
        "Score initial",
        panel(review),
    )
    frame(
        6,
        "05  /  Revue humaine",
        "La machine suspend son verdict",
        "Le zoom inverse le verdict et modifie le score de plus de 0,40. Le code rend la revue obligatoire. Les deux vues sont conservées.",
        f"{review['observations'][1]['score']:.3f}",
        "Score du zoom  /  REVIEW",
        panel(review, True),
    )
    frame(
        7,
        "06  /  Échec réel",
        "Un défaut échappe à la détection",
        "La référence à droite montre une anomalie. La première passe ne produit pas un score suffisant pour la signaler.",
        f"{failure['observations'][0]['score']:.3f}",
        "Verdict final  /  " + failure["decision"],
        panel(failure),
    )
    frame(
        8,
        "07  /  Vision seule",
        "Quel est le coût des erreurs ?",
        "Sans refus, toutes les images reçoivent un verdict. Les défauts manqués sont comptés parmi les 110 surfaces réellement défectueuses.",
        f"{a['always_decide']['escaped']} / 110",
        "Défauts acceptés sans garde-fou",
        panel(failure),
    )
    frame(
        9,
        "08  /  Contrôle fixe",
        "Le prix de la prudence",
        f"Après zoom et calibration, {b['escaped']} défauts passent encore. La couverture mesure la part des verdicts automatiques.",
        f"{b['coverage']:.1%}",
        "Couverture  /  FP32 avec contrôle fixe",
        Image.open("artifacts/test/comparison.png"),
    )
    frame(
        10,
        "09  /  CPU local",
        "Un modèle plus léger",
        "Sur Apple M4 Pro, le modèle quantifié occupe 12,6 Mo contre 49,8 Mo. Le test utilise quatre threads et 500 inférences par version.",
        f"{fp['fps']:.1f} → {q['fps']:.1f}",
        "Images par seconde  /  FP32 puis INT8",
    )
    frame(
        11,
        "10  /  INT8",
        "La vitesse ne suffit pas",
        f"Sans zoom, l’INT8 refuse {c['n'] - c['automated']} images. Avec le contrôle fixe, il accepte {fixed['escaped']} défauts sur 110 et automatise {fixed['coverage']:.1%} des décisions.",
        f"{c['coverage']:.1%} → {fixed['coverage']:.1%}",
        "Couverture INT8  /  sans puis avec zoom",
        Image.open("artifacts/test/comparison.png"),
    )
    frame(
        12,
        "11  /  Suite",
        "Le LLM apporte-t-il un gain ?",
        "Le contrôle fixe sert de référence. Le LLM hébergé reste à évaluer, ainsi que l’accord avec les jugements humains à l’aveugle.",
        "120 + 20",
        "Images naturelles et cas dégradés",
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-framerate",
            "1/10",
            "-start_number",
            "1",
            "-i",
            str(D / "%02d.png"),
            "-vf",
            "fps=24,drawbox=x=0:y=895:w=iw:h=5:color=0x89e6bf:t=fill",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-t",
            "120",
            "reports/demo.mp4",
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
