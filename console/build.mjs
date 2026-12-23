import { build } from "esbuild";
import {
  readFileSync as read,
  writeFileSync as write,
  mkdirSync,
  copyFileSync,
} from "node:fs";
const json = (path) => JSON.parse(read(path, "utf8"));
const dataset = {
  ...json("public/demo.json"),
  study: json("../reports/study.json"),
  stress: json("../reports/stress.json"),
  router: json("../reports/router.json"),
  ...json("../reports/visuals.json"),
};
const names = [
  ...Object.keys(dataset.lab),
  ...dataset.cases.flatMap((c) => [
    c.id,
    c.id + "-mask",
    c.id + "-gt",
    ...(c.obs.length > 1 ? [c.id + "-zoom"] : []),
  ]),
];
if (names.some((n) => !/^\d{5}(-[a-zA-Z]+(-[0-4])?)?$/.test(n)))
  throw Error("Unexpected image name");
const js = (
  await build({
    entryPoints: ["src/index.tsx"],
    bundle: true,
    minify: true,
    write: false,
    legalComments: "inline",
  })
).outputFiles[0].text;
const fonts = [
  ["sans", 400],
  ["sans", 600],
  ["mono", 400],
]
  .map(([family, weight]) => {
    const name = "ibm-plex-" + family;
    const file = read(
      "node_modules/@fontsource/" +
        name +
        "/files/" +
        name +
        "-latin-" +
        weight +
        "-normal.woff2",
    );
    return (
      "@font-face{font-family:Plex" +
      family +
      ";font-weight:" +
      weight +
      ";font-display:swap;src:url(data:font/woff2;base64," +
      file.toString("base64") +
      ') format("woff2")}'
    );
  })
  .join("");
const licenses = ["sans", "mono"]
  .map((f) =>
    read("node_modules/@fontsource/ibm-plex-" + f + "/LICENSE", "utf8"),
  )
  .join("\n");
for (const dir of ["web", "dist"]) {
  mkdirSync(dir, { recursive: true });
  const assets = {};
  for (const key of names) {
    const file = key + ".webp";
    if (dir === "web") copyFileSync("public/" + file, dir + "/" + file);
    assets[key] =
      dir === "web"
        ? file
        : "data:image/webp;base64," + read("public/" + file).toString("base64");
  }
  const data = JSON.stringify({ ...dataset, assets }).replaceAll(
    "<",
    "\\u003c",
  );
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The Doubting Eye · Surface inspection</title><style>${fonts}${read("src/style.css")}</style></head><body><div id="root"></div><script>window.dataset=${data};</script><script>${js.replaceAll("</script", "<\\/script")}</script><!--${licenses.replaceAll("--", "—")}--></body></html>`;
  if (
    dir === "web" &&
    Buffer.byteLength(html) + read("public/20121.webp").length >= 2000000
  )
    throw Error("Initial page exceeds 2 MB");
  write(dir + "/index.html", html);
}
