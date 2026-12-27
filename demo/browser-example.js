function renderComparisons(report, appendRow) {
  const fmt = n => n.toLocaleString("en-US");
  const percent = x => (100*x).toFixed(2) + "%";
  document.getElementById("compare-weight").replaceChildren();
  document.getElementById("compare-reach").replaceChildren();
  for (const id of ["compare-cohort", "compare-days"]) document.getElementById(id).replaceChildren();
  const f = x => x.toFixed(4);
  for (const [label, w] of [["91 min", report.eligibility.first], ["4 h", report.eligibility.additional]]) {
    for (const [i, rule] of ["Full paired", "Both tasks before cutoff"].entries()) {
      const gain = w.gain[i], counts = w.requests[i];
      appendRow("compare-cohort", [label, rule, fmt(counts.search + counts.rec),
        f(gain.search), f(gain.rec), f(gain.macro)]);
    }
  }
  for (const id of ["compare-steps", "compare-ranking"]) document.getElementById(id).replaceChildren();
  const catalog = report.catalog.four_hour;
  for (const [key, title] of [["A","Original catalog"],["B","Keep requests only"],["C","Recount, keep smoothing"],["D","Retune smoothing"]]) {
    const s = catalog.stages[key];
    appendRow("compare-steps", [key+" · "+title, fmt(s.items),fmt(s.search.n+s.rec.n),f(s.search.gain),f(s.rec.gain),f(s.gap)]);
  }
  const diff = catalog.contrasts["D-C"];
  document.getElementById("compare-control").textContent = "On the same 1,058 requests, retuning changes the search minus recommendation gain by " + f(diff.change) + " nats [" + diff.family95.map(f).join(", ")+ "]. Both estimates improve, but in recommendation the pooled baseline improves more.";
  const {totals, total_changes, target_changes} = report.ranking;
  const counts = {
    catalog: totals.catalog, lists: totals.different_top10, changed: totals.changed,
    discount: total_changes.ndcg_only, gained: total_changes.hit_up, lost: total_changes.hit_down,
  };
  for (const [name, count] of Object.entries(counts)) {
    document.getElementById("n-" + name).textContent = fmt(count);
  }
  document.getElementById("coverage-line").textContent =
    `Of ${fmt(totals.all)} total clicks, ${fmt(totals.beam)} had their target code in the top 50. Only those targets could gain or lose a hit. Every other click counted as a miss for both rules.`;
  const net = t => (t.credit_gained - t.credit_lost).toLocaleString("en-US", {signDisplay: "always"});
  document.getElementById("compare-changes").textContent =
    `Net hits were ${net(target_changes.search)} in search and ${net(target_changes.rec)} in recommendation. Search had fewer clicks, so each search hit carried more weight in the equal-task average.`;
  for (const [key, scope] of [["macro", "All clicks"], ["catalog_macro", "In catalog"]]) {
    const {hit, ndcg} = report.ranking[key];
    const pp = v => (100 * v).toFixed(4);
    appendRow("compare-ranking", [scope, "Hit@10", pp(hit.pool) + "%", pp(hit.task) + "%",
      pp(hit.delta) + " pp", hit.family95.map(pp).join(" to ") + " pp"]);
    appendRow("compare-ranking", [scope, "NDCG@10", ndcg.pool.toFixed(6), ndcg.task.toFixed(6),
      ndcg.delta.toFixed(6), ndcg.family95.map(v => v.toFixed(6)).join(" to ")]);
  }
  const four = report.eligibility.additional;
  document.getElementById("compare-difference").textContent =
    "Over four hours, the search gain minus the recommendation gain changed by " + f(four.change) +
    " nats [" + four.bootstrap.family95.map(f).join(", ") + "] between the two complete procedures. The short-window interval spans zero.";
  for (const [date, w] of Object.entries(report.days)) {
    appendRow("compare-days", [date, fmt(w.scored) + " / " + fmt(w.mapped), f(w.pool.macro),
      f(w.gain.macro) + " [" + w.bootstrap.intervals[0].family95.map(f).join(", ") + "] (" + w.reduction_percent.toFixed(2) + "%)"]);
  }
  const grid = report.grid;
  for (const [label, mode] of [["Equal", "equal_group"], ["Item count", "item_weighted"], ["Traffic", "observation_weighted"]]) {
    const m = grid.modes[mode];
    appendRow("compare-weight", [label, percent(m.observed), percent(m.exact),
      m.two_sided_p.toFixed(3), m.jsd.toFixed(3), m.exact_jsd.toFixed(3)]);
  }
  document.getElementById("compare-small").textContent =
    "Codes with two to five members account for " + percent(grid.small_groups/grid.groups) +
    " of shared codes and " + percent(grid.small_items/grid.items) +
    " of their items. In these groups the disjoint-leader rate is " + percent(grid.small_observed) +
    " versus " + percent(grid.small_exact) + " under the exact shuffle. Mean JSD is below the reference for all three weighting schemes.";
  for (const [label, w] of [["91 min", report.gensar.first], ["4 h", report.gensar.additional]]) {
    appendRow("compare-reach", [label, fmt(w.groups) + " / " + fmt(w.eligible), fmt(w.requests),
      fmt(w.high), w.random.toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2}),
      w.gain_millinat.toFixed(3) + " [" + w.ci_millinat.map(v => v.toFixed(3)).join(", ") + "]"]);
  }
}

