import { useState, useEffect } from "react";
import {
  assets,
  cases,
  guided,
  useText,
  type Sample,
  type Verdict,
} from "./core";

export function Viewer({
  id,
  overlay,
  label,
}: {
  id: string;
  overlay?: string;
  label?: string;
}) {
  const { t } = useText();
  const [cut, set] = useState(12),
    [zoom, scale] = useState(false),
    [pan, move] = useState(50),
    [vertical, up] = useState(50);
  return (
    <div className="instrument">
      <div className="flex">
        <small>⊹ &nbsp; KSDD2 / {id}</small>
        <button aria-pressed={zoom} onClick={() => scale(!zoom)}>
          {zoom ? "− 1×" : "+ 2×"}
        </button>
      </div>
      <div className="ruler" />
      <div
        className="scan"
        onPointerMove={(e) => {
          if (zoom && e.pointerType === "mouse" && !e.buttons) {
            const b = e.currentTarget.getBoundingClientRect();
            up(
              Math.min(
                100,
                Math.max(0, (100 * (e.clientY - b.top)) / b.height),
              ),
            );
            move(
              Math.min(
                100,
                Math.max(0, (100 * (e.clientX - b.left)) / b.width),
              ),
            );
          }
        }}
      >
        <div
          className="canvas"
          style={{
            transform: zoom ? "scale(2)" : "none",
            transformOrigin: pan + "% " + vertical + "%",
          }}
        >
          <img src={assets[id]} alt={t("Surface scan", "Surface inspectée")} />
        </div>
        {overlay && (
          <>
            <div
              className="cover"
              style={{ clipPath: "inset(0 0 0 " + cut + "%)" }}
            >
              <div
                className="canvas"
                style={{
                  transform: zoom ? "scale(2)" : "none",
                  transformOrigin: pan + "% " + vertical + "%",
                }}
              >
                <img src={assets[overlay]} alt={label} />
              </div>
            </div>
            <i style={{ left: cut + "%" }} />
            <input
              aria-label={t("Compare raw and overlay", "Comparer les images")}
              type="range"
              value={cut}
              onChange={(e) => set(+e.target.value)}
            />
          </>
        )}
      </div>
      <div className="flex caption">
        <small>{t("Original", "Original")}</small>
        <small>
          {overlay ? "↔ " + label : t("Surface view", "Vue de surface")}
        </small>
      </div>
      {zoom && (
        <div className="pair">
          <label>
            {t("Horizontal pan", "Position horizontale")}
            <input
              type="range"
              value={pan}
              onChange={(e) => move(+e.target.value)}
            />
          </label>
          <label>
            {t("Vertical pan", "Position verticale")}
            <input
              type="range"
              value={vertical}
              onChange={(e) => up(+e.target.value)}
            />
          </label>
        </div>
      )}
    </div>
  );
}

