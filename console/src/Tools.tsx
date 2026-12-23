import { useState } from "react";
import { cases, batch, data, useText, type Row } from "./core";
import { Viewer } from "./Viewer";

type Answers = Record<string, { decision: string; note: string }>;
let session: Answers = {};
try {
  session = JSON.parse(localStorage.getItem("eye-v1") || "{}") ?? {};
} catch {}
export function Queue() {
  const { t, verdict } = useText();
  const [answers, update] = useState(session),
    [note, set] = useState(""),
    [volatile, warn] = useState(false);
  const all = cases.filter((x) => x.d === "REVIEW"),
    left = all.filter((x) => !answers[x.id]),
    item = left[0];
  function submit(decision: string) {
    session = { ...answers, [item.id]: { decision, note: note.trim() } };
    update(session);
    set("");
    try {
      localStorage.setItem("eye-v1", JSON.stringify(session));
    } catch {
      warn(true);
    }
  }
  return (
    <>
      <small>{t("Practice queue", "Exercice de revue")}</small>
      <h1>
        {left.length} {t("to review", "à vérifier")}
      </h1>
      <p>
        {t(
          "Your practice decisions stay in this browser and never enter training.",
          "Les décisions de cet exercice restent dans ce navigateur et sont exclues de l’entraînement.",
        )}
      </p>
      {item && (
        <div className="grid">
          <Viewer id={item.id} key={item.id} />
          <aside>
            <small>
              {all.length - left.length} / {all.length}
            </small>
            <progress max={all.length} value={all.length - left.length} />
            <h2>{t("What do you see?", "Que voyez-vous ?")}</h2>
            <textarea
              value={note}
              onChange={(e) => set(e.target.value)}
              placeholder={t("Describe the region", "Décrivez la zone")}
              aria-label={t("Observation", "Observation")}
            />
            <div className="tools">
              {["PASS", "FAIL", "UNSURE"].map((d) => (
                <button
                  key={d}
                  disabled={!note.trim()}
                  onClick={() => submit(d)}
                >
                  {verdict(d)}
                </button>
              ))}
            </div>
          </aside>
        </div>
      )}
      {volatile && (
        <p>
          {t(
            "Storage blocked. Export before closing.",
            "Stockage bloqué. Exportez avant de fermer.",
          )}
        </p>
      )}
      <a
        download="practice.json"
        href={
          "data:application/json," + encodeURIComponent(JSON.stringify(answers))
        }
      >
        {t("Export decisions", "Exporter les décisions")} ↓
      </a>
    </>
  );
}

