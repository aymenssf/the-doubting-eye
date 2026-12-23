import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, statSync } from "node:fs";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const p = await browser.newPage({
    viewport: { width: 1370, height: 910 },
    reducedMotion: "reduce",
  });
  p.setDefaultTimeout(5000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("requestfailed", (r) => {
    if (r.failure()?.errorText !== "net::ERR_ABORTED")
      errors.push(r.url().slice(0, 100));
  });
  mkdirSync("preview", { recursive: true });
  const shot = async (name) => {
    await p.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map((i) => i.decode()));
    });
    await p.screenshot({ path: "preview/" + name + ".png" });
  };
  const button = (name) => p.getByRole("button", { name, exact: true }).click();
  const nav = async (page) => {
    await p.locator('nav a[href="#' + page + '"]').click();
    await p.locator('nav a[aria-current][href="#' + page + '"]').waitFor();
  };
  const go = async (dir) => {
    await p.goto(new URL("./" + dir + "/index.html", import.meta.url).href);
    await p.locator("[data-choice=PASS]").waitFor();
  };
  const images = [];
  p.on("request", (r) => {
    if (r.url().endsWith(".webp")) images.push(r.url());
  });
  await go("web");
  assert(
    statSync("web/index.html").size + statSync("web/20121.webp").size < 2e6,
  );
  await shot("start");
  assert.equal(images.length, 1);
  await button("+ 2×");
  await p.getByLabel("Vertical pan").fill("85");
  await button("− 1×");
  await p.locator("[data-choice=FAIL]").click();
  await shot("reveal");
  await p.setViewportSize({ width: 1200, height: 630 });
  const cover = await p.addStyleTag({
    content: `
   nav,footer,main,.top button,.top small{display:none}
   header{height:630px;position:relative;overflow:hidden}
   .top{height:115px;position:relative;z-index:2}
   .brand{font-size:30px}
   .poster{padding:42px 54px;width:62%;position:relative;z-index:2}
   .poster h1{font-size:81px;line-height:1.04;margin:30px 0}
   .poster small{font-size:20px;color:#ffb446}
   .poster p{color:#e6e5dc;font-size:26px}
   .posterimage{position:absolute;top:0;right:0;height:100%;width:43%;object-fit:cover;object-position:center 10%;filter:brightness(1.62);mask-image:linear-gradient(to right,transparent,#000 38%)}
  `,
  });
  await p.evaluate(async () => {
    const header = document.querySelector("header");
    const panel = document.createElement("div");
    panel.className = "poster";
    panel.innerHTML =
      "<small>KSDD2 / SURFACE INSPECTION</small><h1>When should<br>AI ask for a<br>second look?</h1><p>1,004 inspections &nbsp;·&nbsp; 63 reviews &nbsp;·&nbsp; 5 missed defects</p>";
    const image = document.querySelector(".cover img").cloneNode();
    image.className = "posterimage";
    header.append(panel, image);
    await image.decode();
    await document.fonts.ready;
  });
  await p.screenshot({ path: "preview/cover.png" });
  await cover.evaluate((e) => e.remove());
  await p.setViewportSize({ width: 1370, height: 910 });
  await go("dist");
  for (const [i, d] of ["FAIL", "REVIEW", "PASS"].entries()) {
    assert.equal(await p.locator("main img").count(), 1);
    assert.equal(await p.locator("main [aria-live]").count(), 0);
    await p.locator("[data-choice=" + d + "]").click();
    assert.equal(await p.locator("main [aria-live] h2." + d).count(), 1);
    await p.locator("main input[type=range]").focus();
    await p.keyboard.press("ArrowRight");
    assert.equal(await p.locator("main input[type=range]").inputValue(), "13");
    if (i === 2) await shot("miss");
    await p.locator("[data-next]").click();
  }
  await p.locator("[data-open]").click();
  await p.locator('h1:has-text("20121")').waitFor();
  await shot("line");
  await button("Recheck");
  await p.locator("select").first().selectOption("REVIEW");
  assert.equal(await p.locator("select").nth(1).locator("option").count(), 63);
  await p.locator("select").nth(1).selectOption("20139");
  await shot("conflict");
  await nav("queue");
  await p.locator("textarea").fill("Visible scratch");
  await button("Reject");
  await p.reload();
  assert.match(await p.locator("h1").innerText(), /62/);
  await nav("lab");
  await p.locator("select").selectOption("Lighting");
  await p.getByLabel("Severity").fill("4");
  await shot("stress");
  await nav("experiments");
  await button("All policies");
  await shot("experiments");
  await p.locator(".matrix .wrong").last().click();
  assert.equal((await p.locator(".ids").innerText()).split("#").length, 6);
  await p.locator("input[type=range]").fill("5");
  await p.locator("select").selectOption("3");
  await p.locator(".matrix").first().scrollIntoViewIfNeeded();
  await shot("charts");
  await nav("cost");
  await p.locator("input").first().fill("1004");
  assert.match(await p.locator("table").innerText(), /63\.0/);
  await shot("cost");
  await nav("story");
  await button("Français");
  await p.reload();
  await p.getByRole("button", { name: "English" }).waitFor();
  await shot("story");
  for (const width of [390, 320, 768, 1280]) {
    await p.setViewportSize({ width, height: 844 });
    for (const page of [
      "cost",
      "experiments",
      "lab",
      "queue",
      "story",
      "inspection",
      "guide",
    ]) {
      await nav(page);
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        width + " " + page,
      );
    }
    if (width === 390) {
      await shot("mobile");
      assert.equal(await p.evaluate(() => scrollY), 0);
    }
  }
  await button("English");
  if (process.env.LOCAL_EYE) {
    await p.goto("http://127.0.0.1:8000/");
    await nav("live");
    await p.locator("input[type=file]").setInputFiles("../data/test/20121.png");
    await p.locator("h2.FAIL").waitFor({ timeout: 15000 });
    await shot("live");
  }
  assert.deepEqual(errors, []);
  console.log("EN + FR / web + offline / 320, 390, 768, 1280 and 1370 passed");
} finally {
  await browser.close();
}