const runButton = document.getElementById("run");
const runStatus = document.getElementById("status");
const local = document.documentElement.dataset.local === "true";
const groupSelect = document.getElementById("group-select");
const tabs = Array.from(document.querySelectorAll("[data-tab]"));
const panels = Array.from(document.querySelectorAll("[data-panel]"));

let worker;
const fixed = (value, digits = 3) => Number(value).toFixed(digits);
const percent = value => (100 * Number(value)).toFixed(2) + "%";

let lastResult = null;

function addRow(id, values) {
  const row = document.createElement("tr");
  for (const value of values) {
    const cell = document.createElement("td");
    cell.textContent = value;
    row.append(cell);
  }
  document.getElementById(id).append(row);
}

function activate() {
  const chosen = tabs.find(t => t.dataset.tab === location.hash.slice(1))
    || tabs.find(t => t.getAttribute("aria-selected") === "true") || tabs.at(-1);
  for (const tab of tabs) {
    tab.tabIndex = tab === chosen ? 0 : -1;
    tab.setAttribute("aria-selected", String(tab === chosen));
  }
  for (const panel of panels) panel.hidden = panel.dataset.panel !== chosen.dataset.tab;
  if (chosen.dataset.tab === "rankings" && lastResult) drawLinks();
}

function goTo(tab) {
  history.pushState(null, "", "#" + tab.dataset.tab);
  activate();
  tab.focus({preventScroll: true});
}

tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => goTo(tab));
  tab.addEventListener("keydown", event => {
    const targets = {ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length,
      Home: 0, End: tabs.length - 1};
    if (event.key in targets) {
      event.preventDefault();
      goTo(tabs[targets[event.key]]);
    }
  });
});
document.querySelectorAll('a[href="#rankings"]').forEach(link => {
  link.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    goTo(document.getElementById("tab-rankings"));
    window.scrollTo(0, 0);
  });
});
window.addEventListener("popstate", activate);
window.addEventListener("hashchange", activate);
activate();

// Keep the hint outside table data so copied rows contain only measurements.
const tableObserver = new ResizeObserver(entries => {
  for (const {target} of entries) {
    const box = target.parentElement;
    box.dataset.hint = target.offsetWidth > box.clientWidth + 1 ? "Scroll sideways for more columns →" : "";
  }
});
document.querySelectorAll(".scroll table, .table-wrap table").forEach(table => tableObserver.observe(table));

