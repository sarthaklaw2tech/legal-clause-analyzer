"use strict";

const LABEL = {
  non_compliant: "Likely violation, check with a lawyer", // see nameViolations
  needs_review: "Risky",
  no_issue_found: "No issue found",
  not_covered: "Not checked",
};
const ABOUT = {
  non_compliant: "",
  needs_review: "There may be a problem, but it depends on a missing fact, an unconfirmed source, " +
    "a law not yet in force, or judgement. The Word report calls these Needs review.",
  no_issue_found: "A rule or the AI looked at it and found no problem. A problem can remain.",
  not_covered: "No rule looked at it, and no AI read it. This is not a pass. Read it yourself next to the laws below.",
};
/* A rule can be wrong, so its result is stated as settled only after a lawyer approved it. */
function nameViolations(confirmed) {
  LABEL.non_compliant = confirmed ? "Violates the law" : "Likely violation, check with a lawyer";
  ABOUT.non_compliant = confirmed ? "A rule says that the wording breaks the law."
    : "A draft rule or the AI says that the wording breaks the law. No lawyer has checked that yet, and it can be wrong.";
}
const UNKNOWN = "unknown";
const MAX_MB = 30;

const $ = (id) => document.getElementById(id);
let file = null;
let answers = {}; // fact: position of the chosen option, or UNKNOWN
let asked = []; // the questions now on the page

/* Text always goes in as text, so nothing inside a contract can act as code. */
function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes || {})) node.setAttribute(key, value);
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== ""));
  return node;
}

function plural(n, one, many) {
  return n + " " + (n === 1 ? one : many || one + "s");
}

/* Who reads the clauses */

const engine = () => document.querySelector("input[name=engine]:checked").value;
let ai = null; // what the computer can do now, from /ai
let watching = 0;

async function loadAi() {
  const response = await fetch("ai");
  ai = await response.json();
  showLocal();
  $("online-needs").hidden = ai.online.available;
  $("online-needs").textContent = ai.online.needs;
  if (!$("model").options.length) $("model").replaceChildren(...ai.online.models.map((m) => el("option", { value: m.id }, m.label)));
}

const localReady = () => ai && ai.local.models.includes(ai.local.model);

function showLocal() {
  const again = el("button", { type: "button", class: "plain" }, "Look again");
  again.addEventListener("click", () => loadAi().catch(() => {}));
  const box = $("local-setup");
  const d = ai.local.download;
  if (localReady()) {
    box.replaceChildren(el("p", {}, el("b", {}, "Ready. "), `The model ${ai.local.model} is on this computer.`));
  } else if (!ai.local.running) {
    box.replaceChildren(el("p", {}, "This needs Ollama, a free program that runs AI models on your own computer. ",
      el("a", { href: "https://ollama.com/download", target: "_blank", rel: "noreferrer noopener" }, "Download Ollama"),
      ", install it and open it. Then come back here."), again);
  } else if (d.state === "running") {
    const done = d.total ? Math.floor(100 * d.done / d.total) : 0;
    box.replaceChildren(el("p", {}, `Downloading the model: ${done}%. This happens once. Keep this page open.`),
      el("progress", { max: 100, value: done, "aria-label": "Download" }));
    clearTimeout(watching);
    watching = setTimeout(() => loadAi().catch(() => {}), 1500);
  } else {
    const get = el("button", { type: "button", class: "plain" }, "Download the free model");
    get.addEventListener("click", async () => { ai = await post("ai/download"); showLocal(); });
    box.replaceChildren(el("p", {}, d.state === "failed" ? el("b", {}, d.error + " ") : null,
      `Ollama is open. It still needs the model. ${ai.local.about}`), get);
  }
}

function chooseEngine() {
  $("local-setup").hidden = engine() !== "local";
  $("online-setup").hidden = engine() !== "online";
  showError("");
  if (engine() !== "rules") loadAi().catch(() => showError("The checker did not answer. If its window was closed, start it again."));
}

/* Upload and questions */

function choose(chosen) {
  if (!chosen) return;
  file = chosen;
  $("file-label").replaceChildren(el("b", {}, file.name));
  $("file-help").textContent = "Ready to check. Choose again to use a different file.";
  showError("");
}

