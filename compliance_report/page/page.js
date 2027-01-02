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
  no_issue_found: "The points that the rules test are fine. Other points were not tested.",
  not_covered: "No rule looked at these. This is not a pass. Read them yourself.",
};
/* A rule can be wrong, so its result is stated as settled only after a lawyer approved it. */
function nameViolations(confirmed) {
  LABEL.non_compliant = confirmed ? "Violates the law" : "Likely violation, check with a lawyer";
  ABOUT.non_compliant = confirmed ? "A rule says that the wording breaks the law."
    : "A draft rule says that the wording breaks the law. No lawyer has approved that rule yet, and it can be wrong.";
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

async function post(path, body, more) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST", body,
      headers: { "X-Facts": encodeURIComponent(JSON.stringify(facts())), ...more },
    });
  } catch {
    throw new Error("The contract checker did not answer. If its window was closed, start it again. " +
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
    showError(error instanceof TypeError ? "The contract checker did not answer. If its window was closed, start it again." : error.message);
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
    f.found_by === "meaning" ? el("span", { class: "tag" }, "Found by the everyday-wording reader, not confirmed by a rule") : null,
    [text, f.found_by === "meaning" ? "" : `Rule ${rule}.`].filter(Boolean).join(" "));
}

function finding(f, part, partStatus) {
  const settled = f.verdict === "no_issue_found";
  // A clause can have several findings. Name the result of each one that differs from the clause's own.
  const differs = settled || (partStatus && f.verdict !== partStatus);
  return el("div", { class: "finding " + f.verdict },
    el("h3", {}, (differs ? LABEL[f.verdict] + ": " : "") + f.finding),
    f.quote ? el("blockquote", { class: "sheet wording" },
      f.where === part ? "" : el("b", {}, f.where + "\n"), f.passage || f.quote) : null,
    f.passage ? el("details", { class: "whole" }, el("summary", {}, "Show the whole clause"),
      el("blockquote", { class: "sheet wording" }, f.quote)) : null,
    el("p", { class: "law" }, f.law),
    el("p", { class: "reason" }, settled ? "Tested for: " + f.looks_for : f.reason),
    f.only_if ? el("p", { class: "only" }, el("b", {}, "Only if: "), f.only_if) : null,
    settled ? null : change("What to change", f),
    status(settled ? "" : `Severity: ${f.severity}.`, f),
    more(f, settled));
}

function group(status, title, about, entries, id) {
  return entries.length ? el("section", { class: "group", ...(id && { id }) },
    el("h2", {}, status ? mark(status) : null, title), el("p", { class: "about" }, about), entries) : null;
}

function flagged(r, status) {
  const entries = r.parts.map((p, i) => p.status === status
    ? el("article", { class: "entry " + status, id: "part-" + i }, el("p", { class: "clause" }, p.name), p.findings.map((f) => finding(f, p.name, p.status))) : null);
  return group(status, LABEL[status], ABOUT[status], entries.filter(Boolean));
}

function opening(part) {
  const words = part.text.split(/\s+/);
  return /^(Clause|Article|Section) [\w.]+$/i.test(part.name) ? part.name + ". " + words.slice(0, 7).join(" ") + "…" : part.name;
}

function showResult(r) {
  nameViolations(r.violations_confirmed);
  const count = Object.fromEntries(Object.keys(LABEL).map((s) => [s, r.parts.filter((p) => p.status === s).length]));

  const download = el("button", { type: "button", class: "main" }, "Download the Word report");
  download.addEventListener("click", () => save(r));
  const edit = el("button", { type: "button", class: "plain" }, "Change the answers");
  edit.addEventListener("click", back);
  const again = el("button", { type: "button", class: "plain" }, "Check another contract");
  again.addEventListener("click", () => { reset(); back(); });

  const title = el("h1", { tabindex: "-1" }, headline(r, count));
  const missing = r.missing.map((f) => el("article", { class: "entry needs_review" }, finding(f)));
  const manual = r.manual.map((f) => el("article", { class: "entry" }, el("div", { class: "finding" },
    el("h3", {}, "Look for this problem: " + f.looks_for), el("p", { class: "law" }, f.law), el("p", { class: "reason" }, f.reason),
    change("What to do", f),
    f.rates ? el("details", {}, el("summary", {}, "State rate"), el("p", {}, f.rates)) : null,
    status(`Not tested. Severity: ${f.severity}.`, f), more(f))));
  const notChecked = r.parts.map((p, i) => p.status === "not_covered"
    ? el("details", { class: "row", id: "part-" + i }, el("summary", {}, opening(p)), el("blockquote", { class: "sheet wording" }, p.text)) : null).filter(Boolean);

  const map = el("nav", { class: "map sheet", "aria-label": "Every part of the contract" },
    el("h2", {}, "The contract in order"),
    el("ol", {}, r.parts.map((p, i) => {
      const link = el("a", { href: "#part-" + i, class: p.status }, mark(p.status), el("span", {}, p.name, el("small", {}, LABEL[p.status])));
      link.addEventListener("click", () => { if ($("part-" + i).tagName === "DETAILS") $("part-" + i).open = true; });
      return el("li", {}, link);
    })));

  $("result").replaceChildren(
    title,
    el("p", { class: "file" }, `${r.title === r.source ? "" : r.title + ". "}File: ${r.source}. Law tested as on ${r.as_of}.`),
    summary(r, count),
    r.reviewed < r.rule_count ? el("p", { class: "draft" }, el("b", {}, "Not yet reviewed. "),
      `The rules and suggestions are drafts. A lawyer has approved ${r.reviewed} of the ${r.rule_count} rules. In tests, only about half of the findings on real documents were fair, and the checker missed some problems. Ask a lawyer before you rely on this result.`) : "",
    r.reading_notes.length ? el("div", { class: "reading" }, el("b", {}, "Check these against the original file"),
      el("ul", {}, r.reading_notes.map((n) => el("li", {}, n)))) : "",
    r.meaning_reader && r.meaning_reader.note ? el("p", { class: "file" }, r.meaning_reader.note) : "",
    el("div", { class: "actions" }, download, edit, again),
    el("div", { class: "columns" }, map, el("div", {}, [
      flagged(r, "non_compliant"),
      flagged(r, "needs_review"),
      group("needs_review", "Terms that may be missing", "The rules expect these terms, and no part of the contract that could be read has the wording they look for.", missing, "missing"),
      group("", "Check by hand", "These rules apply, but the wording alone cannot settle them. They were not tested.", manual),
      group("not_covered", LABEL.not_covered, ABOUT.not_covered, notChecked),
      flagged(r, "no_issue_found"),
      answersUsed(r),
    ].filter(Boolean))));
  $("ask").hidden = true;
  $("result").hidden = false;
  window.scrollTo(0, 0);
  title.focus();
}

/* How many parts got each result, and what to fix first. */
function summary(r, count) {
  const short = {
    non_compliant: r.violations_confirmed ? "A rule says the wording breaks the law." : "A draft rule says the wording breaks the law.",
    needs_review: "There may be a problem. Check it.",
    no_issue_found: "Only some points were tested, so a problem can remain.",
    not_covered: "No rule looked at it. This is not a pass, so read it yourself.",
  };
  const rank = (f) => ["Critical", "High", "Medium", "Low"].findIndex((s) => f.severity.startsWith(s));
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

function save(r) {
  const bytes = Uint8Array.from(atob(r.report), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" }));
  el("a", { href: url, download: r.report_name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function back() {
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
  $("form").reset();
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
reset();
showSamples().catch(() => {}); // the page works without them
