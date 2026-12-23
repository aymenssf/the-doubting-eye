import { createContext, useContext } from "react";
export type Verdict = "PASS" | "FAIL" | "REVIEW";
export type Row = {
  id: string;
  y: number;
  d: Verdict;
  risk: number;
  s: number;
  reason: string | null;
};
export type Sample = Row & {
  obs: { score: number; area: number; count: number }[];
  trace: { tool: string; ms: number }[];
};
type Counts = { review: number; miss: number; false_reject: number };
type Stress = {
  n: number;
  positive: number;
  ap: number;
  miss: number;
  false_reject: number;
  shift: number;
  guarded_miss: number;
  guarded_review: number;
};
type Model = {
  fps: number;
  memory: number;
  size: number;
  ap: number;
  dice: number;
};
type Data = {
  assets: Record<string, string>;
  cases: Sample[];
  batch: Row[];
  limit: number;
  lab: Record<string, { score: number; d: Verdict; shift: number }>;
  study: {
    validation: Record<string, Counts>;
    mean_ap: Record<string, number>;
    active: Record<string, number>[];
  };
  stress: Record<string, Stress>;
  router: {
    val: {
      reviews: number;
      wrong: number;
      miss: number;
      seconds: number;
      actions: Record<string, number>;
    };
  };
  curve: [number, number, number][];
  models: { fp32: Model; int8: Model };
};
export const data = (window as Window & typeof globalThis & { dataset: Data })
  .dataset;
export const { cases, batch, assets } = data;
export const guided = ["20121", "20139", "20969"].map(
  (id) => cases.find((c) => c.id === id)!,
);
export const Local = createContext(false);
export function useText() {
  const fr = useContext(Local);
  const t = (en: string, frText: string) => (fr ? frText : en);
  const n = (v: number, d = 0) =>
    v.toLocaleString(fr ? "fr-FR" : "en-US", {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  const pct = (v: number) => n(v * 100, 1) + (fr ? " %" : "%");
  const verdict = (v: string) =>
    ({
      PASS: t("Pass", "Accepter"),
      FAIL: t("Reject", "Rejeter"),
      REVIEW: t("Review", "Vérifier"),
      UNSURE: t("Unsure", "Incertain"),
    })[v] ?? v;
  const status = (v: string) =>
    ({
      PASS: t("Passed", "Acceptée"),
      FAIL: t("Rejected", "Rejetée"),
      REVIEW: t("Needs review", "À vérifier"),
    })[v] ?? v;
  const policy = (key: string) =>
    ({
      fixed: t("Fixed zoom", "Zoom fixe"),
      raw: t("Detector alone", "Détecteur seul"),
      margin: t("Score margin", "Marge du score"),
      "patch distance": t("Patch distance", "Distance entre régions"),
      "ensemble spread": t("Ensemble spread", "Dispersion des réseaux"),
      "MC dropout": "MC dropout",
      disagreement: t("Disagreement", "Désaccord"),
      "learned risk": t("Learned risk", "Risque appris"),
      conformal: t("Conformal sets", "Ensembles conformes"),
      "Qwen ranking": t("Qwen ranking", "Classement Qwen"),
      initial: t("Starting point", "Point de départ"),
      random: t("Random", "Aléatoire"),
      uncertainty: t("Uncertainty", "Incertitude"),
      diversity: t("Diversity", "Diversité"),
    })[key] ?? key;
  return { t, n, pct, verdict, status, policy, fr };
}
