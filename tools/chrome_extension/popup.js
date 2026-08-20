const BRIDGE_URL = "http://localhost:8765";

let capturedSnips = [];
let isBridgeOnline = false;

document.addEventListener("DOMContentLoaded", async () => {
  await checkBridgeStatus();
  await loadStoredSnips();
  await populateTabMetadata();
  setupListeners();
});

async function checkBridgeStatus() {
  const statusPill = document.getElementById("bridgeStatus");
  const statusText = document.getElementById("bridgeStatusText");

  try {
    const res = await fetch(`${BRIDGE_URL}/health`, { method: "GET" });
    if (res.ok) {
      isBridgeOnline = true;
      statusPill.className = "bridge-status-pill online";
      statusText.textContent = "Bridge Online";
    } else {
      throw new Error("Bridge offline");
    }
  } catch (err) {
    isBridgeOnline = false;
    statusPill.className = "bridge-status-pill offline";
    statusText.textContent = "Bridge Offline (Run Bridge)";
  }
}

async function loadStoredSnips() {
  const data = await chrome.storage.local.get([
    "capturedSnips",
    "targetMode",
    "userNotes",
  ]);
  if (data.capturedSnips && Array.isArray(data.capturedSnips)) {
    capturedSnips = data.capturedSnips;
  }
  if (data.targetMode) {
    document.getElementById("targetMode").value = data.targetMode;
  }
  if (data.userNotes) {
    document.getElementById("userNotes").value = data.userNotes;
  }
  renderGallery();
}

async function saveStoredSnips() {
  await chrome.storage.local.set({
    capturedSnips,
    targetMode: document.getElementById("targetMode").value,
    userNotes: document.getElementById("userNotes").value,
  });
}

async function populateTabMetadata() {
  const objInput = document.getElementById("objectName");
  if (!objInput.value) {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.title) {
      let cleaned = tab.title.split("-")[0].split("|")[0].split("—")[0].trim();
      objInput.value = cleaned.slice(0, 40) || "3D Model";
    }
  }
}

function renderGallery() {
  const gallery = document.getElementById("snipGallery");
  const countEl = document.getElementById("snipCount");
  const clearBtn = document.getElementById("btnClearAll");
  const sendBtn = document.getElementById("btnSendToAntigravity");

  countEl.textContent = capturedSnips.length;

  if (capturedSnips.length === 0) {
    gallery.className = "snip-gallery-empty";
    gallery.innerHTML = `
      <div class="empty-icon">📐</div>
      <p class="empty-title">No snips captured yet</p>
      <p class="empty-desc">Click "Snip Area" or right-click any image on the web</p>
    `;
    clearBtn.classList.add("hidden");
    sendBtn.disabled = true;
    return;
  }

  clearBtn.classList.remove("hidden");
  sendBtn.disabled = false;

  gallery.className = "gallery-grid";
  gallery.innerHTML = "";

  capturedSnips.forEach((snip, index) => {
    const card = document.createElement("div");
    card.className = "snip-thumb-card";

    const img = document.createElement("img");
    img.src = snip.dataUrl;
    img.className = "snip-thumb-img";

    const delBtn = document.createElement("button");
    delBtn.className = "snip-thumb-del";
    delBtn.innerHTML = "✕";
    delBtn.title = "Delete this snip";
    delBtn.addEventListener("click", () => {
      capturedSnips.splice(index, 1);
      saveStoredSnips();
      renderGallery();
    });

    const tag = document.createElement("div");
    tag.className = "snip-thumb-tag";
    tag.textContent = snip.label || `View ${index + 1}`;

    card.appendChild(img);
    card.appendChild(delBtn);
    card.appendChild(tag);
    gallery.appendChild(card);
  });
}

function setupListeners() {
  // Snip Area
  document.getElementById("btnSnipArea").addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.id) {
      window.close(); // Close popup so user can snip on page
      chrome.tabs.sendMessage(tab.id, { action: "START_SNIP_AREA" });
    }
  });

  // Capture Full Tab
  document.getElementById("btnCaptureTab").addEventListener("click", async () => {
    try {
      const dataUrl = await chrome.tabs.captureVisibleTab(null, { format: "png" });
      capturedSnips.push({
        dataUrl,
        angleTag: `view_${capturedSnips.length + 1}`,
        label: `Full Tab ${capturedSnips.length + 1}`,
        timestamp: Date.now(),
      });
      await saveStoredSnips();
      renderGallery();
      showToast("📸 Captured full tab viewport!");
    } catch (err) {
      showToast("Failed to capture tab: " + err.message);
    }
  });

  // File Upload
  document.getElementById("fileInput").addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = async (event) => {
      capturedSnips.push({
        dataUrl: event.target.result,
        angleTag: `uploaded_${capturedSnips.length + 1}`,
        label: file.name.slice(0, 15),
        timestamp: Date.now(),
      });
      await saveStoredSnips();
      renderGallery();
      showToast(`📁 Uploaded ${file.name}!`);
    };
    reader.readAsDataURL(file);
  });

  // Clear All
  document.getElementById("btnClearAll").addEventListener("click", async () => {
    capturedSnips = [];
    await saveStoredSnips();
    renderGallery();
    showToast("Cleared all snips.");
  });

  // Save fields on change
  document.getElementById("targetMode").addEventListener("change", saveStoredSnips);
  document.getElementById("userNotes").addEventListener("input", saveStoredSnips);

  // Beam to Antigravity
  document.getElementById("btnSendToAntigravity").addEventListener("click", sendToAntigravity);
}

async function sendToAntigravity() {
  const btn = document.getElementById("btnSendToAntigravity");
  const objName = document.getElementById("objectName").value.trim() || "3D Model";
  const targetMode = document.getElementById("targetMode").value;
  const userNotes = document.getElementById("userNotes").value.trim();

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const sourceUrl = tab ? tab.url : "";

  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-sm"></span> Beaming to Antigravity...`;

  const payload = {
    mainObject: objName,
    targetSoftware: targetMode,
    notes: userNotes,
    sourceUrl: sourceUrl,
    views: capturedSnips.map((s, idx) => ({
      dataUrl: s.dataUrl,
      angleTag: s.angleTag || `angle_${idx + 1}`,
      label: s.label || `View ${idx + 1}`,
    })),
    includeAudit: true,
  };

  try {
    const res = await fetch(`${BRIDGE_URL}/build`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const result = await res.json();
    if (res.ok) {
      showToast("🚀 Blueprint beamed! Antigravity Pro Vision analyzing...");
      capturedSnips = [];
      await saveStoredSnips();
      renderGallery();
    } else {
      throw new Error(result.error || "Bridge returned error");
    }
  } catch (err) {
    showToast("❌ Connection error: Is Antigravity Bridge running on port 8765?");
  } finally {
    btn.disabled = capturedSnips.length === 0;
    btn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg><span>Beam to Antigravity 3D</span>`;
  }
}

function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  setTimeout(() => {
    toast.classList.add("hidden");
  }, 4000);
}
