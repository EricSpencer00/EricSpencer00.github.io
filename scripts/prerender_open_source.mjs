#!/usr/bin/env node
// Write the homepage's GitHub and Hugging Face lists into index.html at build
// time, so crawlers and link previews see the repos and models instead of
// "Loading repos…". It runs the page's own inline script against the live APIs,
// so the categories, pins and skip list stay defined in one place (build.py).
// The script still runs in the browser and refreshes both lists on each visit.
//
//     node scripts/prerender_open_source.mjs
//
// Set GITHUB_TOKEN to avoid the unauthenticated API rate limit. When an API
// cannot be reached, that list keeps its loading placeholder and the build
// continues.

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const PAGE = resolve(ROOT, "index.html");
const TIMEOUT_MS = 90_000;

const PLACEHOLDERS = {
  "gh-repos": '<div id="gh-repos">\n<p class="loading" id="gh-loading">Loading repos&hellip;</p>\n</div>',
  "hf-list": '<div id="hf-list">\n<p class="loading" id="hf-loading">Loading Hugging Face models&hellip;</p>\n</div>',
};

const page = readFileSync(PAGE, "utf8");
const inline = [...page.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map((match) => match[1])
  .filter((code) => code.includes("getElementById('gh-repos')"));
if (inline.length !== 1) {
  console.log("prerender_open_source: list script not found; index.html left as is");
  process.exit(0);
}

// Which APIs answered with data. A list whose API failed is not written,
// because the script would otherwise render it from pins alone.
const answered = { github: false, huggingface: false };
const token = process.env.GITHUB_TOKEN;

async function buildFetch(url, options = {}) {
  if (url.startsWith("/")) {
    try {
      const body = readFileSync(resolve(ROOT, `.${url.split("?")[0]}`), "utf8");
      return { ok: true, json: async () => JSON.parse(body) };
    } catch {
      return { ok: false, json: async () => ({}) };
    }
  }
  const headers = { ...(options.headers || {}), "User-Agent": "ericspencer.us-build" };
  if (token && url.startsWith("https://api.github.com/")) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(url, { ...options, headers, signal: AbortSignal.timeout(30_000) });
  if (response.ok) {
    if (url.startsWith("https://api.github.com/")) answered.github = true;
    if (url.startsWith("https://huggingface.co/")) answered.huggingface = true;
  } else {
    console.log(`prerender_open_source: ${response.status} from ${new URL(url).host}`);
  }
  return response;
}

const nodes = {
  "gh-repos": { innerHTML: null },
  "hf-list": { innerHTML: null },
  "gh-loading": { textContent: "" },
  "hf-loading": { textContent: "" },
};

const context = vm.createContext({
  document: { getElementById: (id) => nodes[id] || null, querySelectorAll: () => [] },
  location: { origin: "https://ericspencer.us" },
  fetch: buildFetch,
  URL,
  AbortSignal,
  console,
  setTimeout,
});
vm.runInContext(inline[0], context, { filename: "index.html#open-source" });

const settled = () =>
  (nodes["gh-repos"].innerHTML !== null || nodes["gh-loading"].textContent) &&
  (nodes["hf-list"].innerHTML !== null || nodes["hf-loading"].textContent);
const started = Date.now();
while (!settled() && Date.now() - started < TIMEOUT_MS) {
  await new Promise((done) => setTimeout(done, 200));
}

let updated = page;
const written = [];
for (const [id, api] of [["gh-repos", "github"], ["hf-list", "huggingface"]]) {
  const inner = nodes[id].innerHTML;
  if (!answered[api] || !inner || !inner.trim()) continue;
  if (!updated.includes(PLACEHOLDERS[id])) continue;
  // The browser script numbers its panels gh-rest-1, gh-rest-2, … again on each
  // render. Prefix the build-time ones so a list that fails to refresh in the
  // browser cannot share a panel id with one that did.
  const html = inner.trim().replace(/gh-rest-(\d+)/g, `gh-rest-${id}-$1`);
  updated = updated.replace(PLACEHOLDERS[id], () => `<div id="${id}">\n${html}\n</div>`);
  written.push(id);
}

if (updated !== page) writeFileSync(PAGE, updated, "utf8");
console.log(
  written.length
    ? `prerender_open_source: wrote ${written.join(", ")} into index.html`
    : "prerender_open_source: nothing written; the lists load in the browser",
);
