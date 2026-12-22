const state = {
  scenarios: [],
  selected: null,
  run: null,
  ownerId: null,
};

const els = {
  list: document.getElementById("scenario-list"),
  all: document.getElementById("all-scenarios"),
  empty: document.getElementById("empty-state"),
  loading: document.getElementById("loading-state"),
  error: document.getElementById("error-state"),
  errorMessage: document.getElementById("error-message"),
  errorDetails: document.getElementById("error-details"),
  results: document.getElementById("results"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function money(value) {
  if (value === null || value === undefined || value === "") return "—";
  const text = String(value);
  const negative = text.startsWith("-");
  const raw = negative ? text.slice(1) : text;
  const [whole, frac = "00"] = raw.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}$${grouped}.${frac.padEnd(2, "0")}`;
}

function show(section) {
  els.empty.classList.add("hidden");
  els.loading.classList.add("hidden");
  els.error.classList.add("hidden");
  els.results.classList.add("hidden");
  section.classList.remove("hidden");
}

function scenarioButton(item) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "scenario";
  button.dataset.id = item.scenario_id;
  button.innerHTML = `<small>${escapeHtml(item.scenario_id)}</small><strong>${escapeHtml(item.title)}</strong><span>${escapeHtml(item.summary)}</span>`;
  button.addEventListener("click", () => selectScenario(item.scenario_id));
  return button;
}

function renderScenarioLists() {
  els.list.replaceChildren();
  els.all.replaceChildren();
  const featured = state.scenarios.filter((item) => item.featured);
  const rest = state.scenarios.filter((item) => !item.featured);
  for (const item of featured) els.list.appendChild(scenarioButton(item));
  for (const item of rest) els.all.appendChild(scenarioButton(item));
  markActive();
}

function markActive() {
  document.querySelectorAll(".scenario").forEach((node) => {
    node.classList.toggle("active", node.dataset.id === state.selected);
  });
}

async function loadScenarios() {
  const response = await fetch("/api/scenarios");
  if (!response.ok) throw new Error("Could not load scenarios.");
  const payload = await response.json();
  state.scenarios = payload.scenarios || [];
  renderScenarioLists();
}

function selectedMeta() {
  return state.scenarios.find((item) => item.scenario_id === state.selected);
}

async function selectScenario(scenarioId) {
  state.selected = scenarioId;
  state.ownerId = null;
  markActive();
  const meta = selectedMeta();
  show(els.empty);
  els.empty.innerHTML = `
    <p class="eyebrow">${escapeHtml(meta.scenario_id)}</p>
    <h2>${escapeHtml(meta.title)}</h2>
    <p>${escapeHtml(meta.summary)}</p>
    <div class="run-bar">
      <button class="primary" id="run-button" type="button">Run independent verification</button>
      <span class="muted">Uses the existing verification engine. Results are not recalculated in this screen.</span>
    </div>
  `;
  document.getElementById("run-button").addEventListener("click", runVerification);
}

async function runVerification() {
  if (!state.selected) return;
  show(els.loading);
  try {
    const response = await fetch("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: state.selected }),
    });
    const payload = await response.json();
    if (!response.ok) {
      showError(payload.error || "Verification failed.", payload.details || []);
      return;
    }
    state.run = payload;
    const focus = payload.owners.find((row) => row.eligibility === "BLOCKED" || row.eligibility === "NEEDS_INVESTIGATION");
    state.ownerId = focus ? focus.owner_id : (payload.owners[0] ? payload.owners[0].owner_id : null);
    renderResults();
  } catch (err) {
    showError("The demonstration server could not be reached.", [String(err)]);
  }
}

function showError(message, details) {
  els.errorMessage.textContent = message;
  els.errorDetails.replaceChildren();
  for (const item of details) {
    const li = document.createElement("li");
    li.textContent = item;
    els.errorDetails.appendChild(li);
  }
  show(els.error);
}

function pill(eligibility, label) {
  return `<span class="pill ${escapeHtml(eligibility)}">${escapeHtml(label)}</span>`;
}

function renderResults() {
  const run = state.run;
  document.getElementById("result-scenario-id").textContent = run.scenario_id;
  document.getElementById("result-title").textContent = run.scenario.title;
  document.getElementById("result-headline").textContent = run.headline;
  document.getElementById("result-boundary").textContent = run.approval_boundary;
  document.getElementById("result-cutoff").textContent = run.verification_cutoff_date;
  document.getElementById("result-period").textContent = `${run.period_start} to ${run.period_end}`;
  document.getElementById("result-run").textContent = run.run_id.slice(0, 8);

  const counts = document.getElementById("eligibility-counts");
  const order = [
    ["ELIGIBLE_FOR_HUMAN_REVIEW", "Ready for human review"],
    ["BLOCKED", "Blocked"],
    ["NEEDS_INVESTIGATION", "Needs investigation"],
    ["NO_DISBURSEMENT_REQUIRED", "No disbursement required"],
  ];
  counts.replaceChildren();
  for (const [key, label] of order) {
    const box = document.createElement("div");
    box.className = "count";
    box.innerHTML = `<b>${run.eligibility_counts[key] || 0}</b><span>${label}</span>`;
    counts.appendChild(box);
  }

  const tbody = document.getElementById("owner-rows");
  tbody.replaceChildren();
  for (const owner of run.owners) {
    const tr = document.createElement("tr");
    tr.className = "owner-row";
    tr.dataset.owner = owner.owner_id;
    tr.innerHTML = `
      <td>${escapeHtml(owner.owner_id)}</td>
      <td>${escapeHtml(owner.property_id)}</td>
      <td class="num">${money(owner.buildium_proposed_amount)}</td>
      <td class="num">${money(owner.independent_eligible_disbursement)}</td>
      <td class="num">${money(owner.variance)}</td>
      <td>${pill(owner.eligibility, owner.explanation.status_label)}</td>
    `;
    tr.addEventListener("click", () => {
      state.ownerId = owner.owner_id;
      renderOwnerDetail();
      markOwner();
    });
    tbody.appendChild(tr);
  }

  renderRecon();
  renderFunds();
  renderBank();
  renderExceptions();
  renderOwnerDetail();
  renderDownloads();
  markOwner();
  show(els.results);
}

function markOwner() {
  document.querySelectorAll(".owner-row").forEach((node) => {
    node.classList.toggle("active", node.dataset.owner === state.ownerId);
  });
}

function renderRecon() {
  const root = document.getElementById("recon-cards");
  root.replaceChildren();
  for (const [accountId, proof] of Object.entries(state.run.three_way_reconciliation)) {
    const card = document.createElement("div");
    card.className = "card";
    const agree = proof.legs_agree ? '<span class="ok">Legs agree</span>' : '<span class="bad">Legs do not agree</span>';
    card.innerHTML = `
      <h4>${escapeHtml(accountId)}</h4>
      <div class="kv"><span>Adjusted bank</span><b>${money(proof.leg1_adjusted_bank)}</b></div>
      <div class="kv"><span>Trust register</span><b>${money(proof.leg2_register)}</b></div>
      <div class="kv"><span>Client principals</span><b>${money(proof.leg3_principal_sum)}</b></div>
      <div class="kv"><span>Independently recomputed client balances</span><b>${money(proof.recomputation.recomputed_sum)}</b></div>
      <p class="hint">This fourth check rebuilds each client balance from the books and compares that total with the trust register.</p>
      <p>${agree}</p>
    `;
    root.appendChild(card);
  }
}

function renderFunds() {
  const root = document.getElementById("funds-cards");
  root.replaceChildren();
  for (const [accountId, proof] of Object.entries(state.run.pooled_available_funds)) {
    const card = document.createElement("div");
    card.className = "card";
    const ok = proof.ok
      ? '<span class="ok">Pooled cash covers the proposed draws. A client can still be blocked for an owner-level reason.</span>'
      : '<span class="bad">Pooled cash is short</span>';
    card.innerHTML = `
      <h4>${escapeHtml(accountId)}</h4>
      <div class="kv"><span>Bank available</span><b>${money(proof.available_balance)}</b></div>
      <div class="kv"><span>Distributable available</span><b>${money(proof.distributable_available)}</b></div>
      <div class="kv"><span>Restricted deposits held</span><b>${money(proof.restricted_deposits_held)}</b></div>
      <div class="kv"><span>Unidentified suspense</span><b>${money(proof.unidentified_suspense_held)}</b></div>
      <div class="kv"><span>Unpaid bills</span><b>${money(proof.approved_unpaid_vendor_bills)}</b></div>
      <div class="kv"><span>Proposed owner draws</span><b>${money(proof.proposed_owner_draws)}</b></div>
      <div class="kv"><span>Pooled surplus</span><b>${money(proof.pooled_available_surplus)}</b></div>
      <p>${ok}</p>
    `;
    root.appendChild(card);
  }
}

function renderBank() {
  const root = document.getElementById("bank-cards");
  root.replaceChildren();
  for (const [accountId, status] of Object.entries(state.run.banking_status)) {
    const card = document.createElement("div");
    card.className = "card";
    const freshness = status.freshness_ok ? "Current" : "Outdated";
    const cutoff = status.cutoff_ok ? "Matches cutoff" : "Cutoff mismatch";
    card.innerHTML = `
      <h4>${escapeHtml(accountId)}</h4>
      <div class="kv"><span>Closing balance</span><b>${money(status.closing_balance)}</b></div>
      <div class="kv"><span>Available balance</span><b>${money(status.available_balance)}</b></div>
      <div class="kv"><span>Export generated</span><b>${escapeHtml(status.generated_at || "—")}</b></div>
      <div class="kv"><span>Freshness</span><b class="${status.freshness_ok ? "ok" : "bad"}">${freshness}</b></div>
      <div class="kv"><span>Reporting cutoff</span><b class="${status.cutoff_ok ? "ok" : "bad"}">${cutoff}</b></div>
    `;
    root.appendChild(card);
  }
}

function renderExceptions() {
  const root = document.getElementById("exceptions");
  root.replaceChildren();
  let any = false;
  for (const owner of state.run.owners) {
    const reasons = owner.explanation.reasons || [];
    if (!reasons.length) continue;
    any = true;
    const block = document.createElement("div");
    block.innerHTML = `<h4>${escapeHtml(owner.owner_id)} · ${escapeHtml(owner.explanation.status_label)}</h4>`;
    for (const reason of reasons) {
      const item = document.createElement("div");
      item.className = `reason ${reason.kind}`;
      item.textContent = reason.plain;
      block.appendChild(item);
    }
    block.appendChild(auditDetails(reasons, owner.failed_control_ids));
    root.appendChild(block);
  }
  if (state.run.stage_a_failures.length) {
    any = true;
    const block = document.createElement("div");
    block.innerHTML = "<h4>Account-level findings</h4>";
    for (const failure of state.run.stage_a_failures) {
      const item = document.createElement("div");
      item.className = "reason";
      item.textContent = failure.plain || failure.message;
      block.appendChild(item);
    }
    block.appendChild(auditDetails(state.run.stage_a_failures, state.run.stage_a_failures.map((item) => item.control_id).filter(Boolean)));
    root.appendChild(block);
  }
  if (!any) {
    root.innerHTML = "<p class='muted'>No exceptions, missing evidence, or blocked reasons were returned for this run.</p>";
  }
}

function renderOwnerDetail() {
  const root = document.getElementById("owner-detail");
  const hint = document.getElementById("owner-detail-hint");
  const owner = state.run.owners.find((row) => row.owner_id === state.ownerId);
  if (!owner) {
    if (hint) hint.hidden = false;
    root.innerHTML = "<p class='muted'>Select an owner to inspect the independent calculation.</p>";
    return;
  }
  if (hint) hint.hidden = true;
  const bills = (state.run.evidence.vendor_bills || []).filter((row) => row.owner_id === owner.owner_id);
  const liabilities = (state.run.evidence.restricted_liabilities || []).filter((row) => row.owner_id === owner.owner_id);
  const reasons = (owner.explanation.reasons || [])
    .map((reason) => `<div class="reason ${escapeHtml(reason.kind)}">${escapeHtml(reason.plain)}</div>`)
    .join("") || "<p class='muted'>No owner-level exceptions.</p>";
  const audit = auditDetailsHtml(owner.explanation.reasons || [], owner.failed_control_ids || []);

  root.innerHTML = `
    <div class="detail-grid">
      <div>
        <p>${pill(owner.eligibility, owner.explanation.status_label)}</p>
        <p>${escapeHtml(owner.explanation.status_summary)}</p>
        <div class="kv"><span>Opening unrestricted balance</span><b>${money(owner.opening_unrestricted_owner_balance)}</b></div>
        <div class="kv"><span>Verified settled receipts</span><b>${money(owner.verified_settled_owner_receipts)}</b></div>
        <div class="kv"><span>Restricted carve-outs</span><b>${money(owner.owner_borne_restricted_carveouts)}</b></div>
        <div class="kv"><span>Independent fees and GST</span><b>${money(owner.independently_calculated_fees_and_gst)}</b></div>
        <div class="kv"><span>Verified paid expenses</span><b>${money(owner.verified_paid_vendor_expenses)}</b></div>
        <div class="kv"><span>Unpaid obligations held back</span><b>${money(owner.outstanding_unpaid_obligations)}</b></div>
        <div class="kv"><span>Prior disbursements</span><b>${money(owner.current_period_prior_disbursements)}</b></div>
        <div class="kv"><span>Required reserve</span><b>${money(owner.required_reserve)}</b></div>
        <div class="kv"><span>Independently calculated disbursement</span><b>${money(owner.independent_eligible_disbursement)}</b></div>
        <div class="kv"><span>Proposed disbursement</span><b>${money(owner.buildium_proposed_amount)}</b></div>
        <div class="kv"><span>Difference</span><b>${money(owner.variance)}</b></div>
      </div>
      <div>
        <h4>Why this result</h4>
        ${reasons}
        ${audit}
        <p class="boundary">${escapeHtml(owner.explanation.approval_boundary)}</p>
        <h4>Supporting vendor bills</h4>
        ${bills.length ? bills.map((bill) => `<div class="kv"><span>${escapeHtml(bill.bill_id)} · ${escapeHtml(bill.vendor_name)} · ${escapeHtml(bill.invoice_number)}</span><b>${money(bill.total)} · ${escapeHtml(bill.status)}${bill.invoice_doc_present ? "" : " · invoice missing"}</b></div>`).join("") : "<p class='muted'>No vendor bills for this owner.</p>"}
        <h4>Restricted liabilities</h4>
        ${liabilities.length ? liabilities.map((row) => `<div class="kv"><span>${escapeHtml(row.liability_id)} · ${escapeHtml(row.liability_type)}</span><b>${money(row.closing_amount)}</b></div>`).join("") : "<p class='muted'>No restricted liabilities for this owner.</p>"}
      </div>
    </div>
  `;
}

function auditDetails(reasons, controlIds) {
  const wrap = document.createElement("div");
  wrap.innerHTML = auditDetailsHtml(reasons, controlIds);
  return wrap.firstElementChild;
}

function auditDetailsHtml(reasons, controlIds) {
  const lines = (reasons || [])
    .map((reason) => {
      const text = reason.presentation_note || reason.engine_message || reason.message || "";
      return text ? `<li>${escapeHtml(text)}</li>` : "";
    })
    .join("");
  const controls = (controlIds || []).filter(Boolean);
  if (!lines && !controls.length) return "";
  return `<details class="audit"><summary>Audit details</summary>${
    controls.length ? `<p class="controls">Control references: ${escapeHtml(controls.join(", "))}</p>` : ""
  }${lines ? `<ul>${lines}</ul>` : ""}</details>`;
}

function renderDownloads() {
  const root = document.getElementById("downloads");
  root.replaceChildren();
  for (const item of state.run.downloads) {
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = item.href;
    link.textContent = item.label;
    link.setAttribute("download", item.name);
    li.appendChild(link);
    root.appendChild(li);
  }
}

loadScenarios().catch((err) => showError("Scenarios could not be loaded.", [String(err)]));
