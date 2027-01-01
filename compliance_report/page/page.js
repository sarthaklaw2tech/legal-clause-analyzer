"use strict";

const LABEL = {
  non_compliant: "Violates the law",
  needs_review: "Risky",
  no_issue_found: "No issue found",
  not_covered: "Not checked",
};
const ABOUT = {
  non_compliant: "A rule says that the wording breaks the law. The Word report calls these Non-compliant.",
  needs_review: "There may be a problem, but it depends on a missing fact, an unconfirmed source, " +
    "a law not yet in force, or judgement. The Word report calls these Needs review.",
  no_issue_found: "A rule looked at one point in the clause and found no problem. Other points were not tested.",
  not_covered: "No rule looked at these. This is not a pass. Read them yourself.",
};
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
  const found = await post("questions");
  if (turn !== latest) return;
  // The other questions depend on the kind of agreement, so wait for it.
  asked = found.filter((q) => answers.agreement_type !== undefined || ["agreement_type", "state"].includes(q.fact));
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
  try {
    showResult(await post("check", file, { "X-File-Name": encodeURIComponent(file.name) }));
  } catch (error) {
    showError(error.message);
  } finally {
    $("go").disabled = false;
    $("go").textContent = "Check this contract";
  }
}

/* Result */

const mark = (status) => el("span", { class: "mark " + status, "aria-hidden": "true" });

function headline(r, count) {
  const bits = [];
  if (count.non_compliant) bits.push(plural(count.non_compliant, "clause violates", "clauses violate") + " the law");
  if (count.needs_review) bits.push(plural(count.needs_review, "clause is risky", "clauses are risky"));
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

function finding(f, part) {
  const settled = f.verdict === "no_issue_found";
  return el("div", { class: "finding" },
    el("h3", {}, f.finding),
    el("p", { class: "law" }, f.law),
    el("p", { class: "reason" }, settled ? "Tested for: " + f.looks_for : f.reason),
    f.only_if ? el("p", { class: "only" }, el("b", {}, "Only if: "), f.only_if) : null,
    el("p", { class: "status" }, (settled ? "" : `Severity: ${f.severity}. `) + "Rule " + f.rule.split(". Source checked")[0] + "."),
    f.quote ? el("blockquote", { class: "sheet wording" },
      f.where === part ? "" : el("b", {}, f.where + "\n"), f.quote) : null,
    more(f, settled));
}

function group(status, title, about, entries) {
  return entries.length ? el("section", { class: "group" },
    el("h2", {}, status ? mark(status) : null, title), el("p", { class: "about" }, about), entries) : null;
}

function flagged(r, status) {
  const entries = r.parts.map((p, i) => p.status === status
    ? el("article", { class: "entry " + status, id: "part-" + i }, el("p", { class: "clause" }, p.name), p.findings.map((f) => finding(f, p.name))) : null);
  return group(status, LABEL[status], ABOUT[status], entries.filter(Boolean));
}

function opening(part) {
  const words = part.text.split(/\s+/);
  return /^(Clause|Article|Section) [\w.]+$/i.test(part.name) ? part.name + ". " + words.slice(0, 7).join(" ") + "…" : part.name;
}

function showResult(r) {
  const clauses = r.parts.filter((p) => p.is_clause);
  const tally = (list) => Object.fromEntries(Object.keys(LABEL).map((s) => [s, list.filter((p) => p.status === s).length]));
  const unread = tally(clauses).not_covered;

  const download = el("button", { type: "button", class: "main" }, "Download the Word report");
  download.addEventListener("click", () => save(r));
  const change = el("button", { type: "button", class: "plain" }, "Change the answers");
  change.addEventListener("click", back);
  const again = el("button", { type: "button", class: "plain" }, "Check another contract");
  again.addEventListener("click", () => { reset(); back(); });

  const title = el("h1", { tabindex: "-1" }, headline(r, tally(r.parts)));
  const missing = r.missing.map((f) => el("article", { class: "entry needs_review" }, finding(f)));
  const manual = r.manual.map((f) => el("article", { class: "entry" }, el("div", { class: "finding" },
    el("h3", {}, "Look for this problem: " + f.looks_for), el("p", { class: "law" }, f.law), el("p", { class: "reason" }, f.reason),
    f.rates ? el("details", {}, el("summary", {}, "State rate"), el("p", {}, f.rates)) : null,
    el("p", { class: "status" }, `Not tested. Severity: ${f.severity}. Rule ` + f.rule.split(". Source checked")[0] + "."), more(f))));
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
    unread ? el("p", { class: "unchecked-line" }, mark("not_covered"),
      el("span", {}, `${unread} of ${plural(clauses.length, "clause")} ${unread === 1 ? "was" : "were"} not checked. No rule looked at ${unread === 1 ? "it" : "them"}, so read ${unread === 1 ? "it" : "them"} yourself.`)) : "",
    r.reviewed < r.rule_count ? el("p", { class: "draft" }, el("b", {}, "Not yet reviewed. "),
      `The rules are drafts. A lawyer has approved ${r.reviewed} of the ${r.rule_count}. They look for set wording, so they can miss a problem. Ask a lawyer to check this result.`) : "",
    r.reading_notes.length ? el("div", { class: "reading" }, el("b", {}, "Check these against the original file"),
      el("ul", {}, r.reading_notes.map((n) => el("li", {}, n)))) : "",
    el("div", { class: "actions" }, download, change, again),
    el("div", { class: "columns" }, map, el("div", {}, [
      flagged(r, "non_compliant"),
      flagged(r, "needs_review"),
      group("needs_review", "Terms that may be missing", "The rules expect these terms, and no part of the contract that could be read has the wording they look for.", missing),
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