const canvas = document.getElementById("links");
function drawLinks() {
  const box = canvas.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = box.width * scale;
  canvas.height = box.height * scale;
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const midpoint = element => {
    const rect = element.getBoundingClientRect();
    return rect.top - box.top + rect.height / 2;
  };
  const left = [...document.querySelectorAll("#pool-order .rank-item")];
  const right = [...document.querySelectorAll("#task-order .rank-item")];
  // Draw the clicked item last so its path stays visible at a crossing.
  left.sort((a, b) => Number(a.classList.contains("target")) - Number(b.classList.contains("target")));
  for (const row of left) {
    const y1 = midpoint(row);
    const y2 = midpoint(right.find(r => r.dataset.id === row.dataset.id));
    const target = row.classList.contains("target");
    ctx.lineWidth = target ? 3 : 1.5;
    ctx.strokeStyle = target ? "#08786d" : "#b4c6c7";
    ctx.beginPath();
    ctx.moveTo(0, y1);
    ctx.bezierCurveTo(box.width * 0.48, y1, box.width * 0.52, y2, box.width, y2);
    ctx.stroke();
  }
}
new ResizeObserver(drawLinks).observe(canvas);

function renderOrder(rule, request) {
  const list = document.getElementById(rule + "-order");
  const items = request.codes.flatMap(code => code.members.map(member => ({
    id: member.id, score: Math.exp(code.logp) * member[rule],
  }))).sort((a, b) => b.score - a.score);
  list.replaceChildren();
  for (const item of items) {
    const row = document.createElement("div");
    row.dataset.id = item.id;
    row.className = "rank-item" + (item.id === request.target ? " target" : "");
    const rank = 1 + items.filter(other => other.score > item.score).length;
    const tied = items.some(other => other !== item && other.score === item.score);
    const labels = [rank + (tied ? "=" : ""), item.id.toUpperCase(), item.score.toFixed(2)];
    for (const label of labels) {
      const value = document.createElement("span");
      value.textContent = label;
      row.append(value);
    }
    list.append(row);
  }
}

function renderBeam() {
  if (!lastResult) return;
  const task = document.querySelector("input[name=task]:checked").value;
  const k = document.querySelector("input[name=k]:checked").value;
  const request = lastResult.beams[task];
  const {pool, task: own} = request.metrics[k];
  const delta = own[0] - pool[0];
  const clicked = request.target.toUpperCase();
  const verdict = delta > 0 ? "gains hit credit" : delta < 0 ? "loses hit credit" : "stays in the top " + k;
  document.getElementById("outcome").textContent = "Clicked item " + clicked + " " + verdict;
  const change = document.getElementById("change");
  change.textContent = "Hit@" + k + "  " + (delta > 0 ? "+" : "") + delta;
  change.classList.toggle("lost", delta < 0);
  document.getElementById("task-label").textContent = task === "search" ? "Search" : "Recommendation";
  renderOrder("pool", request);
  renderOrder("task", request);
  drawLinks();
  document.getElementById("metric-line").textContent =
    `Hit@${k}   ${pool[0]} → ${own[0]}      NDCG@${k}   ${fixed(pool[1])} → ${fixed(own[1])}`;
  document.getElementById("explain").textContent = k === "2" ?
    "A and B tie for second place under pooling. Each gets half a hit at K = 2." :
    Number(k) >= 3 ? "All three items fit. Only the clicked item’s position affects its discounted gain." :
    `Pooling puts C first. Giving ${task === "search" ? "A" : "B"} 75% of X moves its score from 0.30 to 0.45, ahead of C at 0.40.`;
}
document.querySelector(".choices").addEventListener("change", renderBeam);