export function Lab() {
  const { t, n, pct, status } = useText();
  const [id, pick] = useState(cases[0].id),
    [kind, choose] = useState("Focus"),
    [level, set] = useState(3);
  const { lab, limit, stress } = data;
  const key = [id, kind, level].join("-"),
    r = lab[key],
    shift = r.shift > limit;
  const names: Record<string, string> = {
    Clean: t("Original", "Original"),
    Focus: t("Blur", "Flou"),
    Motion: t("Motion", "Mouvement"),
    Lighting: t("Lighting", "Éclairage"),
    Noise: t("Noise", "Bruit"),
    Angle: t("Rotation", "Rotation"),
    JPEG: "JPEG",
    KSDD1: "KSDD1",
  };
  return (
    <>
      <small>{t("Image quality", "Qualité de l’image")}</small>
      <h1>{t("Stress lab", "Tests de robustesse")}</h1>
      <p>
        {t(
          "Compare the original with the first mask after distortion. Each setting replays a measured result.",
          "Comparez la vue originale et le premier masque après perturbation. Chaque réglage correspond à une mesure réelle.",
        )}
      </p>
      <div className="grid">
        <div>
          <Viewer id={id} key={id} overlay={key} label={names[kind]} />
          <div className="tools">
            {cases.slice(0, 3).map((c) => (
              <button
                aria-pressed={id === c.id}
                key={c.id}
                onClick={() => pick(c.id)}
              >
                #{c.id}
              </button>
            ))}
          </div>
        </div>
        <aside>
          <div className="flex">
            <select
              aria-label={t("Distortion", "Perturbation")}
              value={kind}
              onChange={(e) => choose(e.target.value)}
            >
              {Object.keys(names)
                .slice(1, -1)
                .map((k) => (
                  <option key={k} value={k}>
                    {names[k]}
                  </option>
                ))}
            </select>
            <small>{level} / 4</small>
          </div>
          <input
            aria-label={t("Severity", "Intensité")}
            type="range"
            min="0"
            max="4"
            value={level}
            onChange={(e) => set(+e.target.value)}
          />
          <div className="line">
            Score <code>{n(r.score, 4)}</code>
          </div>
          <div className="line">
            {t("Fixed rule", "Règle fixe")}
            <b>{status(r.d)}</b>
          </div>
          <div className="line">
            {t("Deviation / limit", "Écart / limite")}
            <code>
              {n(r.shift, 1)} / {n(limit, 1)}
            </code>
          </div>
          <div className="line">
            {t("With guard", "Avec contrôle")}
            <b>{status(shift ? "REVIEW" : r.d)}</b>
          </div>
          <p>
            {shift
              ? t(
                  "Brightness, contrast or texture moved outside the calibration range. The guard requests review.",
                  "La luminosité, le contraste ou la texture sort de la plage de calibration. Le contrôle demande une revue.",
                )
              : t(
                  "The quality check keeps the original decision.",
                  "Le contrôle qualité conserve la décision initiale.",
                )}
          </p>
        </aside>
      </div>
      <section>
        <h2>{t("Severe conditions", "Conditions sévères")}</h2>
        <p>
          {t(
            "Each distortion uses the same 40 clean and 40 defective validation images. KSDD1 is a separate transfer test. All 347 clean parts were rejected. The guard escalated all 399 images.",
            "Chaque perturbation utilise les mêmes 40 images saines et 40 défectueuses de validation. Sur KSDD1, un autre jeu de données, les 347 pièces saines ont été rejetées. Avec le contrôle, les 399 images sont envoyées en revue.",
          )}
        </p>
        <div className="table" tabIndex={0}>
          <table>
            <thead>
              <tr>
                {[
                  t("Input", "Entrée"),
                  "AP",
                  t("Misses", "Manqués"),
                  t("False rejects", "Faux rejets"),
                  t("Guarded misses", "Manqués avec contrôle"),
                  t("Guarded reviews", "Revues avec contrôle"),
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(stress).map(([k, v]) => (
                <tr key={k}>
                  <td>{names[k]}</td>
                  <td>{pct(v.ap)}</td>
                  <td>{v.miss}</td>
                  <td>{v.false_reject}</td>
                  <td>{v.guarded_miss}</td>
                  <td>
                    {v.guarded_review} / {v.n}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
export function Cost() {
  const { t, n, fr } = useText();
  const [values, set] = useState([1000, 2, 100, 10, 75, 50]);
  const [volume, human, miss, reject, cap, threshold] = values;
  const euro = (v: number) =>
    v.toLocaleString(fr ? "fr-FR" : "en-US", {
      style: "currency",
      currency: "EUR",
      maximumFractionDigits: 0,
    });
  function compare(name: string, decision: (r: Row) => string) {
    let reviews = 0,
      m = 0,
      f = 0;
    for (const r of batch) {
      const d = decision(r);
      if (d === "REVIEW") reviews++;
      else if (d === "PASS" && r.y) m++;
      else if (d === "FAIL" && !r.y) f++;
    }
    const scale = volume / batch.length;
    return (
      <tr key={name}>
        <td>{name}</td>
        <td>
          {reviews * scale > cap ? "⚠ " : ""}
          {n(reviews * scale, 1)}
        </td>
        <td>{n(m * scale, 1)}</td>
        <td>{n(f * scale, 1)}</td>
        <td>{euro((reviews * human + m * miss + f * reject) * scale)}</td>
      </tr>
    );
  }
  return (
    <>
      <small>{t("Simulation", "Simulation")}</small>
      <h1>{t("Cost of a missed defect", "Le coût d’un défaut manqué")}</h1>
      <p>
        {t(
          "Illustrative inputs. Daily estimates assume the official test mix, perfect review and no compute or downtime costs. ⚠ indicates overload.",
          "Hypothèses modifiables. Ces estimations journalières supposent la répartition du test officiel et une revue parfaite, hors calcul et arrêts. ⚠ indique une surcharge.",
        )}
      </p>
      <section className="fields">
        {[
          t("Units / day", "Pièces par jour"),
          t("Review (€)", "Revue (€)"),
          t("Missed defect (€)", "Défaut manqué (€)"),
          t("False reject (€)", "Faux rejet (€)"),
          t("Review capacity / day", "Revues possibles par jour"),
          t("Maximum risk (%)", "Risque maximal (%)"),
        ].map((k, i) => (
          <label key={k}>
            {k}
            <input
              type="number"
              min="0"
              max={i === 5 ? 50 : 1e9}
              step="any"
              value={values[i]}
              onChange={(e) =>
                set(
                  values.map((v, j) =>
                    j === i
                      ? Math.min(
                          i === 5 ? 50 : 1e9,
                          Math.max(0, +e.target.value),
                        )
                      : v,
                  ),
                )
              }
            />
          </label>
        ))}
      </section>
      <section className="table" tabIndex={0}>
        <table>
          <thead>
            <tr>
              {[
                t("Policy", "Méthode"),
                t("Reviews", "Revues"),
                t("Misses", "Manqués"),
                t("False rejects", "Faux rejets"),
                t("Daily cost", "Coût journalier"),
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {compare(t("Manual", "Manuel"), () => "REVIEW")}
            {compare(t("Detector", "Détecteur"), (r) =>
              r.s >= 0.5 ? "FAIL" : "PASS",
            )}
            {compare(t("Fixed", "Fixe"), (r) => r.d)}
            {compare(t("Stricter risk cap", "Limite renforcée"), (r) =>
              r.risk > threshold / 100 ? "REVIEW" : r.d,
            )}
          </tbody>
        </table>
      </section>
      <p>
        {t(
          "Changing the risk cap can only add reviews in this simulation.",
          "La limite de risque peut seulement ajouter des revues dans cette simulation.",
        )}
      </p>
    </>
  );
}
