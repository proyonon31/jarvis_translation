const state = {
  config: null,
  estimate: null,
  uploadedPath: "",
};

const $ = (id) => document.getElementById(id);

function toast(message) {
  const node = $("toast");
  node.textContent = message;
  node.classList.add("visible");
  setTimeout(() => node.classList.remove("visible"), 4200);
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || response.statusText);
    error.data = data;
    throw error;
  }
  return data;
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === name));
  document.querySelectorAll(".panel").forEach((panel) => panel.classList.remove("active"));
  $(`tab-${name}`).classList.add("active");
}

function providerTemplate(provider) {
  return `
    <div class="provider" data-provider="${provider.id}">
      <label class="enabled"><input type="checkbox" class="p-enabled" ${provider.enabled ? "checked" : ""} /> Aktif</label>
      <label>Ad <input class="p-name" value="${escapeAttr(provider.display_name || "")}" /></label>
      <label>Tip
        <select class="p-kind">
          <option value="openai_compatible" ${provider.kind !== "gemini" ? "selected" : ""}>OpenAI compatible</option>
          <option value="gemini" ${provider.kind === "gemini" ? "selected" : ""}>Gemini</option>
        </select>
      </label>
      <label>Model <input class="p-model" value="${escapeAttr(provider.model || "")}" /></label>
      <label>Base URL <input class="p-url" value="${escapeAttr(provider.base_url || "")}" /></label>
      <label>API Key <input class="p-key" type="password" value="${escapeAttr(provider.api_key || "")}" /></label>
      <button class="remove-provider">Sil</button>
    </div>`;
}

function escapeAttr(value) {
  return String(value).replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;");
}

function renderProviders() {
  const list = $("providerList");
  list.innerHTML = state.config.providers.map(providerTemplate).join("");
  list.querySelectorAll(".remove-provider").forEach((button) => {
    button.addEventListener("click", () => {
      const row = button.closest(".provider");
      state.config.providers = state.config.providers.filter((p) => p.id !== row.dataset.provider);
      renderProviders();
      renderRoleChoices();
    });
  });
  list.querySelectorAll(".p-enabled, .p-name, .p-model").forEach((input) => {
    input.addEventListener("change", renderRoleChoices);
    input.addEventListener("input", () => {
      if (input.classList.contains("p-name") || input.classList.contains("p-model")) renderRoleChoices();
    });
  });
  renderRoleChoices();
}

function activeProvidersFromDom() {
  syncProvidersFromDom();
  return state.config.providers.filter((provider) => provider.enabled);
}

function renderRoleChoices() {
  const active = activeProvidersFromDom();
  const empty = `<p class="small">Önce AI API'ları sekmesinden en az bir sağlayıcıyı aktif et.</p>`;
  $("translatorChoices").innerHTML = active.length
    ? active.map((p, index) => `<label class="choice"><span>${p.display_name}<br><small>${p.model || p.kind}</small></span><input type="checkbox" value="${p.id}" class="translator-choice" ${index === 0 ? "checked" : ""}></label>`).join("")
    : empty;
  $("proofreaderChoices").innerHTML = active.length
    ? active.map((p, index) => `<label class="choice"><span>${p.display_name}<br><small>${p.model || p.kind}</small></span><input type="checkbox" value="${p.id}" class="proofreader-choice" ${index === 1 ? "checked" : ""}></label>`).join("")
    : empty;
}

function syncProvidersFromDom() {
  const rows = [...document.querySelectorAll(".provider")];
  if (!rows.length || !state.config) return;
  state.config.providers = rows.map((row, index) => ({
    id: row.dataset.provider,
    display_name: row.querySelector(".p-name").value.trim() || row.dataset.provider,
    kind: row.querySelector(".p-kind").value,
    enabled: row.querySelector(".p-enabled").checked,
    api_key: row.querySelector(".p-key").value,
    api_key_env: "",
    model: row.querySelector(".p-model").value.trim(),
    base_url: row.querySelector(".p-url").value.trim(),
    priority: index + 1,
  }));
}