function facts() {
  const given = {};
  for (const q of asked) {
    const answer = answers[q.fact];
    if (answer !== undefined && answer !== UNKNOWN) given[q.fact] = q.options[answer].value;
  }
  return given;
}

async function post(path, body, more, signal) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST", body, signal,
      headers: { "X-Facts": encodeURIComponent(JSON.stringify(facts())), ...more },
    });
  } catch {
    throw new Error("The checker did not answer. If its window was closed, start it again. " +
      "If the contract was moved or changed after you chose it, choose it again.");
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

let latest = 0;
async function loadQuestions() {
  const turn = ++latest;
  $("questions").setAttribute("aria-busy", "true");
  const found = await post("questions");
  if (turn !== latest) return;
  $("questions").setAttribute("aria-busy", "false");
  const before = asked.map((q) => q.fact).join();
  // The other questions depend on the kind of agreement, so wait for it.
  asked = found.filter((q) => answers.agreement_type !== undefined || ["agreement_type", "state"].includes(q.fact));
  if (asked.map((q) => q.fact).join() === before) return;
  const focused = document.activeElement && document.activeElement.id;
  $("questions").replaceChildren(...asked.map(question));
  if (focused && $(focused)) $(focused).focus();
}

function question(q) {
  const set = (value) => {
    answers[q.fact] = value;
    showError("");
    loadQuestions().catch((error) => showError(error.message));
  };
  if (q.options.length > 2) {
    const select = el("select", { id: q.fact },
      el("option", { value: "", disabled: "", hidden: "" }, "Choose one"),
      q.options.map((o, i) => el("option", { value: i }, o.label)),
      el("option", { value: UNKNOWN }, "I don't know"));
    select.value = answers[q.fact] ?? "";
    select.addEventListener("change", () => set(select.value));
    return el("div", { class: "question", "data-fact": q.fact }, el("label", { for: q.fact }, q.question), select);
  }
  const choices = [...q.options.map((o, i) => [String(i), o.label]), [UNKNOWN, "I don't know"]];
  return el("fieldset", { class: "question", "data-fact": q.fact }, el("legend", {}, q.question),
    el("div", { class: "choices" }, choices.map(([value, label]) => {
      const input = el("input", { type: "radio", name: q.fact, id: q.fact + "-" + value, value });
      input.checked = answers[q.fact] === value;
      input.addEventListener("change", () => set(value));
      return el("label", {}, input, label);
    })));
}

function showError(text) {
  $("error").textContent = text;
  $("error").hidden = !text;
}

async function submit(event) {
  event.preventDefault();
  if (!file) return showError("Choose a contract first.");
  if (file.size > MAX_MB * 1024 * 1024) return showError(`This file is larger than ${MAX_MB} MB. Save a smaller copy and try again.`);
  try {
    await loadQuestions(); // the last answer may have added a question that is not on the page yet
  } catch (error) {
    return showError(error.message);
  }
  const open = asked.filter((q) => answers[q.fact] === undefined);
  if (open.length) {
    showError("Answer every question, or choose \"I don't know\". Still open: " + open.map((q) => q.label).join(", ") + ".");
    return;
  }
  if (engine() === "local" && !ai) await loadAi().catch(() => {}); // a quick click, before the first answer
  if (engine() === "local" && !localReady()) return showError("The free AI is not ready yet. Follow the steps under it, or choose “Fixed rules only”.");
  if (engine() === "online" && !$("key").value.trim()) return showError("Type your Anthropic API key, or choose another way to read the clauses.");
  showError("");
  $("go").disabled = true;
  $("go").textContent = "Checking the clauses…";
  $("wait").textContent = "A short contract takes a few seconds. A long one can take a minute. Keep this page open.";
  try {
    showResult(await post("check", file, { "X-File-Name": encodeURIComponent(file.name) }));
  } catch (error) {
    showError(error.message);
  } finally {
    $("go").disabled = false;
    $("go").textContent = "Check this contract";
    $("wait").textContent = "";
  }
}

/* A made-up contract with its answers filled in, so that anyone can see a result in one step. */
async function showSamples() {
  const response = await fetch("samples");
  const found = response.ok ? await response.json() : [];
  $("sample-list").replaceChildren(...found.map((s) => {
    const button = el("button", { type: "button", class: "plain" }, s.label);
    button.addEventListener("click", () => trySample(s, button));
    return button;
  }));
  $("samples").hidden = !found.length;
}

async function trySample(sample, button) {
  if ($("go").disabled) return;
  button.disabled = true;
  try {
    const response = await fetch("samples/" + sample.file);
    if (!response.ok) throw new Error("The made-up contract could not be opened. Choose a file instead.");
    choose(new File([await response.blob()], sample.file));
    answers = { ...sample.answers };
    // Each answer can add a question, so ask until nothing new comes.
    for (let before = -1; before !== asked.length;) {
      before = asked.length;
      await loadQuestions();
    }
    $("questions").replaceChildren(...asked.map(question)); // show these answers in questions already on the page
    $("form").requestSubmit();
  } catch (error) {
    showError(error instanceof TypeError ? "The checker did not answer. If its window was closed, start it again." : error.message);
  } finally {
    button.disabled = false;
  }
}

/* Result */

const mark = (status) => el("span", { class: "mark " + status, "aria-hidden": "true" });

function headline(r, count) {
  const bits = [];
  const word = r.parts.every((p) => p.is_clause || !["non_compliant", "needs_review"].includes(p.status)) ? "clause" : "part";
  if (count.non_compliant) bits.push(r.violations_confirmed
    ? plural(count.non_compliant, word + " violates", word + "s violate") + " the law"
    : plural(count.non_compliant, word + " is a likely violation", word + "s are likely violations"));
  if (count.needs_review) bits.push(plural(count.needs_review, word + " is risky", word + "s are risky"));
  if (r.missing.length) bits.push(plural(r.missing.length, "term") + " may be missing");
  if (!bits.length) return "No problem was flagged, but this is not a pass";
  return bits.length > 1 ? bits.slice(0, -1).join(", ") + " and " + bits.at(-1) : bits[0];
}

function more(f, skipReason) {
  const row = (name, text) => text ? el("p", {}, el("b", {}, name + ": "), text) : null;
  return el("details", {}, el("summary", {}, "Sources and notes"),
    skipReason ? row("Why it matters", f.reason) : null,
    row("Applies to", f.applies),
    row("Words that led here", f.where ? "" : f.evidence.join(", ")),
    row("Notes", f.notes.join("\n")),
    row("Rule", f.rule),
    el("p", {}, el("b", {}, "Source: "), f.sources.flatMap((s, i) => [i ? "; " : "",
      /^https?:/.test(s.url) ? el("a", { href: s.url, target: "_blank", rel: "noreferrer noopener" }, s.name) : s.name])));
}

function change(name, f) {
  return f.suggestion ? el("p", { class: "change" }, el("b", {}, name), f.suggestion) : null;
}

/* "Not yet reviewed" stays on every finding until a lawyer approves its rule. */
function status(text, f) {
  const [rule, review] = f.rule.split(". ");
  return el("p", { class: "status" }, review === "Approved" ? null : el("span", { class: "tag" }, review),
    f.found_by === "ai" ? el("span", { class: "tag" }, "Found by AI, not confirmed by a rule") : null,
    f.found_by === "meaning" ? el("span", { class: "tag" }, "Found by the everyday-wording reader, not confirmed by a rule") : null,
    [text, f.found_by === "rule" ? `Rule ${rule}.` : ""].filter(Boolean).join(" "));
}

function finding(f, partName, partStatus, shown) {
  const settled = f.verdict === "no_issue_found";
  // A clause can have several findings. Name the result of each one that differs from the clause's own.
  const differs = settled || (partStatus && f.verdict !== partStatus);
  const whole = shown && f.quote.replace(/\s+/g, " ").trim() === shown.replace(/\s+/g, " ").trim(); // it stands above already
  return el("div", { class: "finding " + f.verdict },
    el("h3", {}, (differs ? LABEL[f.verdict] + ": " : "") + f.finding),
    f.quote && !whole ? el("blockquote", { class: "quote" },
      f.where === partName || !f.where ? "" : el("b", {}, f.where + "\n"), f.passage || f.quote) : null,
    el("p", { class: "law" }, f.law),
    el("p", { class: "reason" }, settled ? "Tested for: " + f.looks_for : (f.found_by === "ai" ? "What this law says: " : "") + f.reason),
    f.only_if ? el("p", { class: "only" }, el("b", {}, "Only if: "), f.only_if) : null,
    settled ? null : change("What to change", f),
    status(settled || !f.severity ? "" : `Severity: ${f.severity}.`, f),
    more(f, settled));
}

function group(status, title, about, entries, id) {
  return entries.length ? el("section", { class: "group", ...(id && { id }) },
    el("h2", {}, status ? mark(status) : null, title), el("p", { class: "about" }, about), entries) : null;
}

/* One part of the contract: its words, what was found, and the laws that matter for it. */
function card(p, i) {
  const waits = run && run.going && p.readable && !run.answers[i];
  const long = p.text.length > 900;
  return el("article", { class: "entry " + p.status, id: "part-" + i, tabindex: "-1" },
    el("h2", { class: "clause" }, mark(p.status), el("span", {}, p.name), el("small", {}, LABEL[p.status])),
    long ? el("details", { class: "whole" }, el("summary", {}, p.text.slice(0, 220).replace(/\s+\S*$/, "") + "… "),
      el("blockquote", { class: "sheet wording" }, p.text)) : el("blockquote", { class: "sheet wording" }, p.text),
    waits ? el("p", { class: "reading-now" }, run.now.has(i) ? "The AI is reading this clause…" : "The AI has not read this clause yet.") : null,
    p.findings.map((f) => finding(f, p.name, p.status, p.text)),
    p.ai && !["violation", "risk"].includes(p.ai.verdict) ? el("p", { class: "reason" }, el("b", {}, "AI reading: "), p.ai.reason) : null,
    !p.findings.length && !p.ai && !waits ? el("p", { class: "about" }, p.readable ? ABOUT.not_covered : "This part sets no terms of its own, so it was not checked.") : null,
    p.laws.length ? el("details", { class: "laws" },
      el("summary", {}, el("b", {}, "Laws that matter here: "), p.laws.map((v) => v.name).join("; ")),
      el("ul", {}, p.laws.map((v) => el("li", {}, el("b", {}, `${v.name}. ${v.title}. `), v.says + " ",
        v.from > r0.today ? `This law starts on ${v.from}. ` : "",
        el("a", { href: v.url, target: "_blank", rel: "noreferrer noopener" }, "Where to read it"))))) : null);
}

function mapItem(p, i) {
  return el("li", {}, el("a", { href: "#part-" + i, class: p.status }, mark(p.status), el("span", {}, p.name, el("small", {}, LABEL[p.status]))));
}

let r0 = null; // the result on the page
let run = null; // the AI's work on it
let showing = "all";

const counts = (r) => Object.fromEntries(Object.keys(LABEL).map((s) => [s, r.parts.filter((p) => p.status === s).length]));

function showResult(r) {
  nameViolations(r.violations_confirmed);
  r0 = { ...r, today: new Date().toISOString().slice(0, 10) };
  run = null;
  showing = "all";

  const download = el("button", { type: "button", class: "main" }, "Download the Word report");
  download.addEventListener("click", () => save(download));
  const edit = el("button", { type: "button", class: "plain" }, "Change the answers");
  edit.addEventListener("click", back);
  const again = el("button", { type: "button", class: "plain" }, "Check another contract");
  again.addEventListener("click", () => { reset(); back(); });

  const missing = r.missing.map((f) => el("article", { class: "entry needs_review" }, finding(f)));
  const manual = r.manual.map((f) => el("article", { class: "entry" }, el("div", { class: "finding" },
    el("h3", {}, "Look for this problem: " + f.looks_for), el("p", { class: "law" }, f.law), el("p", { class: "reason" }, f.reason),
    change("What to do", f),
    f.rates ? el("details", {}, el("summary", {}, "State rate"), el("p", {}, f.rates)) : null,
    status(`Not tested. Severity: ${f.severity}.`, f), more(f))));

  $("result").replaceChildren(
    el("h1", { tabindex: "-1", id: "headline" }),
    el("p", { class: "file" }, `${r.title === r.source ? "" : r.title + ". "}File: ${r.source}. Law tested as on ${r.as_of}.`),
    el("div", { id: "ai", class: "ai" }),
    el("div", { id: "summary" }),
    r.reviewed < r.rule_count ? el("p", { class: "draft" }, el("b", {}, "Not yet reviewed. "),
      `The rules, the summaries of the laws and the suggestions are drafts. A lawyer has approved ${r.reviewed} of the ${r.rule_count} rules. In tests, only about half of the rule findings on real documents were fair, and the checker missed some problems. An AI can be wrong too. Ask a lawyer before you rely on this result.`) : "",
    r.reading_notes.length ? el("div", { class: "reading" }, el("b", {}, "Check these against the original file"),
      el("ul", {}, r.reading_notes.map((n) => el("li", {}, n)))) : "",
    r.meaning_reader && r.meaning_reader.note ? el("p", { class: "file" }, r.meaning_reader.note) : "",
    el("div", { class: "actions" }, download, edit, again),
    el("div", { class: "columns" },
      el("nav", { class: "map sheet", "aria-label": "Every part of the contract" }, el("h2", {}, "The contract in order"),
        el("ol", { id: "map" }, r.parts.map(mapItem))),
      el("div", {},
        el("section", { class: "group", "aria-labelledby": "clauses" }, el("h2", { id: "clauses" }, "Clause by clause"),
          el("div", { id: "filters", class: "filters", role: "group", "aria-label": "Show only" }),
          el("div", { id: "parts" }, r.parts.map(card))),
        [group("needs_review", "Terms that may be missing", "The rules expect these terms, and no part of the contract that could be read has the wording they look for.", missing, "missing"),
          group("", "Check by hand", "These rules apply, but the wording alone cannot settle them. They were not tested.", manual),
          answersUsed(r)].filter(Boolean))));
  refresh();
  $("ask").hidden = true;
  $("result").hidden = false;
  window.scrollTo(0, 0);
  $("headline").focus();
  offerAi();
}

/* Bring the counts up to date, and the card of one part if it changed. */
function refresh(i) {
  const count = counts(r0);
  $("headline").textContent = headline(r0, count);
  $("summary").replaceChildren(summary(r0, count));
  if (i !== undefined) {
    const old = $("part-" + i);
    const open = [...old.querySelectorAll("details")].map((d) => d.open && d.className);
    const fresh = card(r0.parts[i], i);
    for (const d of fresh.querySelectorAll("details")) if (d.className && open.includes(d.className)) d.open = true;
    old.replaceWith(fresh);
    $("map").children[i].replaceWith(mapItem(r0.parts[i], i));
  }
  $("filters").replaceChildren(...[["all", "All", r0.parts.length], ...Object.keys(LABEL).map((s) => [s, LABEL[s].split(",")[0], count[s]])]
    .map(([s, name, n]) => {
      const button = el("button", { type: "button", class: "plain", "aria-pressed": String(showing === s) }, `${name} (${n})`);
      button.addEventListener("click", () => { showing = s; refresh(); });
      return button;
    }));
  r0.parts.forEach((p, n) => { $("part-" + n).hidden = showing !== "all" && p.status !== showing; });
}

/* A link in the map or the summary must also work when a filter hides its clause. */
document.addEventListener("click", (event) => {
  const link = event.target.closest && event.target.closest("a[href^='#part-']");
  if (link && $(link.hash.slice(1)).hidden) { showing = "all"; refresh(); }
});

/* The AI */

function offerAi() {
  const box = $("ai");
  const number = r0.parts.filter((p) => p.readable).length;
  if (engine() === "rules") {
    const choose = el("button", { type: "button", class: "plain" }, "Have every clause read by an AI");
    choose.addEventListener("click", () => { back(); $("engine-local").focus(); });
    return box.replaceChildren(el("p", {}, "Only the fixed rules were used, so many clauses are not checked. "), choose);
  }
  run = { engine: engine(), model: $("model").value, key: $("key").value.trim(), answers: r0.parts.map(() => null), now: new Set(),
    going: false, who: engine() === "local" ? `${ai.local.model}, on this computer` : $("model").selectedOptions[0].textContent.split(",")[0] + ", online" };
  if (run.engine === "local") return read();
  const send = el("button", { type: "button", class: "main" }, "Send the contract and read it");
  send.addEventListener("click", read);
  const no = el("button", { type: "button", class: "plain" }, "Do not send it");
  no.addEventListener("click", () => { run = null; box.replaceChildren(el("p", {}, "Nothing was sent. Only the fixed rules were used.")); });
  box.replaceChildren(el("p", {}, el("b", {}, "Nothing has been sent yet. "),
    `To read the ${plural(number, "clause")}, this whole contract goes to Anthropic over the internet. That costs roughly US$${Math.max(r0.online_cost[run.model], 0.05).toFixed(2)}, charged to your key. This is an estimate, and the real cost can differ.`),
  el("div", { class: "actions" }, send, no));
}

async function read() {
  const mine = run;
  const todo = r0.parts.map((p, i) => i).filter((i) => r0.parts[i].readable && !mine.answers[i]);
  const all = r0.parts.filter((p) => p.readable).length;
  mine.going = true;
  mine.error = "";
  mine.stop = new AbortController();
  const began = Date.now();
  let done = 0;
  const show = () => {
    if (run !== mine) return;
    const left = todo.length - done;
    const box = $("ai");
    const finished = all - r0.parts.filter((p, i) => p.readable && !mine.answers[i]).length;
    if (!mine.going) {
      const go = el("button", { type: "button", class: "main" }, "Go on");
      go.addEventListener("click", read);
      return box.replaceChildren(...(finished === all
        ? [el("p", {}, el("b", {}, `The AI has read ${all === 1 ? "the clause" : "all " + all + " clauses"}. `), `It was ${mine.who}. Its findings are marked “Found by AI”.`)]
        : [el("p", { role: "alert" }, el("b", {}, `The AI stopped after ${finished} of ${all} clauses. `), mine.error), go]));
    }
    const minutes = done ? Math.ceil((Date.now() - began) / done * left / 60000) : 0;
    const stop = el("button", { type: "button", class: "plain" }, "Stop");
    stop.addEventListener("click", () => mine.stop.abort());
    box.replaceChildren(el("p", {}, el("b", {}, `The AI is reading: ${finished} of ${all} clauses done. `),
      minutes ? `About ${plural(minutes, "minute")} left. ` : "", "You can read the results below while it works."),
    el("progress", { max: all, value: finished, "aria-label": "Clauses read" }), stop);
  };
  const one = async (i) => {
    mine.now.add(i);
    refresh(i);
    try {
      const online = mine.engine === "online";
      const parts = r0.parts.map((p, n) => [n, p]).filter(([n, p]) => online ? p.readable : n === i);
      const found = await post("ai/read", JSON.stringify({ engine: mine.engine, model: mine.model, key: online ? mine.key : "",
        parts: parts.map(([, p]) => [p.name, p.text]), index: parts.findIndex(([n]) => n === i) }), {}, mine.stop.signal);
      if (run !== mine) return;
      mine.answers[i] = found.answer;
      add(r0.parts[i], found);
      done += 1;
    } finally {
      mine.now.delete(i);
      if (run === mine) { refresh(i); show(); }
    }
  };
  for (const i of todo) refresh(i);
  show();
  try {
    // The first request lets the service keep the contract at hand, so the next ones cost less.
    const queue = [...todo];
    if (queue.length) await one(queue.shift());
    const worker = async () => { while (queue.length && !mine.stop.signal.aborted && run === mine) await one(queue.shift()); };
    await Promise.all(Array.from({ length: mine.engine === "online" ? 4 : 1 }, worker));
  } catch (error) {
    mine.error = mine.stop.signal.aborted ? "You stopped it." : error.message;
    mine.stop.abort();
  }
  mine.going = false;
  if (run !== mine) return;
  for (const i of todo) if (!mine.answers[i]) refresh(i);
  show();
}

const ORDER = ["non_compliant", "needs_review", "no_issue_found", "not_covered"];

function add(part, found) {
  part.ai = found.answer;
  if (found.finding) part.findings.push(found.finding);
  part.findings.sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict));
  const verdicts = part.findings.map((f) => f.verdict).concat(part.ai.verdict === "fine" ? ["no_issue_found"] : []);
  if (verdicts.length) part.status = ORDER.find((s) => verdicts.includes(s));
}

