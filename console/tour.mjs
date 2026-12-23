import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { copyFileSync } from "node:fs";
const browser = await chromium.launch({ channel: "chrome" });
const ff = spawn(
  "ffmpeg",
  [
    "-loglevel",
    "error",
    "-y",
    "-f",
    "image2pipe",
    "-framerate",
    "12",
    "-i",
    "-",
    "-vf",
    "fps=24,format=yuv420p",
    "-c:v",
    "libx264",
    "-crf",
    "18",
    "-movflags",
    "+faststart",
    "../reports/tour.mp4",
  ],
  { stdio: ["pipe", "inherit", "inherit"] },
);
try {
  const p = await browser.newPage({ viewport: { width: 1370, height: 910 } });
  await p.emulateMedia({ reducedMotion: "reduce" });
  await p.goto(new URL("./dist/index.html", import.meta.url).href);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  const capture = async (n = 1) => {
    await p.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map((i) => i.decode()));
    });
    const frame = await p.screenshot();
    for (let i = 0; i < n; i++)
      if (!ff.stdin.write(frame)) await once(ff.stdin, "drain");
  };
  const slide = async (from, to) => {
    const slider = p.getByLabel("Compare raw and overlay");
    const box = await slider.boundingBox();
    await p.mouse.move(box.x + from * box.width, box.y + 10);
    await p.mouse.down();
    for (let i = 0; i <= 16; i++) {
      await p.mouse.move(
        box.x + (from + ((to - from) * i) / 16) * box.width,
        box.y + 10,
      );
      await capture();
    }
    await p.mouse.up();
  };
  const nav = async (hash) => {
    await p.locator('nav a[href="#' + hash + '"]').click();
    await p.locator('nav a[aria-current][href="#' + hash + '"]').waitFor();
  };
  const vote = async (d) => {
    await p.locator("[data-choice=" + d + "]").click();
    await p.locator("[aria-live]").waitFor();
  };
  const next = () => p.locator("[data-next]").click();
  await capture(36);
  await vote("FAIL");
  await capture(24);
  await slide(0.12, 0.77);
  await slide(0.77, 0.08);
  await next();
  await capture(18);
  await vote("REVIEW");
  await capture(50);
  await next();
  await capture(24);
  await vote("PASS");
  await capture(52);
  await p.locator("[data-open]").click();
  await p.locator('h1:has-text("20969")').waitFor();
  await click("Reference");
  await capture(34);
  await nav("lab");
  await p.locator("select").selectOption("Lighting");
  for (let i = 0; i < 5; i++) {
    await p.getByLabel("Severity").fill(String(i));
    await capture(8);
  }
  await capture(20);
  await nav("experiments");
  await capture(48);
  await p
    .locator(".pair")
    .first()
    .evaluate((e) => e.scrollIntoView());
  await capture(42);
  await nav("story");
  await capture(42);
  await nav("guide");
  await capture(20);
  for (const name of [
    "cover",
    "start",
    "line",
    "conflict",
    "miss",
    "mobile",
    "experiments",
    "stress",
  ])
    copyFileSync(
      "preview/" + name + ".png",
      "../reports/" + (name === "line" ? "console" : name) + ".png",
    );
} finally {
  const done = once(ff, "close");
  ff.stdin.end();
  await browser.close();
  if ((await done)[0] !== 0) throw Error("Video encoding failed");
}
