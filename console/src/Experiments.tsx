import { useState } from "react";
import { batch, data, useText } from "./core";

function Risk() {
  const { n, t, pct } = useText();
  const { curve } = data;
  const [idx, move] = useState(curve.findIndex((x) => x[1] === 941));
  const [threshold, count, wrong] = curve[idx];
  const max = Math.max(...curve.map(([, a, b]) => b / a));
  const y = (a: number, b: number) => 176 - (160 * (b / a)) / max;
  return (
    <section>
      <h2>{t("How much can we automate?", "Quelle part automatiser ?")}</h2>
      <p>
        {t(
          "Explore estimated risk limits on the official test. The dotted line marks the original 941 automatic decisions.",
          "Explorez les seuils de risque sur le test officiel. Les pointillés indiquent les 941 décisions automatiques initiales.",
        )}
      </p>
      <div className="flex">
        <b>
          {pct(count / batch.length)} {t("automated", "automatisées")}
        </b>
        <b>
          {pct(wrong / count)} {t("errors", "d’erreurs")}
        </b>
      </div>
      <svg
        className="chart"
        viewBox="-76 -15 752 232"
        role="img"
        aria-label={t(
          "Automatic error versus coverage",
          "Erreur selon la couverture",
        )}
      >
        {[16, 96, 176].map((v) => (
          <path key={v} d={"M0 " + v + "H640"} stroke="#c6c7bc" />
        ))}
        <g fontSize="22" fill="currentColor">
          {[0, 0.5, 1].map((k) => (
            <text key={k} x={-10} y={183 - 160 * k} textAnchor="end">
              {pct(max * k)}
            </text>
          ))}
          {[0, 0.25, 0.5, 0.75, 1].map((k) => (
            <text key={k} x={640 * k} y={210} textAnchor="middle">
              {k * 100}%
            </text>
          ))}
        </g>
        <path d="M600 0V180" stroke="#575949" strokeDasharray="4 4" />
        <polyline
          fill="none"
          stroke="#236354"
          strokeWidth="3"
          points={curve
            .map(([, a, b]) => [(640 * a) / batch.length, y(a, b)].join(","))
            .join(" ")}
        />
        <circle
          cx={(640 * count) / batch.length}
          cy={y(count, wrong)}
          r="7"
          fill="#d76813"
        />
      </svg>
      <div className="flex">
        <small>{t("↑ Error rate", "↑ Taux d’erreur")}</small>
        <small>{t("Coverage →", "Couverture →")}</small>
      </div>
      <label>
        {t("Risk threshold", "Seuil de risque")} · {n(threshold, 5)}
        <input
          type="range"
          min="0"
          max={curve.length - 1}
          value={idx}
          onChange={(e) => move(+e.target.value)}
        />
      </label>
      <div>
        {n(wrong)} / {n(count)}{" "}
        {t("automatic decisions wrong", "décisions automatiques erronées")}
      </div>
      <p>
        {t(
          "Offline sweep after conflicts. Individual risk checks still apply in the API.",
          "Simulation après exclusion des conflits. L’API vérifie aussi le risque individuel.",
        )}
      </p>
    </section>
  );
}
function Matrix() {
  const { t, status, n } = useText();
  const [selected, pick] = useState([1, 0]);
  const ds = ["PASS", "FAIL", "REVIEW"];
  const groups = [0, 1].map((y) =>
    ds.map((d) => batch.filter((r) => r.y === y && r.d === d)),
  );
  const group = groups[selected[0]][selected[1]];
  return (
    <section>
      <h2>{t("Where did the errors go?", "Que deviennent les erreurs ?")}</h2>
      <p>
        {t(
          "Official test · fixed INT8 policy. Select a count to see the sample IDs.",
          "Test officiel · règle fixe INT8. Choisissez une case pour voir les identifiants.",
        )}
      </p>
      <div className="matrix">
        <small>{t("Truth", "Réel")}</small>
        {ds.map((d) => (
          <small key={d}>{status(d)}</small>
        ))}
      </div>
      {groups.map((row, i) => (
        <div className="matrix" key={i}>
          <b>{i ? t("Defect", "Défaut") : t("Clean", "Saine")}</b>
          {row.map((g, j) => (
            <button
              key={j}
              className={j === 2 ? "hold" : j === i ? "correct" : "wrong"}
              aria-pressed={i === selected[0] && j === selected[1]}
              onClick={() => pick([i, j])}
            >
              {n(g.length)}
            </button>
          ))}
        </div>
      ))}
      <p>
        {n(group.length)} · {status(ds[selected[1]])}
      </p>
      <div className="ids" tabIndex={0}>
        {group.map((r) => "#" + r.id).join("  ")}
      </div>
      <p>
        {t(
          "Five of 110 defects passed. The 95% interval spans 1.5% to 10.3%.",
          "Cinq défauts sur 110 sont passés. L’intervalle à 95 % va de 1,5 % à 10,3 %.",
        )}
      </p>
    </section>
  );
}
function Benchmark() {
  const { t, n } = useText();
  const { fp32, int8 } = data.models;
  const keys = ["fps", "memory", "size", "ap", "dice"] as const;
  return (
    <section>
      <h2>{t("The price of speed", "Le prix de la vitesse")}</h2>
      <p>
        {t(
          "500 CPU measurements per model, four threads. Memory includes Python. Image AP and Dice use the official test.",
          "500 mesures CPU par modèle sur quatre threads. La mémoire inclut Python. AP image et Dice proviennent du test officiel.",
        )}
      </p>
      {keys.map((k, i) => (
        <div className="measure" key={k}>
          <b>
            {
              [
                t("Images per second", "Images par seconde"),
                t("Peak memory · MB", "Pic mémoire · Mo"),
                t("ONNX size · MB", "Taille ONNX · Mo"),
                "AP",
                "Dice",
              ][i]
            }
          </b>
          {[fp32, int8].map((model, j) => (
            <div className="bar" key={j}>
              <code>{j ? "INT8" : "FP32"}</code>
              <div className="track">
                <div
                  style={{
                    width: (100 * model[k]) / Math.max(fp32[k], int8[k]) + "%",
                  }}
                />
              </div>
              <code>{n(model[k], [1, 0, 2, 3, 3][i])}</code>
            </div>
          ))}
        </div>
      ))}
    </section>
  );
}
function Learning() {
  const { t, policy, n } = useText();
  const [seed, set] = useState(-1);
  const runs = data.study.active;
  const current = seed === -1 ? data.study.mean_ap : runs[seed];
  return (
    <section>
      <h2>
        {t("Which 100 images would you label?", "Quelles 100 images annoter ?")}
      </h2>
      <p>
        {t(
          "Simulation on training labels. Each trial starts with 100 examples, then adds 100 to retrain an auxiliary classifier. Bars show validation AP.",
          "Simulation sur les annotations d’entraînement. Chaque essai part de 100 exemples et en ajoute 100 pour réentraîner un classifieur auxiliaire. Les barres donnent l’AP de validation.",
        )}
      </p>
      <select
        aria-label={t("Seed", "Graine")}
        value={seed}
        onChange={(e) => set(+e.target.value)}
      >
        <option value="-1">
          {t("Five-seed mean", "Moyenne des cinq essais")}
        </option>
        {runs.map((_, i) => (
          <option value={i} key={i}>
            {t("Seed", "Graine")} {i}
          </option>
        ))}
      </select>
      {Object.entries(current).map(([k, v]) => (
        <div className="measure" key={k}>
          <div className="flex">
            {policy(k)}
            <code>{n(v, 3)}</code>
          </div>
          <div className="track">
            <div style={{ width: v * 100 + "%" }} />
          </div>
        </div>
      ))}
    </section>
  );
}
function Policies() {
  const { t, policy, n } = useText();
  const [same, toggle] = useState(true);
  const q = data.router.val;
  return (
    <section>
      <h2>
        {t(
          "Can an agent pick better checks?",
          "Un agent choisit-il mieux les contrôles ?",
        )}
      </h2>
      <p>
        {t(
          "373 validation images, 40 defects. Qwen selected 320 stops, 53 zooms and no flips. After calibration, it sent 371 images to review. Ranking the batch by risk lets us compare methods at 28 reviews.",
          "373 images de validation, dont 40 défauts. Qwen a choisi 320 arrêts, 53 zooms et aucun miroir. Après calibration, 371 images ont été envoyées en revue. Le classement du lot par risque permet de comparer les méthodes à 28 revues.",
        )}
      </p>
      <div className="tools">
        <button aria-pressed={same} onClick={() => toggle(true)}>
          {t("Equal budget", "Même budget")}
        </button>
        <button aria-pressed={!same} onClick={() => toggle(false)}>
          {t("All policies", "Toutes les méthodes")}
        </button>
      </div>
      <div className="comparison legend">
        <b>{t("Method", "Méthode")}</b>
        <b>{t("Reviews", "Revues")}</b>
        <b>{t("Misses", "Manqués")}</b>
        <b>{t("False rejects", "Faux rejets")}</b>
      </div>
      {Object.entries({
        ...data.study.validation,
        [t("Qwen calibrated", "Qwen calibré")]: {
          review: q.reviews,
          miss: q.miss,
          false_reject: q.wrong - q.miss,
        },
      })
        .filter(([, v]) => !same || v.review === 28)
        .map(([k, v]) => (
          <div key={k} className="comparison">
            <span>{policy(k)}</span>
            <code>{n(v.review)}</code>
            {[v.miss, v.false_reject].map((a, i) => (
              <div key={i}>
                <code>{a}</code>
                <div className="track">
                  <div style={{ width: (a / 18) * 100 + "%" }} />
                </div>
              </div>
            ))}
          </div>
        ))}
      <p>
        {t(
          "MC dropout caught two more defects than fixed zoom and rejected eight more good surfaces. These results come from a small validation set.",
          "Le MC dropout a repéré deux défauts de plus que le zoom fixe et rejeté huit surfaces saines supplémentaires. Ce résultat porte sur un petit ensemble de validation.",
        )}
      </p>
    </section>
  );
}
export function Experiments() {
  const { t } = useText();
  return (
    <>
      <small>{t("Evidence", "Résultats")}</small>
      <h1>{t("What earns a second look?", "Quand faut-il vérifier ?")}</h1>
      <Policies />
      <div className="pair">
        <Risk />
        <Matrix />
        <Benchmark />
        <Learning />
      </div>
    </>
  );
}