/* How many parts got each result, and what to fix first. */
function summary(r, count) {
  const short = {
    non_compliant: r.violations_confirmed ? "A rule says the wording breaks the law." : "A draft rule or the AI says the wording breaks the law.",
    needs_review: "There may be a problem. Check it.",
    no_issue_found: "A rule or the AI found no problem. One can remain.",
    not_covered: "No rule or AI looked at it. This is not a pass, so read it yourself.",
  };
  // The AI gives no severity. Its findings stand with the serious ones.
  const rank = (f) => f.severity ? ["Critical", "High", "Medium", "Low"].findIndex((s) => f.severity.startsWith(s)) : 1;
  const flagged = ["non_compliant", "needs_review"].flatMap((s) => r.parts.flatMap((p, i) =>
    p.findings.filter((f) => f.verdict === s).map((f) => ({ f, name: p.name, link: "#part-" + i })))
    .sort((a, b) => rank(a.f) - rank(b.f)));
  const first = [...flagged, ...r.missing.map((f) => ({ f, name: "Missing term", link: "#missing" }))]
    .filter((x, i, all) => all.findIndex((y) => (y.f.suggestion || y.f.finding) === (x.f.suggestion || x.f.finding)) === i).slice(0, 5);
  return el("section", { class: "summary", "aria-label": "Summary" },
    el("div", {}, el("h2", {}, `The ${r.parts.length} parts of this contract`),
      el("dl", {}, Object.keys(LABEL).map((s) => el("div", {}, mark(s), el("dt", {}, `${LABEL[s]}: ${count[s]}`), el("dd", {}, short[s]))))),
    first.length ? el("div", {}, el("h2", {}, "Look at these first"), el("ol", {}, first.map(({ f, name, link }) =>
      el("li", {}, el("a", { href: link }, name), ": " + (f.suggestion || f.finding))))) : null);
}

