import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Guide, Inspector } from "./Viewer";
import { Experiments } from "./Experiments";
import { Queue, Lab, Cost } from "./Tools";
import { Live } from "./Live";
import { Local, useText } from "./core";

const live =
  ["127.0.0.1", "localhost"].includes(location.hostname) &&
  location.port === "8000";
const pages = [
  "guide",
  "inspection",
  "experiments",
  "lab",
  "queue",
  "cost",
  "story",
  ...(live ? ["live"] : []),
];
function Story() {
  const { t } = useText();
  return (
    <article>
      <small>The Doubting Eye / KSDD2</small>
      <h1>
        {t(
          "The scratch that skipped the zoom",
          "Le défaut qui a échappé au zoom",
        )}
      </h1>
      <p>
        {t(
          "I started with a simple rule. If a surface looks suspicious, take a closer look. On sample 20969 the detector scored a real defect at 0.0059. My zoom trigger was 0.10. The system never looked again.",
          "Ma première règle était simple. Si une surface paraît suspecte, on zoome. Sur la pièce 20969, le détecteur a donné un score de 0,0059 à un vrai défaut. Mon seuil était de 0,10. Le zoom ne s’est jamais déclenché.",
        )}
      </p>
      <h2>{t("Giving Qwen a choice", "Donner le choix à Qwen")}</h2>
      <p>
        {t(
          "I let a local language model choose whether to zoom, flip the image or stop. It saw the score, area and number of regions. I kept the verdict in code. The calibrated pipeline made only two automatic decisions on 373 validation images.",
          "J’ai laissé un modèle de langage local choisir entre zoomer, retourner l’image et s’arrêter. Il recevait le score, la surface et le nombre de régions. J’ai gardé le verdict dans le code. Après calibration, le système n’a pris que deux décisions automatiques sur 373 images de validation.",
        )}
      </p>
      <p>
        {t(
          "At 28 reviews each, Qwen and the simple rule both missed four defects. Qwen rejected two fewer good parts. I kept the cheaper rule as the default. A second network with dropout caught two more defects but rejected eight more good parts than the rule.",
          "À 28 revues chacun, Qwen et la règle simple ont manqué quatre défauts. Qwen a rejeté deux pièces saines de moins. J’ai gardé la règle, plus légère. Un second réseau avec dropout a détecté deux défauts de plus que la règle, au prix de huit faux rejets supplémentaires.",
        )}
      </p>
      <h2>{t("What I would ship", "Ce que je déploierais")}</h2>
      <p>
        {t(
          "I built a local prototype with FastAPI, LangGraph and MCP. Quantizing the U-Net increased CPU throughput from 20.2 to 83.9 images per second. With four local clients, 95% of HTTP inspections took about 120 ms or less.",
          "J’ai construit un prototype local avec FastAPI, LangGraph et MCP. La quantification du U-Net a porté le débit CPU de 20,2 à 83,9 images par seconde. Avec quatre clients locaux, 95 % des inspections HTTP ont pris environ 120 ms ou moins.",
        )}
      </p>
      <p>
        {t(
          "The fixed system automated 941 of 1,004 official test decisions and missed 5 of 110 defects. It rejected every clean part on another dataset. I would test on the target line and agree on a review budget with operators before deployment.",
          "La règle fixe a automatisé 941 décisions sur 1 004 au test officiel et laissé passer 5 défauts sur 110. Sur un autre jeu de données, elle a rejeté toutes les pièces saines. Avant tout déploiement, je testerais le système sur la ligne cible et je fixerais le volume de revues avec les opérateurs.",
        )}
      </p>
      <a href="#experiments">
        {t("Explore the measurements", "Explorer les mesures")} →
      </a>
    </article>
  );
}
function Shell({ toggle }: { toggle: () => void }) {
  const { t, fr } = useText();
  const current = () =>
    pages.includes(location.hash.slice(1)) ? location.hash.slice(1) : "guide";
  const [page, set] = useState(current),
    [id, pick] = useState("20121");
  const labels = [
    t("Try it", "Essai"),
    t("Inspection", "Inspection"),
    t("Experiments", "Expériences"),
    t("Stress lab", "Robustesse"),
    t("Review", "Revue"),
    t("Costs", "Coûts"),
    t("Case study", "Étude de cas"),
    t("Local API", "API locale"),
  ];
  useEffect(() => {
    const onChange = () => {
      set(current());
      window.scrollTo(0, 0);
      document.querySelector("main")?.focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  const Page = [Guide, Inspector, Experiments, Lab, Queue, Cost, Story, Live][
    pages.indexOf(page)
  ];
  return (
    <>
      <header>
        <div className="top flex">
          <a href="#guide" className="brand">
            <svg
              width="48"
              height="34"
              viewBox="0 0 48 34"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M2 17Q24 -10 46 17Q24 44 2 17Z" />
              <circle cx="24" cy="17" r="9" />
              <path stroke="#ffb448" d="M24 0v11m0 12v11M7 17h11m12 0h11" />
              <circle cx="24" cy="17" r="3" fill="#ffb448" stroke="none" />
            </svg>
            The Doubting Eye
          </a>
          <div className="flex">
            <small>
              {page === "live"
                ? t("Local inference", "Inférence locale")
                : t("Recorded data", "Données enregistrées")}
            </small>
            <button aria-label={t("Français", "English")} onClick={toggle}>
              {fr ? "EN" : "FR"} ⇄
            </button>
          </div>
        </div>
      </header>
      <nav>
        {pages.map((p, i) => (
          <a
            key={p}
            href={"#" + p}
            aria-current={page === p ? "page" : undefined}
          >
            {labels[i]}
          </a>
        ))}
      </nav>
      <main tabIndex={-1}>
        <Page
          initial={id}
          open={(id: string) => {
            pick(id);
            location.hash = "inspection";
          }}
        />
      </main>
      <footer>
        {t(
          "Research prototype · Adapted KSDD2 scans and overlays",
          "Prototype de recherche · Images KSDD2 adaptées et masques",
        )}{" "}
        © Kolektor Group /{" "}
        <a href="https://www.vicos.si/resources/kolektorsdd2/">ViCoS Lab</a> ·{" "}
        <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">
          CC BY-NC-SA 4.0
        </a>
      </footer>
    </>
  );
}
function App() {
  const [fr, set] = useState(() => {
    try {
      return localStorage.getItem("eye-language") === "fr";
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.lang = fr ? "fr" : "en";
    try {
      localStorage.setItem("eye-language", document.documentElement.lang);
    } catch {}
  }, [fr]);
  return (
    <Local.Provider value={fr}>
      <Shell toggle={() => set(!fr)} />
    </Local.Provider>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
