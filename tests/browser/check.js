// Uses the running page as a person would, with every sample contract.
//
//     node tests/browser/check.js [chromium | firefox | webkit | msedge]
//
// Start the page first. Needs: npm install --no-save playwright axe-core
"use strict";
const fs = require("fs");
const path = require("path");
const playwright = require("playwright");

const ROOT = path.join(__dirname, "..", "..");
const SAMPLES = path.join(ROOT, "samples");
const SHOTS = path.join(__dirname, "screenshots");
const ADDRESS = process.env.ADDRESS || "http://127.0.0.1:8750/";
const READER = process.env.READER || "on"; // "off" to check the page without numpy
const NO = { consumer: "No", foreign_party: "No" };
const CONTRACTS = {
  "sample_employment_agreement.docx": { agreement_type: "Employment", state: "Karnataka", worker: "No", ...NO },
  "sample_services_agreement.docx": { agreement_type: "Services", state: "Karnataka", supplier_size: "Small", public_sector_buyer: "No", ...NO },
  "sample_lease_deed.pdf": { agreement_type: "Lease", state: "Delhi", ...NO },
  "sample_nda.docx": { agreement_type: "Confidentiality (NDA)", state: "Karnataka", foreign_party: "No" },
  "sample_shareholders_agreement.docx": { agreement_type: "Shareholders or investment", state: "Maharashtra", foreign_party: "No" },
  "sample_software_agreement.docx": { agreement_type: "Software or technology", state: "Telangana", supplier_size: "Small", public_sector_buyer: "No", ...NO },
  "sample_loan_agreement.pdf": { agreement_type: "Loan", state: "Maharashtra", rbi_regulated_lender: "Yes", individual_borrower: "No", ...NO },
};
const problems = [];

function expect(ok, what) {
  console.log((ok ? "  ok    " : "  FAIL  ") + what);
  if (!ok) problems.push(what);
}

async function waitForPage() {
  for (let tries = 0; tries < 300; tries++) {
    try {
      if ((await fetch(ADDRESS)).ok) return;
    } catch { /* still installing */ }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  throw new Error("The page did not start within five minutes.");
}

async function answer(page, answers) {
  for (const [fact, label] of Object.entries(answers)) {
    const question = page.locator(`#questions [data-fact=${fact}]`);
    await question.waitFor();
    const list = question.locator("select");
    if (await list.count()) await list.selectOption({ label });
    else await question.getByLabel(label, { exact: true }).check();
    await page.waitForSelector("#questions[aria-busy=false]");
  }
}

async function accessible(page, where) {
  let source;
  try {
    source = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
  } catch {
    return console.log("  skip  accessibility (axe-core is not installed)");
  }
  await page.evaluate(source);
  const { violations } = await page.evaluate(() => axe.run());
  expect(!violations.length, `accessibility of ${where}` + violations.map((v) => `\n          ${v.id}: ${v.nodes.map((n) => n.target).join(", ")}`).join(""));
}

const fits = (page) => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

async function main() {
  const name = process.argv[2] || "chromium";
  await waitForPage();
  fs.mkdirSync(SHOTS, { recursive: true });
  const browser = name === "msedge" ? await playwright.chromium.launch({ channel: "msedge" }) : await playwright[name].launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2, bypassCSP: true });
  const page = await context.newPage();
  const visited = new Set();
  page.on("request", (request) => { if (/^https?:/.test(request.url())) visited.add(new URL(request.url()).origin); });
  page.on("pageerror", (error) => expect(false, "page error: " + error.message));

  for (const [file, answers] of Object.entries(CONTRACTS)) {
    console.log(file);
    const kind = file.split("_")[1];
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(ADDRESS);
    await page.setInputFiles("#file", path.join(SAMPLES, file));
    await answer(page, answers);
    if (kind === "employment") {
      await page.screenshot({ path: path.join(SHOTS, "questions.png"), fullPage: true });
      await accessible(page, "the questions");
    }
    await page.click("#go");
    await page.waitForSelector("#result h1");
    expect(await page.locator("#result").getByText("Not yet reviewed").count() > 0, "says that the rules are not reviewed");
    expect(!/violates? the law/i.test(await page.locator("#result").innerText()), "a likely violation is not stated as settled");
    expect(await page.getByText("The everyday-wording reader is " + READER).count() > 0, "the everyday-wording reader is " + READER);
    const unchecked = await page.locator(".map a.not_covered").count();
    expect(!unchecked || await page.getByText("This is not a pass").count() > 0, "unchecked parts are not shown as a pass");
    expect(await page.locator("#parts .laws").count() >= 5, "the laws for each clause are shown");
    for (const entry of await page.locator(".entry.non_compliant, .entry.needs_review").all()) {
      const text = await entry.innerText();
      if (!/What to change/.test(text) || !/act|code|rules|directions|circular|scheme|schedules|section/i.test(text)) expect(false, "law and suggestion in: " + text.slice(0, 120));
    }
    const [download] = await Promise.all([page.waitForEvent("download"), page.click("text=Download the Word report")]);
    expect(fs.statSync(await download.path()).size > 10000, "Word report downloads as " + download.suggestedFilename());
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(SHOTS, kind + ".png") });
    await page.screenshot({ path: path.join(SHOTS, kind + "-full.png"), fullPage: true });
    await accessible(page, "the result");
    await page.setViewportSize({ width: 360, height: 740 });
    expect(await fits(page), "fits a phone");
    await page.screenshot({ path: path.join(SHOTS, kind + "-phone.png") });
  }

  console.log("the made-up contracts on the page");
  await page.goto(ADDRESS);
  await page.locator("#sample-list button").first().waitFor();
  for (const label of ["Employment", "Loan"]) {
    await page.locator("#sample-list").getByRole("button", { name: label }).click();
    await page.waitForSelector("#result h1");
    expect(await page.locator(".entry.non_compliant").count() > 0, label + " shows a likely violation in one step");
    await page.click("text=Check another contract");
  }
  await page.locator("#sample-list").getByRole("button", { name: "Loan" }).click();
  await page.waitForSelector("#result h1");

  console.log("a file that is not a contract");
  await page.click("text=Check another contract");
  await page.setInputFiles("#file", { name: "notes.docx", mimeType: "", buffer: Buffer.from("hello") });
  await answer(page, { agreement_type: "Lease", state: "I don't know", consumer: "I don't know", foreign_party: "I don't know" });
  await page.click("#go");
  await page.getByText("notes.docx is not a PDF or a Word").waitFor();
  expect(await fits(page), "form fits a phone");
  await accessible(page, "the message");
  expect([...visited].join() === new URL(ADDRESS).origin, "only this computer was contacted");
  await browser.close();
  if (problems.length) throw new Error(problems.length + " checks failed");
  console.log("All checks passed.");
}

main().catch((error) => { console.error(String(error)); process.exit(1); });