function answersUsed(r) {
  return el("section", { class: "group" }, el("h2", {}, "Your answers"),
    el("p", { class: "about" }, "The result depends on these. They were not compared with the contract."),
    el("ul", { class: "facts" },
      r.facts.map((f) => el("li", {}, f.label + ": " + f.answer)),
      r.facts_missing.map((f) => el("li", {}, el("b", {}, f.label + ": not known. "), plural(f.rules, "rule") + " could not be fully applied."))));
}

async function save(button) {
  let report = r0.report;
  if (run && run.answers.some(Boolean)) {
    button.disabled = true;
    try {
      const said = JSON.stringify({ who: run.who, answers: run.answers });
      report = (await post("report", new Blob([said, "\n", file]), { "X-File-Name": encodeURIComponent(file.name) })).report;
    } catch (error) {
      return $("ai").append(el("p", { role: "alert" }, error.message));
    } finally {
      button.disabled = false;
    }
  }
  const bytes = Uint8Array.from(atob(report), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" }));
  el("a", { href: url, download: r0.report_name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function back() {
  if (run && run.stop) run.stop.abort();
  run = null;
  $("result").replaceChildren();
  $("result").hidden = true;
  $("ask").hidden = false;
  window.scrollTo(0, 0);
}

function reset() {
  file = null;
  answers = {};
  asked = [];
  $("questions").replaceChildren();
  const reader = engine();
  const key = $("key").value;
  $("form").reset();
  $("engine-" + reader).checked = true;
  $("key").value = key;
  $("file-label").replaceChildren(el("b", {}, "Choose a contract"), " or drop it here");
  $("file-help").textContent = `PDF or Word (.docx), up to ${MAX_MB} MB. Scanned pages cannot be read.`;
  loadQuestions().catch((error) => showError(error.message));
}

$("file").addEventListener("change", () => choose($("file").files[0]));
$("form").addEventListener("submit", submit);
for (const kind of ["dragover", "dragleave", "drop"]) {
  // The whole window, so that a near miss does not make the browser open the contract instead.
  window.addEventListener(kind, (event) => {
    event.preventDefault();
    $("drop").classList.toggle("over", kind === "dragover");
    if (kind === "drop" && !$("ask").hidden) choose(event.dataTransfer.files[0]);
  });
}
for (const choice of document.querySelectorAll("input[name=engine]")) choice.addEventListener("change", chooseEngine);
reset();
loadAi().then(() => {
  if (!localReady() || engine() !== "rules") return;
  $("engine-local").checked = true; // the best choice that is free, private and ready
  chooseEngine();
}).catch(() => {});
showSamples().catch(() => {}); // the page works without them
