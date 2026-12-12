let allMessages = [];

document.addEventListener("DOMContentLoaded", () => {
  fetchStats();
  fetchMessages();
});

// Tab Switching
function switchTab(tabId) {
  document.querySelectorAll(".tab-btn").forEach(btn => btn.classList.remove("active"));
  document.querySelectorAll(".tab-content").forEach(content => content.classList.remove("active"));
  
  event.currentTarget.classList.add("active");
  document.getElementById(`tab-${tabId}`).classList.add("active");
}

// Fetch Summary Stats
async function fetchStats() {
  try {
    const res = await fetch("/api/stats");
    const data = await res.json();
    document.getElementById("stat-notify").textContent = data.notify || 0;
    document.getElementById("stat-digest").textContent = data.digest || 0;
    document.getElementById("stat-mute").textContent = data.mute || 0;
  } catch (err) {
    console.error("Error fetching stats:", err);
  }
}

// Fetch Incoming Dataset Messages (110)
async function fetchMessages() {
  try {
    const res = await fetch("/api/messages");
    const data = await res.json();
    allMessages = data.messages || [];
    renderExplorerTable(allMessages);
  } catch (err) {
    console.error("Error fetching messages:", err);
  }
}

// Render Explorer Table
function renderExplorerTable(messages) {
  const tbody = document.getElementById("dataset-tbody");
  if (!messages || messages.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No matching dataset messages found.</td></tr>`;
    return;
  }

  tbody.innerHTML = messages.map(msg => {
    const actionBadge = msg.action === "notify" 
      ? `<span class="badge badge-notify">🔔 NOTIFY</span>`
      : (msg.action === "mute" ? `<span class="badge badge-mute">🔕 MUTE</span>` : `<span class="badge badge-digest">📦 DIGEST</span>`);
    
    return `
      <tr>
        <td><strong>${msg.message_id}</strong></td>
        <td>${actionBadge}</td>
        <td><span class="badge" style="background: rgba(255,255,255,0.08); color: #f3f4f6;">${msg.message_type}</span></td>
        <td><strong>${parseFloat(msg.confidence).toFixed(2)}</strong></td>
        <td style="max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${msg.combined_text}</td>
        <td><code style="color: #a7f3d0;">${msg.evidence_message_ids}</code></td>
        <td style="color: #9ca3af; font-size: 0.85rem;">${msg.reason}</td>
      </tr>
    `;
  }).join("");
}

// Filter Dataset Explorer
function filterDataset() {
  const search = document.getElementById("explorer-search").value.toLowerCase();
  const action = document.getElementById("filter-action").value;
  const category = document.getElementById("filter-category").value;

  const filtered = allMessages.filter(msg => {
    const matchSearch = !search || 
      msg.message_id.toLowerCase().includes(search) || 
      msg.combined_text.toLowerCase().includes(search) || 
      msg.reason.toLowerCase().includes(search);
    
    const matchAction = (action === "ALL") || (msg.action === action);
    const matchCategory = (category === "ALL") || (msg.message_type === category);

    return matchSearch && matchAction && matchCategory;
  });

  renderExplorerTable(filtered);
}

// Load Preset Message into Simulator
function loadPresetMessage(msgId) {
  if (!msgId) return;
  const found = allMessages.find(m => m.message_id === msgId);
  if (found) {
    document.getElementById("sim-text").value = found.combined_text;
    document.getElementById("sim-conv-type").value = found.conversation_type || "personal";
    document.getElementById("sim-media-type").value = found.media_type || "";
    document.getElementById("sim-toggle-quiet").checked = found.in_quiet_hours || false;
    document.getElementById("sim-toggle-admin").checked = found.is_sender_group_admin || false;
    document.getElementById("sim-toggle-verified").checked = found.is_biz_verified || false;
    simulateRouting(msgId);
  }
}

// Simulate Routing Prediction via API
async function simulateRouting(msgIdPreset = "") {
  const text = document.getElementById("sim-text").value.trim();
  if (!text && !msgIdPreset) {
    showToast("Please enter message text or select a preset!");
    return;
  }

  const payload = {
    text: text,
    message_id: msgIdPreset || "custom_msg",
    conversation_type: document.getElementById("sim-conv-type").value,
    media_type: document.getElementById("sim-media-type").value,
    in_quiet_hours: document.getElementById("sim-toggle-quiet").checked,
    is_admin: document.getElementById("sim-toggle-admin").checked,
    is_verified: document.getElementById("sim-toggle-verified").checked
  };

  const container = document.getElementById("decision-card-container");

  try {
    const res = await fetch("/api/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    const pred = data.prediction;
    const ctx = data.context;

    const actionClass = pred.action;
    const actionTitle = pred.action === "notify" ? "🔔 NOTIFY - INTERRUPT USER NOW" : (pred.action === "mute" ? "🔕 MUTE - SUPPRESS MESSAGE" : "📦 DIGEST - BATCH FOR LATER");

    const resultHtml = `
      <div class="result-card ${actionClass}">
        <div class="decision-badge-container">
          <span class="decision-badge">${actionTitle}</span>
          <span class="confidence-meter"><i class="fa-solid fa-chart-pie"></i> Conf: ${(pred.confidence * 100).toFixed(0)}%</span>
        </div>

        <div class="section-title">Reasoning Explanation</div>
        <p style="font-size: 0.95rem; line-height: 1.5; color: #fff;">${pred.reason}</p>

        <div class="section-title">Context Analysis Breakdown</div>
        <div class="card-details-grid">
          <div class="detail-item"><span>Message Category:</span> <strong>${pred.message_type}</strong></div>
          <div class="detail-item"><span>Conversation:</span> <strong>${ctx.conversation_type}</strong></div>
          <div class="detail-item"><span>Quiet Hours:</span> <strong>${ctx.in_quiet_hours ? 'Active 🌙' : 'No ☀️'}</strong></div>
          <div class="detail-item"><span>Sender Admin:</span> <strong>${ctx.is_sender_group_admin ? 'Yes 👑' : 'No'}</strong></div>
          <div class="detail-item"><span>Brand Verified:</span> <strong>${ctx.is_biz_verified ? 'Verified ✓' : 'Unverified ⚠️'}</strong></div>
          <div class="detail-item"><span>Direct Mention:</span> <strong>${ctx.has_direct_mention ? 'Yes 🎯' : 'No'}</strong></div>
        </div>

        <div class="section-title">Historical Evidence Links</div>
        <div class="evidence-box">${pred.evidence_message_ids}</div>
      </div>
    `;

    document.getElementById("sim-result-card").outerHTML = `<div id="sim-result-card">${resultHtml}</div>`;
  } catch (err) {
    console.error("Error simulating route:", err);
    showToast("Error executing routing prediction");
  }
}

// Run Benchmark Test
async function runBenchmark() {
  showToast("Running benchmark test against sample_messages.csv...");
  try {
    const res = await fetch("/api/sample_test");
    const data = await res.json();
    
    document.getElementById("bm-action-acc").textContent = `${data.action_accuracy}%`;
    document.getElementById("bm-type-acc").textContent = `${data.type_accuracy}%`;

    const tbody = document.getElementById("benchmark-tbody");
    tbody.innerHTML = data.results.map(r => {
      const statusBadge = r.action_pass ? `<span class="badge badge-notify">PASS</span>` : `<span class="badge badge-mute">FAIL</span>`;
      return `
        <tr>
          <td><strong>${r.message_id}</strong></td>
          <td><span class="badge badge-digest">${r.gt_action}</span></td>
          <td><span class="badge badge-notify">${r.pred_action}</span></td>
          <td>${r.gt_type}</td>
          <td>${r.pred_type}</td>
          <td><code style="color: #a7f3d0;">${r.pred_evidence}</code></td>
          <td>${statusBadge}</td>
        </tr>
      `;
    }).join("");

    switchTab('benchmark');
    showToast(`Benchmark Test Complete: ${data.action_accuracy}% Action Accuracy!`);
  } catch (err) {
    console.error("Error running benchmark:", err);
    showToast("Error running benchmark test");
  }
}

// Run Pipeline & Generate Output CSV / Zip
async function runPipeline() {
  showToast("Generating output.csv & building code.zip package...");
  try {
    const res = await fetch("/api/run_pipeline", { method: "POST" });
    const data = await res.json();
    fetchStats();
    fetchMessages();
    showToast("✓ Predictions written to output.csv and code.zip updated!");
  } catch (err) {
    console.error("Error running pipeline:", err);
    showToast("Error generating pipeline outputs");
  }
}

// Toast Helper
function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 3500);
}
