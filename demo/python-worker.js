const PYODIDE_BASE = "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/";
const FILES = [
  "demo/browser_example.py",
  "analysis/comparisons/joint_scores.py",
  "analysis/comparisons/paired_beams.jsonl",
  "analysis/comparisons/verify_results.py",
  "reports/comparisons/grid_leader_draws.json",
  "reports/comparisons/selection.json",
  "reports/comparisons/eligibility.json",
  "reports/comparisons/catalog_four_hour.json",
  "reports/comparisons/catalog_short.json",
  "reports/comparisons/rank_clicks.json",
  "reports/comparisons/kuaisar_days.json",
  "scripts/inspect_groups.py",
  "scripts/materialize_role_label_counts.py",
  "scripts/build_role_topology.py",
  "scripts/sid_map_io.py",
  "scripts/admit_sid_family.py",
  "scripts/evaluate_collision_diagnostic.py",
  "scripts/adapt_method_scores.py",
  "scripts/evaluate_fixed_candidates.py",
  "scripts/verify_table2.py",
  "docs/TOPOLOGY_PROFILE_V2_CONTRACT.md",
  "samples/synthetic_role_events.csv",
  "samples/synthetic_sid_map.csv",
  "samples/synthetic_prediction_coverage_scores.csv",
  "reports/diagnostics_mc1999_20261020/TABLE2_NULL_MEANS.json",
  "reports/diagnostics_mc1999_20261020/MC1999_RESULTS.json",
  "reports/model_reuse/RESULTS.json",
  "analysis/reuse_validation/results/two_window_sensitivity/TWO_WINDOW_SENSITIVITY.json",
  "reports/cohort_sensitivity/RESULTS.json",
];

let runtime;
const progress = message => postMessage({type: "progress", message});

// Only transient transport failures get another attempt. Parsing and digest
// checks stay outside the retry loop, including when the response is cached.
async function download(base, path) {
  for (let attempt = 0; ; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 18000 + 6000 * attempt);
    try {
      const response = await fetch(new URL(path, base), {signal: controller.signal, cache: "no-cache"});
      if (response.ok) return await response.arrayBuffer();
      if (response.status < 500 && ![408, 429].includes(response.status)) {
        throw new Error("Cannot load " + path + " (HTTP " + response.status + ").");
      }
    } catch (error) {
      if (error.name !== "AbortError" && !(error instanceof TypeError)) throw error;
    } finally {
      clearTimeout(timer);
    }
    if (attempt === 2) throw new Error("Could not download " + path + " after three attempts.");
    progress("Retrying " + path + " (attempt " + (attempt + 2) + " of 3)…");
    await new Promise(resolve => setTimeout(resolve, attempt === 0 ? 600 : 1800));
  }
}

class PythonNetworkError extends Error {}

async function loadPython() {
  try {
    const {loadPyodide} = await import(PYODIDE_BASE + "pyodide.mjs");
    return await loadPyodide({indexURL: PYODIDE_BASE});
  } catch (error) {
    if (/fetch|network|load failed|dynamically imported|module script/i.test(error.message)) {
      throw new PythonNetworkError("Could not download Python from jsDelivr.");
    }
    throw error;
  }
}

async function initialize(base) {
  progress("Loading Python in your browser…");
  const [python, resources] = await Promise.all([loadPython(), loadFiles(base)]);
  for (const {path, bytes} of resources) {
    const target = "/sidduet/" + path;
    python.FS.mkdirTree(target.slice(0, target.lastIndexOf("/")));
    python.FS.writeFile(target, bytes);
  }
  return python;
}

async function loadFiles(base) {
  const raw = await download(base, "PACKAGE_MANIFEST.json");
  const manifest = JSON.parse(new TextDecoder().decode(raw));
  const hashes = new Map(manifest.files.map(row => [row.path, row.sha256]));
  progress("Verifying SHA-256 hashes for " + FILES.length + " release files…");
  async function verifiedFile(path) {
    const bytes = new Uint8Array(await download(base, path));
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const actual = Array.from(digest, byte => byte.toString(16).padStart(2, "0")).join("");
    if (hashes.get(path) !== actual) throw new Error("Source integrity check failed: " + path);
    return {path, bytes};
  }

  const resources = [];
  const batchSize = 6;
  for (let start = 0; start < FILES.length; start += batchSize) {
    const batch = FILES.slice(start, start + batchSize);
    resources.push(...await Promise.all(batch.map(verifiedFile)));
    progress("Verified " + resources.length + " of " + FILES.length + " files. Preparing Python…");
  }
  return resources;
}

self.onmessage = async event => {
  try {
    const base = new URL("../", self.location.href);
    runtime ??= initialize(base);
    const python = await runtime;
    postMessage({type: "progress", message: "Checking shared codes, forecasts and click rankings…"});
    const result = await python.runPythonAsync(`
import json, runpy
example = runpy.run_path('/sidduet/demo/browser_example.py')
json.dumps(example['run_example']())
`);
    postMessage({type: "result", result: JSON.parse(result)});
  } catch (error) {
    runtime = undefined;
    postMessage({type: "error", retryPython: error instanceof PythonNetworkError, message: String(error.message || error)});
  }
};
