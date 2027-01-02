// Goes through the steps of the free and the online AI, with a pretend AI behind the page.
//
//     python tests/browser/page_with_fake_ai.py 8751      (in another window)
//     node tests/browser/check_ai.js [chromium | firefox | webkit]
"use strict";
const assert = require("assert");
const fs = require("fs");
const playwright = require("playwright");
const ADDRESS = process.env.ADDRESS || "http://127.0.0.1:8751/";

async function main() {
  for (let tries = 0; tries < 60; tries++) {
    if (await fetch(ADDRESS).then((r) => r.ok, () => false)) break;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  const browser = await playwright[process.argv[2] || "chromium"].launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.setDefaultTimeout(30000);
  const sent = [];
  page.on("pageerror", (error) => { throw error; });
  page.on("request", (request) => { if (request.url().endsWith("/ai/read")) sent.push(request.postData()); });
  const sample = (name) => page.locator("#sample-list").getByRole("button", { name }).click();
  await page.goto(ADDRESS);

  console.log("the free AI");
  await page.check("#engine-local");
  await page.click("text=Download the free model");
  await page.getByText("is on this computer.").waitFor();
  await sample(/shareholders/i);
  await page.getByText("The AI has read all 14 clauses").waitFor();
  assert(await page.locator("#parts").getByText("Found by AI, not confirmed by a rule").count() > 3);
  assert.equal(await page.locator("#map a.not_covered").count(), 2); // the opening and the signatures
  assert(sent.every((body) => JSON.parse(body).parts.length === 1));
  await page.getByRole("button", { name: /^Likely violation/ }).click();
  assert.equal(await page.locator("#parts > .entry:visible").count(), await page.locator("#map a.non_compliant").count());
  await page.locator("#map a").last().click(); // a hidden part comes back when its link is used
  assert(await page.locator("#parts > .entry").last().isVisible());
  const [download] = await Promise.all([page.waitForEvent("download"), page.click("text=Download the Word report")]);
  assert(fs.statSync(await download.path()).size > 10000);

  console.log("the online AI");
  await page.click("text=Check another contract");
  await page.check("#engine-online");
  await sample(/software/i);
  await page.getByText("Type your Anthropic API key").waitFor();
  await page.fill("#key", "wrong");
  sent.length = 0;
  await sample(/software/i);
  await page.getByText("Nothing has been sent yet").waitFor();
  await page.waitForTimeout(500);
  assert.equal(sent.length, 0, "the contract waits for a yes");
  await page.click("text=Send the contract and read it");
  await page.getByText("did not accept the key").waitFor();
  await page.click("text=Check another contract");
  await page.fill("#key", "sk-test");
  await sample(/software/i);
  await page.click("text=Do not send it");
  await page.getByText("Nothing was sent.").waitFor();
  await page.click("text=Change the answers");
  await page.click("#go");
  await page.click("text=Send the contract and read it");
  await page.getByText("The AI has read all 15 clauses").waitFor();
  await browser.close();
  console.log("All checks passed.");
}

main().catch((error) => { console.error(error); process.exit(1); });
