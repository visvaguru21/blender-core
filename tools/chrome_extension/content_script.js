// Content Script for Interactive Screen Area Snip
let overlayEl = null;
let startX = 0, startY = 0;
let isDragging = false;
let selectionBox = null;

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === "START_SNIP_AREA") {
    initSnipOverlay();
    sendResponse({ status: "overlay_started" });
  }
});

function initSnipOverlay() {
  if (overlayEl) return;

  overlayEl = document.createElement("div");
  overlayEl.className = "imgprompt-snip-overlay";

  selectionBox = document.createElement("div");
  selectionBox.className = "imgprompt-selection-box";
  selectionBox.style.display = "none";

  const tip = document.createElement("div");
  tip.className = "imgprompt-snip-tip";
  tip.textContent = "✂️ Click and drag to snip reference image / blueprint (ESC to cancel)";

  overlayEl.appendChild(selectionBox);
  overlayEl.appendChild(tip);
  document.body.appendChild(overlayEl);

  overlayEl.addEventListener("mousedown", onMouseDown);
  window.addEventListener("mousemove", onMouseMove);
  window.addEventListener("mouseup", onMouseUp);
  window.addEventListener("keydown", onKeyDown);
}

function onMouseDown(e) {
  isDragging = true;
  startX = e.clientX;
  startY = e.clientY;

  selectionBox.style.left = `${startX}px`;
  selectionBox.style.top = `${startY}px`;
  selectionBox.style.width = "0px";
  selectionBox.style.height = "0px";
  selectionBox.style.display = "block";
}

function onMouseMove(e) {
  if (!isDragging) return;

  const currentX = e.clientX;
  const currentY = e.clientY;

  const left = Math.min(startX, currentX);
  const top = Math.min(startY, currentY);
  const width = Math.abs(currentX - startX);
  const height = Math.abs(currentY - startY);

  selectionBox.style.left = `${left}px`;
  selectionBox.style.top = `${top}px`;
  selectionBox.style.width = `${width}px`;
  selectionBox.style.height = `${height}px`;
}

async function onMouseUp(e) {
  if (!isDragging) return;
  isDragging = false;

  const rect = selectionBox.getBoundingClientRect();
  cleanupOverlay();

  if (rect.width < 10 || rect.height < 10) return;

  // Ask background to capture the visible tab, then crop the bounding rectangle
  chrome.runtime.sendMessage({ action: "CAPTURE_VISIBLE_TAB" }, (response) => {
    if (response && response.dataUrl) {
      cropCapturedImage(response.dataUrl, rect);
    }
  });
}

function onKeyDown(e) {
  if (e.key === "Escape") {
    cleanupOverlay();
  }
}

function cleanupOverlay() {
  if (overlayEl) {
    overlayEl.removeEventListener("mousedown", onMouseDown);
    window.removeEventListener("mousemove", onMouseMove);
    window.removeEventListener("mouseup", onMouseUp);
    window.removeEventListener("keydown", onKeyDown);
    overlayEl.remove();
    overlayEl = null;
    selectionBox = null;
  }
}

function cropCapturedImage(fullDataUrl, rect) {
  const img = new Image();
  img.onload = async () => {
    const dpr = window.devicePixelRatio || 1;
    const canvas = document.createElement("canvas");
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;

    const ctx = canvas.getContext("2d");
    ctx.drawImage(
      img,
      rect.left * dpr,
      rect.top * dpr,
      rect.width * dpr,
      rect.height * dpr,
      0,
      0,
      canvas.width,
      canvas.height
    );

    const croppedDataUrl = canvas.toDataURL("image/png");

    // Save to storage
    const data = await chrome.storage.local.get(["capturedSnips"]);
    const snips = data.capturedSnips || [];
    snips.push({
      dataUrl: croppedDataUrl,
      angleTag: `snip_${snips.length + 1}`,
      label: `Snip ${snips.length + 1} (${Math.round(rect.width)}x${Math.round(rect.height)})`,
      timestamp: Date.now(),
    });

    await chrome.storage.local.set({ capturedSnips: snips });
    showSnipSuccessToast();
  };
  img.src = fullDataUrl;
}

function showSnipSuccessToast() {
  const toast = document.createElement("div");
  toast.className = "imgprompt-snip-floating-toast";
  toast.innerHTML = `⚡ <b>Snip Captured!</b> Click ImgPrompt extension icon to beam to Antigravity 3D.`;
  document.body.appendChild(toast);

  setTimeout(() => {
    toast.remove();
  }, 4000);
}