function selectedValues(selector) {
  return [...document.querySelectorAll(selector)].filter((node) => node.checked).map((node) => node.value);
}

function collectConfig() {
  syncProvidersFromDom();
  state.config.translation.source_lang = $("sourceLang").value;
  state.config.translation.target_lang = $("targetLang").value;
  state.config.translation.mode = $("mode").value;
  state.config.translation.chunk_chars = Number($("chunkChars").value || 9000);
  state.config.translation.glossary_path = $("glossaryPath").value;
  return state.config;
}

async function saveConfig() {
  const config = collectConfig();
  state.config = await requestJson("/api/config", { method: "POST", body: JSON.stringify(config) }).then((r) => r.config);
  renderProviders();
  toast("Ayarlar kaydedildi.");
}

function addProvider() {
  syncProvidersFromDom();
  const id = `custom-${Date.now()}`;
  state.config.providers.push({
    id,
    display_name: "Yeni AI",
    kind: "openai_compatible",
    enabled: false,
    api_key: "",
    api_key_env: "",
    model: "",
    base_url: "https://example.com/v1/chat/completions",
    priority: state.config.providers.length + 1,
  });
  renderProviders();
}

async function uploadSelectedFile() {
  const file = $("fileInput").files[0];
  if (!file) return;
  $("uploadStatus").textContent = `${file.name} yükleniyor`;
  $("uploadBar").style.width = "0%";
  await new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/upload");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) $("uploadBar").style.width = `${Math.round((event.loaded / event.total) * 100)}%`;
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        const data = JSON.parse(xhr.responseText);
        state.uploadedPath = data.input_path;
        $("inputPath").value = data.input_path;
        $("outputPath").value = data.suggested_output_path;
        $("uploadStatus").textContent = `${formatBytes(data.bytes)} yüklendi`;
        resolve(data);
      } else {
        reject(new Error(xhr.responseText || "Upload failed"));
      }
    };
    xhr.onerror = () => reject(new Error("Upload failed"));
    xhr.send(file);
  });
  toast("Dosya siteye yüklendi.");
}

function payloadBase() {
  return {
    input_path: $("inputPath").value.trim(),
    output_path: $("outputPath").value.trim(),
    source_lang: $("sourceLang").value,
    target_lang: $("targetLang").value,
    mode: $("mode").value,
    chunk_chars: Number($("chunkChars").value || 9000),
    translator_provider_ids: selectedValues(".translator-choice"),
    proofreader_provider_ids: selectedValues(".proofreader-choice"),
  };
}

async function estimateJob() {
  await saveConfig();
  const payload = payloadBase();
  if (!payload.input_path) throw new Error("Önce dosya yükle veya yerel yol gir.");
  state.estimate = await requestJson("/estimate", { method: "POST", body: JSON.stringify(payload) });
  renderEstimate(state.estimate);
}

function renderEstimate(estimate) {
  $("estimateTitle").textContent = `${estimate.formatted_size} / ${estimate.estimated_duration}`;
  $("estimateDetail").textContent =
    `${estimate.file_count} dosya, yaklaşık ${estimate.estimated_chunks} parça, ${estimate.estimated_api_calls} API çağrısı. ${estimate.risk_label}`;
  $("confirmWrap").classList.toggle("visible", Boolean(estimate.requires_confirmation));
}

async function startJob() {
  const payload = payloadBase();
  if (!payload.input_path) throw new Error("Önce dosya yükle veya yerel yol gir.");
  if (!payload.output_path) throw new Error("Çıktı yolu boş.");
  payload.confirmed = $("confirmLargeJob").checked || !(state.estimate && state.estimate.requires_confirmation);
  try {
    const data = await requestJson("/translate-file", { method: "POST", body: JSON.stringify(payload) });
    toast(`İş başladı: ${data.job_id}`);
    switchTab("jobs");
    await refreshJobs();
  } catch (error) {
    if (error.data && error.data.error === "confirmation_required") {
      state.estimate = error.data.estimate;
      renderEstimate(state.estimate);
      throw new Error("Bu büyük iş için onay kutusunu işaretlemen gerekiyor.");
    }
    throw error;
  }
}