function renderMemberBars(group) {
  const container = document.getElementById("member-bars");
  container.replaceChildren();
  const note = document.getElementById("member-note");
  note.textContent =
    `${group.sid}: ${group.size} items · Allocation JSD = ${fixed(group.allocation_jsd, 3)} · ` +
    `Search leader ${group.search_leader} (${percent(group.search_leader_share)}) vs. ` +
    `Rec. leader ${group.rec_leader} (${percent(group.rec_leader_share)})`;

  for (const member of group.members) {
    const row = document.createElement("div");
    row.className = "bar-row";

    const label = document.createElement("div");
    label.className = "bar-label";
    const badges = [];
    if (member.is_search_leader) badges.push("S-leader");
    if (member.is_rec_leader) badges.push("R-leader");
    label.textContent = member.item + (badges.length ? ` (${badges.join(", ")})` : "");

    const tracks = document.createElement("div");
    tracks.className = "bar-tracks";

    for (const [cls, tag, share, count] of [
      ["search", "Search", member.search_share, member.search_count],
      ["rec", "Rec.", member.rec_share, member.rec_count],
    ]) {
      const line = document.createElement("div");
      line.className = "bar-line";
      const fill = document.createElement("span");
      fill.className = `bar-fill ${cls}`;
      fill.style.width = `${(share * 100).toFixed(1)}%`;
      const val = document.createElement("span");
      val.className = "bar-val";
      val.textContent = `${tag} ${percent(share)} (n=${count})`;
      line.append(fill, val);
      tracks.append(line);
    }

    row.append(label, tracks);
    container.append(row);
  }
}

if (groupSelect) {
  groupSelect.addEventListener("change", () => {
    if (!lastResult) return;
    const chosen = lastResult.workflow1.groups.find(g => g.sid === groupSelect.value);
    if (chosen) renderMemberBars(chosen);
  });
}