function useExplanation(c: Sample) {
  const { t, n } = useText();
  const first = n(c.s, 4);
  if (c.reason === "CONFLICT")
    return t(
      "The score changed from " +
        first +
        " to " +
        n(c.obs[1].score, 4) +
        " after zooming in. The two views disagree, so the system calls an operator.",
      "Le score passe de " +
        first +
        " à " +
        n(c.obs[1].score, 4) +
        " après le zoom. Les deux vues se contredisent. Un opérateur doit trancher.",
    );
  if (c.reason === "CALIBRATION_CONFLICT")
    return t(
      "The calibrator puts the risk of error at 50% or above. The operator decides.",
      "Le calibrateur estime le risque d’erreur à au moins 50 %. L’opérateur décide.",
    );
  if (c.d === "REVIEW")
    return t(
      "Estimated risk exceeds the calibrated limit.",
      "Le risque estimé dépasse la limite calibrée.",
    );
  if (c.s < 0.1)
    return t(
      "At " +
        first +
        ", the score fell below the 0.10 zoom trigger. " +
        (c.y
          ? "The reference mask shows the missed defect in blue."
          : "The reference confirms the surface is clean."),
      "Avec un score de " +
        first +
        ", le seuil de zoom de 0,10 n’a pas été atteint. " +
        (c.y
          ? "La référence montre le défaut manqué en bleu."
          : "La référence confirme que la surface est saine."),
    );
  return t(
    "Both views identified the defect. The orange mask shows where the network found it.",
    "Les deux vues confirment le défaut. Le masque orange montre la zone repérée par le réseau.",
  );
}
export function Guide({ open }: { open: (id: string) => void }) {
  const [step, go] = useState(0),
    [choice, vote] = useState<Verdict>();
  const c = guided[step],
    { t, verdict, status } = useText();
  const why = useExplanation(c);
  const last = step === guided.length - 1;
  const options: Verdict[] = ["PASS", "FAIL", "REVIEW"];
  return (
    <>
      <div className="intro">
        <small>
          KSDD2 &nbsp; / &nbsp; {t("Visual inspection", "Inspection visuelle")}
        </small>
        <h1>
          {choice
            ? [
                t("A clear defect.", "Un défaut bien visible."),
                t("Two views disagree.", "Deux vues se contredisent."),
                t("The model missed it.", "Le modèle est passé à côté."),
              ][step]
            : t(
                "Would you trust this inspection?",
                "Cette pièce peut-elle passer ?",
              )}
        </h1>
        <p>
          {choice
            ? t(
                "Compare the recorded decision with the annotated surface.",
                "Comparez la décision enregistrée à la surface annotée.",
              )
            : t(
                "Inspect this metal surface before you see what the model decided.",
                "Examinez cette surface métallique avant de découvrir la décision du modèle.",
              )}
        </p>
      </div>
      <div className="grid guide">
        <Viewer
          key={c.id}
          id={c.id}
          overlay={choice ? c.id + (step === 0 ? "-mask" : "-gt") : undefined}
          label={
            step === 0
              ? t("U-Net mask", "Masque U-Net")
              : t("Reference", "Référence")
          }
        />
        <aside key={step} className="choices">
          <div className="flex">
            <small>
              {t("Trial", "Essai")} 0{step + 1} / 03
            </small>
            <span className="progress">
              {guided.map((x, i) => (
                <i key={x.id} className={i <= step ? "filled" : ""} />
              ))}
            </span>
          </div>
          {!choice ? (
            <>
              <h2>{t("Your call", "Votre verdict")}</h2>
              {options.map((d, i) => (
                <button
                  key={d}
                  data-choice={d}
                  className="choice"
                  onClick={() => {
                    vote(d);
                    if (innerWidth < 701) window.scrollTo(0, 0);
                  }}
                >
                  <span className={d}>{["✓", "×", "?"][i]}</span>
                  {verdict(d)}
                  <em>
                    {
                      [
                        t("Clean surface", "Surface saine"),
                        t("Visible defect", "Défaut visible"),
                        t("Get a second look", "Demander un avis"),
                      ][i]
                    }
                  </em>
                </button>
              ))}
            </>
          ) : (
            <div aria-live="polite">
              <div className="flex">
                <h2 className={c.d}>{status(c.d)}</h2>
                <small>INT8</small>
              </div>
              <div>
                {t("Your call", "Votre choix")} · {verdict(choice)} &nbsp; /
                &nbsp; {t("Reference", "Référence")} · {t("Defect", "Défaut")}
              </div>
              <p>{why}</p>
              <button
                className="primary"
                data-next
                onClick={() => {
                  go((step + 1) % 3);
                  vote(undefined);
                  window.scrollTo(0, 0);
                }}
              >
                {last
                  ? t("Start over", "Recommencer")
                  : t("Next surface", "Surface suivante")}{" "}
                →
              </button>
            </div>
          )}
          <button className="link" data-open onClick={() => open(c.id)}>
            {choice
              ? t("Inspect the evidence", "Examiner les preuves")
              : t("Skip to console", "Accéder à la console")}{" "}
            ↗
          </button>
        </aside>
      </div>
      <div className="footnote">
        <b>{t("Three real cases", "Trois cas réels")}</b> ·{" "}
        {t(
          "Recorded predictions from the KSDD2 test. Your answers stay on this page.",
          "Prédictions enregistrées sur le test KSDD2. Vos réponses restent sur cette page.",
        )}
      </div>
    </>
  );
}

