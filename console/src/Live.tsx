import { useState } from "react";
import { useText } from "./core";
type Result = {
  inspection_id: string;
  decision: string;
  reason: string | null;
  engine: string;
  strategy: string;
  latency_ms: number;
  evidence: string[];
  trace: { tool: string; ms?: number }[];
};
export function Live() {
  const { t, n, verdict, status } = useText();
  const [result, set] = useState<Result>(),
    [message, notify] = useState(0),
    [note, write] = useState(""),
    [busy, lock] = useState(false);
  const messages = [
    "",
    t("Inspecting…", "Inspection en cours…"),
    t(
      "Check the local API and image format.",
      "Vérifiez l’API locale et le format du fichier.",
    ),
    t("Decision saved locally.", "Décision enregistrée en local."),
    t(
      "Could not save. This case may already be reviewed.",
      "Échec de l’enregistrement. Ce cas a peut-être déjà été traité.",
    ),
  ];
  async function upload(file: File) {
    set(undefined);
    write("");
    lock(true);
    notify(1);
    const body = new FormData();
    body.append("file", file);
    try {
      const response = await fetch("/inspect", { method: "POST", body });
      if (!response.ok) throw Error();
      set(await response.json());
      notify(0);
    } catch {
      notify(2);
    } finally {
      lock(false);
    }
  }
  async function review(decision: string) {
    lock(true);
    try {
      const response = await fetch(
        "/inspections/" + result?.inspection_id + "/review",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ decision, note }),
        },
      );
      if (!response.ok) throw Error();
      notify(3);
      set(undefined);
    } catch {
      notify(4);
    } finally {
      lock(false);
    }
  }
  return (
    <>
      <small>{t("Local API", "API locale")}</small>
      <h1>{t("Inspect a surface", "Inspecter une surface")}</h1>
      <p>
        {t(
          "KSDD2-style PNG or JPEG up to 8 MB. Inputs, masks and feedback stay on this machine. A hosted policy can send numeric observations to its provider.",
          "PNG ou JPEG de type KSDD2, 8 Mo maximum. Les images, masques et avis restent ici. Une stratégie hébergée peut transmettre des observations numériques au fournisseur.",
        )}
      </p>
      <input
        aria-label={t("Upload surface", "Charger une image")}
        disabled={busy}
        type="file"
        accept="image/png,image/jpeg"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void upload(f);
          e.target.value = "";
        }}
      />
      <p role="status">{messages[message]}</p>
      {result && (
        <div className="grid">
          <section className="live">
            {result.evidence.map((src, i) => (
              <img
                src={src}
                key={src}
                alt={i ? t("Pass ", "Vue ") + i : "Original"}
              />
            ))}
          </section>
          <aside>
            <small>
              {result.engine} / {result.strategy}
            </small>
            <h2 className={result.decision}>{status(result.decision)}</h2>
            <p>
              {result.reason} · {n(result.latency_ms, 1)} ms
            </p>
            {result.trace.map((s, i) => (
              <div className="line" key={i}>
                {s.tool}
                <code>{s.ms === undefined ? "—" : n(s.ms, 1) + " ms"}</code>
              </div>
            ))}
            {result.decision === "REVIEW" && (
              <>
                <textarea
                  value={note}
                  maxLength={500}
                  onChange={(e) => write(e.target.value)}
                  aria-label={t("Reason", "Motif")}
                  placeholder={t("Why this verdict?", "Pourquoi ce verdict ?")}
                />
                {["PASS", "FAIL"].map((d) => (
                  <button
                    key={d}
                    disabled={busy || !note.trim()}
                    onClick={() => review(d)}
                  >
                    {verdict(d)}
                  </button>
                ))}
              </>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