async function refreshJobs() {
  const data = await requestJson("/jobs");
  const jobs = data.jobs.reverse();
  $("jobsList").innerHTML = jobs.length ? jobs.map(renderJob).join("") : `<p class="small">Henüz iş yok.</p>`;
}

function renderJob(job) {
  const progress = Number(job.progress || 0);
  const download = job.status === "done" ? `<a href="/jobs/${job.id}/download"><button>İndir</button></a>` : "";
  return `
    <div class="job">
      <div class="job-head">
        <strong>${job.status.toUpperCase()} - ${job.id.slice(0, 8)}</strong>
        <span>${progress.toFixed(1)}%</span>
      </div>
      <div class="progress"><span style="width:${Math.min(100, progress)}%"></span></div>
      <p class="small">${escapeHtml(job.message || "")}</p>
      <p class="small">${escapeHtml(job.output_path || "")}</p>
      ${download}
    </div>`;
}

function escapeHtml(value) {
  return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function setDefaultOutput() {
  const input = $("inputPath").value.trim();
  if (!input) return;
  const target = $("targetLang").value;
  const slash = Math.max(input.lastIndexOf("\\"), input.lastIndexOf("/"));
  const dir = slash >= 0 ? input.slice(0, slash + 1) : "";
  const name = slash >= 0 ? input.slice(slash + 1) : input;
  const dot = name.lastIndexOf(".");
  if (dot > 0) $("outputPath").value = `${dir}${name.slice(0, dot)}.${target}${name.slice(dot)}`;
  else $("outputPath").value = `${input}_${target}`;
}

function formatBytes(bytes) {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = Number(bytes);
  for (const unit of units) {
    if (value < 1024 || unit === "TB") return unit === "B" ? `${value} ${unit}` : `${value.toFixed(1)} ${unit}`;
    value /= 1024;
  }
}

async function init() {
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => switchTab(tab.dataset.tab)));
  $("addProviderBtn").addEventListener("click", addProvider);
  $("saveConfigBtn").addEventListener("click", () => saveConfig().catch((e) => toast(e.message)));
  $("fileInput").addEventListener("change", () => uploadSelectedFile().catch((e) => toast(e.message)));
  $("estimateBtn").addEventListener("click", () => estimateJob().catch((e) => toast(e.message)));
  $("startBtn").addEventListener("click", () => startJob().catch((e) => toast(e.message)));
  $("refreshJobsBtn").addEventListener("click", () => refreshJobs().catch((e) => toast(e.message)));
  $("defaultOutputBtn").addEventListener("click", setDefaultOutput);
  $("targetLang").addEventListener("change", setDefaultOutput);

  const health = await requestJson("/health");
  $("healthStatus").textContent = health.ok ? "API açık" : "API kapalı";
  state.config = await requestJson("/api/config");
  $("sourceLang").value = state.config.translation.source_lang || "auto";
  $("targetLang").value = state.config.translation.target_lang || "tr";
  $("mode").value = state.config.translation.mode || "hybrid";
  $("chunkChars").value = state.config.translation.chunk_chars || 9000;
  $("glossaryPath").value = state.config.translation.glossary_path || "";
  const port = location.port ? `:${location.port}` : "";
  $("apiBase").textContent = `${location.protocol}//${location.hostname}${port}`;
  renderProviders();
  await refreshJobs();
  setInterval(refreshJobs, 2500);
}

init().catch((error) => {
  $("healthStatus").textContent = "Hata";
  toast(error.message);
});