export function Inspector({ initial }: { initial: string }) {
  const { t, n, pct, status } = useText();
  const [filter, setFilter] = useState("all"),
    [id, pick] = useState(initial),
    [playing, play] = useState(false),
    [layer, set] = useState("mask");
  const c = cases.find((x) => x.id === id)!,
    why = useExplanation(c);
  const available = cases.filter(
    (x) =>
      filter === "all" ||
      (filter === "miss" ? x.d === "PASS" && x.y : x.d === filter),
  );
  const index = available.indexOf(c);
  function select(next: string) {
    pick(next);
    set("mask");
    play(false);
  }
  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      pick(available[(index + 1) % available.length].id);
      set("mask");
    }, 3600);
    return () => clearTimeout(timer);
  }, [playing, id, filter]);
  const layers: Record<string, string> = {
    mask: t("Mask", "Masque"),
    zoom: t("Recheck", "Zoom"),
    gt: t("Reference", "Référence"),
  };
  return (
    <>
      <small>{t("Recorded inspection", "Inspection enregistrée")} / INT8</small>
      <div className="flex heading">
        <h1>
          {t("Surface", "Pièce")} {c.id}
        </h1>
        <h2 className={c.d}>{status(c.d)}</h2>
      </div>
      <div className="grid">
        <div>
          <div className="tools">
            {Object.entries(layers).map(([v, s]) => (
              <button
                key={v}
                disabled={v === "zoom" && c.obs.length < 2}
                aria-pressed={layer === v}
                onClick={() => {
                  play(false);
                  set(v);
                }}
              >
                {s}
              </button>
            ))}
          </div>
          <div onPointerDown={() => play(false)}>
            <Viewer
              key={id}
              id={id}
              overlay={id + "-" + layer}
              label={layers[layer]}
            />
          </div>
          <div className="tools">
            <select
              aria-label={t("Filter", "Filtrer")}
              value={filter}
              onChange={(e) => {
                const f = e.target.value;
                setFilter(f);
                select(
                  cases.find(
                    (x) =>
                      f === "all" ||
                      (f === "miss" ? x.y && x.d === "PASS" : x.d === f),
                  )!.id,
                );
              }}
            >
              {["all", "PASS", "FAIL", "REVIEW", "miss"].map((f, i) => (
                <option key={f} value={f}>
                  {
                    [
                      t("All cases", "Tous les cas"),
                      status(f),
                      status(f),
                      status(f),
                      t("Missed defect", "Défaut manqué"),
                    ][i]
                  }
                </option>
              ))}
            </select>
            <select
              aria-label={t("Sample", "Pièce")}
              value={id}
              onChange={(e) => select(e.target.value)}
            >
              {available.map((x) => (
                <option key={x.id} value={x.id}>
                  #{x.id}
                </option>
              ))}
            </select>
            <button
              disabled={available.length === 1}
              onClick={() =>
                select(available[(index + 1) % available.length].id)
              }
            >
              {t("Next", "Suite")} →
            </button>
            <button
              disabled={available.length === 1}
              onClick={() => play(!playing)}
            >
              {playing ? "Ⅱ Pause" : t("▶ Replay", "▶ Lecture")}
            </button>
          </div>
        </div>
        <aside>
          <small>{t("Decision trace", "Étapes de décision")}</small>
          {c.obs.map((o, i) => (
            <button
              className="trace"
              key={i}
              onClick={() => {
                play(false);
                set(i ? "zoom" : "mask");
              }}
            >
              <strong>
                0{i + 1} /{" "}
                {i
                  ? t("Zoom check", "Vérification")
                  : t("Detection", "Détection")}
              </strong>
              <code>{n(c.trace[i].ms, 1)} ms</code>
              <div className="track">
                <div style={{ width: o.score * 100 + "%" }} />
              </div>
              {t("Score", "Score")} {n(o.score, 4)} · {n(o.area)} px
            </button>
          ))}
          <p>{why}</p>
          <div className="line">
            {t("Estimated error risk", "Risque d’erreur estimé")}{" "}
            <b>{pct(c.risk)}</b>
          </div>
          <div className="line">
            {t("Reference", "Référence")}{" "}
            <b>{c.y ? t("Defect", "Défaut") : t("Clean", "Saine")}</b>
          </div>
        </aside>
      </div>
      <p>
        {t(
          "72 selected samples. Drag the divider to compare views. The fixed rule triggers a zoom at 0.10.",
          "72 exemples sélectionnés. Déplacez le curseur pour comparer les vues. Le zoom se déclenche à 0,10.",
        )}
      </p>
    </>
  );
}