function render(result) {
  const label = document.querySelector(".version").textContent;
  if ("v" + result.version !== label) throw new Error("Page version changed. Refresh this tab.");
  lastResult = result;
  if (document.activeElement === retryPreview) tabs.find(t => t.getAttribute("aria-selected") === "true")?.focus();
  previewNotice.hidden = true;
  renderBeam();
  const selected = groupSelect.value;
  renderComparisons(result.comparisons, addRow);
  for (const id of [
    "wf1-groups", "wf1-cal", "wf1-table2",
    "wf2-synth-metrics", "wf2-table4",
    "wf3-synth", "wf3-table3", "wf3-cohort", "steps",
  ]) {
    document.getElementById(id).replaceChildren();
  }

  // Workflow 1: Shared-code groups & count-matched calibration
  const wf1 = result.workflow1;
  document.getElementById("wf1-map-coverage").textContent =
    `${wf1.covered_common_items}/${wf1.common_items} common synthetic items covered.`;
  groupSelect.replaceChildren();
  for (const g of wf1.groups) {
    addRow("wf1-groups", [
      `${g.rank} (${fixed(g.percentile, 2)}%)`,
      g.sid,
      g.size,
      g.search_total,
      g.rec_total,
      fixed(g.allocation_jsd, 3),
      g.search_leader_traffic,
      g.rec_leader_traffic,
      g.disjoint_leaders ? "Yes" : "No",
    ]);
    const opt = document.createElement("option");
    opt.value = g.sid;
    opt.textContent = `${g.sid} (${g.size} items, JSD ${fixed(g.allocation_jsd, 3)})`;
    groupSelect.append(opt);
  }
  if (wf1.groups.length) {
    const group = wf1.groups.find(row => row.sid === selected) || wf1.groups[0];
    groupSelect.value = group.sid;
    renderMemberBars(group);
  }

  addRow("wf1-cal", [
    "Observed (synthetic 8-item fixture)",
    fixed(wf1.observed_mean_jsd, 3),
    percent(wf1.observed_disjoint_rate),
    `${wf1.collision_groups} groups`,
  ]);
  addRow("wf1-cal", [
    `Band-matched reference (${wf1.band_reference.draws} draws)`,
    fixed(wf1.band_reference.mean_jsd, 3),
    percent(wf1.band_reference.mean_disjoint_rate),
    `${wf1.band_reference.strata} log2 bands`,
  ]);
  addRow("wf1-cal", [
    `Exact-total reference (${wf1.exact_reference.draws} draws)`,
    fixed(wf1.exact_reference.mean_jsd, 3),
    percent(wf1.exact_reference.mean_disjoint_rate),
    `${wf1.exact_reference.strata} exact totals`,
  ]);

  const dsNames = {kuaisar: "KuaiSAR", qilin: "Qilin"};
  const mapNames = {"grid": "GRID", "rq-vae": "Behavior RQ", "resid-gaoq": "ReSID-GAOQ"};
  for (const row of result.table2) {
    addRow("wf1-table2", [
      dsNames[row.dataset] || row.dataset,
      mapNames[row.mapping] || row.mapping,
      Number(row.groups).toLocaleString("en-US"),
      row.observed_jsd,
      row.band_mean,
      row.exact_total_mean,
      row.disjoint_leaders,
    ]);
  }

  // Workflow 2: Prediction coverage & ranking
  for (const m of result.metrics) {
    addRow("wf2-synth-metrics", [
      m.role === "rec" ? "Recommendation" : "Search",
      `${m.covered_units} / ${m.units} (${percent(m.covered_units / m.units)})`,
      fixed(m.ndcg10),
      m.covered_ndcg10 === null ? "—" : fixed(m.covered_ndcg10),
    ]);
  }
  // Historical JSON key for the separate UniSAR coverage example.
  for (const row of result.table4) {
    addRow("wf2-table4", [
      row.task,
      `${row.covered_requests.toLocaleString("en-US")} / ${row.total_requests.toLocaleString("en-US")} (${fixed(row.paired_coverage_pct, 2)}%)`,
      fixed(row.full_ndcg10, 3),
      fixed(row.covered_ndcg10, 3),
      `[${fixed(row.diff_ci95[0], 3)}, ${fixed(row.diff_ci95[1], 3)}]`,
    ]);
  }

  // Workflow 3: Temporal pooling comparison
  const ps = result.pooling_synthetic;
  for (const [label, row] of [
    [`Pooled (α=${ps.pooled.alpha})`, ps.pooled],
    [`Separate (α=${ps.task_conditioned.alpha})`, ps.task_conditioned],
    [`Shrinkage (β=${ps.shrinkage.beta})`, ps.shrinkage],
  ]) {
    addRow("wf3-synth", [
      label,
      fixed(row.macro_loss),
      fixed(row.search_loss),
      fixed(row.rec_loss),
    ]);
  }

  const fmtCell = (delta, ci) => `${fixed(delta, 3)} [${fixed(ci[0], 3)}, ${fixed(ci[1], 3)}]`;
  for (const row of result.table3) {
    if (row.control) {
      addRow("wf3-table3", [row.view, "— (collision-free)", "— (collision-free)"]);
    } else {
      addRow("wf3-table3", [
        row.view,
        fmtCell(row.first_delta_mnats, row.first_ci_mnats),
        fmtCell(row.second_delta_mnats, row.second_ci_mnats),
      ]);
    }
  }
  for (const row of result.cohort_sensitivity) {
    addRow("wf3-cohort", [
      row.window,
      row.groups.toLocaleString("en-US"),
      row.scored_requests.toLocaleString("en-US"),
      fmtCell(row.delta_mnats, row.ci_mnats),
    ]);
  }

  if (!result.steps) return;
  for (const step of result.steps) {
    const item = document.createElement("li");
    item.textContent = step.script + " — " + step.output;
    document.getElementById("steps").append(item);
  }
  const checks = local ? `${result.checks.length} interface checks` : "SHA-256 verified sources";
  document.getElementById("runtime").textContent = `Python ${result.python} · SIDDuet ${result.version} · ${checks}`;
  document.getElementById("steps-details").hidden = false;
}

const fallback = document.getElementById("fallback");
const scope = document.getElementById("scope");
let timer;
function finish(message, failed = false) {
  clearTimeout(timer);
  runStatus.textContent = message;
  runStatus.className = failed ? "error" : "";
  runButton.disabled = false;
  runButton.textContent = failed ? "Retry checks" : "Run checks again";
  fallback.hidden = !failed;
}

function failure(message) {
  worker?.terminate();
  worker = undefined;
  finish(message || "Python could not start. Try the local command below.", true);
}

function complete(result) {
  try {
    render(result);
    scope.textContent = "Python rescored both clicks, ran synthetic examples and checked the released aggregates. Intervals come from the archived studies.";
    finish("All checks passed.");
  } catch (error) {
    failure(error.message);
  }
}

// The timer measures inactivity, not the total time spent downloading and checking.
function progress(message) {
  clearTimeout(timer);
  runStatus.textContent = message;
  timer = setTimeout(() => failure("No progress for 90 seconds. Retry or use the offline demo."), 90000);
}

function runBrowser(retryPython) {
  const active = worker ??= new Worker("demo/python-worker.js", {type: "module"});
  active.onmessage = event => {
    if (active !== worker) return;
    const response = event.data;
    if (response.type === "progress") progress(response.message);
    if (response.type === "result") complete(response.result);
    if (response.type !== "error") return;
    if (response.retryPython && retryPython) {
      // A failed module import is cached in the worker. Use a fresh one.
      active.terminate();
      worker = undefined;
      progress("Retrying the Python download…");
      setTimeout(() => {
        if (runButton.disabled && !worker) {
          try { runBrowser(false); } catch (error) { failure(error.message); }
        }
      }, 1000);
    } else {
      failure(response.message);
    }
  };
  active.onerror = () => {
    if (active === worker) failure("The browser worker stopped. Retry or use the offline demo.");
  };
  active.postMessage({type: "run"});
}

async function run() {
  runButton.disabled = true;
  runButton.textContent = "Running…";
  runStatus.className = "";
  fallback.hidden = true;
  try {
    if (local) {
      runStatus.textContent = "Running local checks…";
      const response = await fetch("/api/run", {
        method: "POST", headers: {"Content-Type": "application/json"}, body: "{}",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
      return complete(data);
    }
    progress("Starting the Python worker…");
    runBrowser(true);
  } catch (error) {
    failure(error.message);
  }
}

const previewNotice = document.getElementById("preview-notice");
const previewStatus = document.getElementById("preview-status");
const retryPreview = document.getElementById("retry-preview");

async function loadPreview() {
  retryPreview.hidden = true;
  previewStatus.textContent = "Loading the examples…";
  const slow = setTimeout(() => { if (!lastResult) previewNotice.hidden = false; }, 1500);
  try {
    for (let attempt = 0; attempt < 2 && !lastResult; attempt++) {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), attempt === 0 ? 10000 : 25000);
      try {
        const response = await fetch("demo/preview.json", {cache: "no-cache", signal: controller.signal});
        if (response.ok) {
          const data = await response.json();
          if (!lastResult) render(data);
          return;
        }
        if (response.status < 500 && ![408, 429].includes(response.status)) break;
      } catch (error) {
        if (!(error instanceof TypeError || error.name === "AbortError")) break;
      } finally {
        clearTimeout(timeout);
      }
      if (attempt === 0 && !lastResult) {
        previewStatus.textContent = "Retrying the preview…";
        previewNotice.hidden = false;
        await new Promise(resolve => setTimeout(resolve, 600));
      }
    }
    if (!lastResult) {
      previewStatus.textContent = "The examples could not load. Retry the preview or run the checks below.";
      previewNotice.hidden = false;
      retryPreview.hidden = false;
      document.getElementById("outcome").textContent = "Waiting for example data";
    }
  } finally {
    clearTimeout(slow);
  }
}

runButton.addEventListener("click", run);
retryPreview.addEventListener("click", loadPreview);
if (local) runStatus.textContent = "Uses your local Python installation.";
loadPreview();
