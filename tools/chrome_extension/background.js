// Background Service Worker for ImgPrompt 3D Snip Extension
const BRIDGE_URL = "http://localhost:8765";

// Set up Context Menu on install
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "send-to-antigravity",
    title: "⚡ Beam image to Antigravity 3D",
    contexts: ["image"],
  });
});

// Handle Context Menu click
chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId === "send-to-antigravity" && info.srcUrl) {
    try {
      const dataUrl = await fetchImageAsDataUrl(info.srcUrl);
      const pageTitle = tab ? tab.title.split("-")[0].trim() : "3D Model";

      const payload = {
        mainObject: pageTitle || "Web Image Model",
        targetSoftware: "AUTO (AI Smart Choice)",
        sourceUrl: info.pageUrl || "",
        views: [
          {
            dataUrl: dataUrl,
            angleTag: "web_image",
            label: "Right-Click Snip",
          },
        ],
        includeAudit: true,
      };

      const res = await fetch(`${BRIDGE_URL}/build`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        notifyTab(tab.id, "🚀 Image beamed directly to Antigravity 3D!");
      } else {
        notifyTab(tab.id, "⚠️ Antigravity bridge returned an error.");
      }
    } catch (err) {
      notifyTab(tab ? tab.id : null, "❌ Bridge offline: Run python3 scripts/bridge/antigravity_bridge.py");
    }
  }
});

// Handle Keyboard Shortcuts
chrome.commands.onCommand.addListener(async (command) => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.id) return;

  if (command === "snip_area") {
    // Launch interactive crosshair snip overlay on active tab
    chrome.tabs.sendMessage(tab.id, { action: "START_SNIP_AREA" }, (response) => {
      if (chrome.runtime.lastError) {
        // If content script was not injected on tab, inject it on the fly
        chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: ["content_script.js"]
        }, () => {
          chrome.scripting.insertCSS({
            target: { tabId: tab.id },
            files: ["content_style.css"]
          }, () => {
            chrome.tabs.sendMessage(tab.id, { action: "START_SNIP_AREA" });
          });
        });
      }
    });
  } else if (command === "quick_beam_tab") {
    // 1-Click Instant Full Tab Capture & Beam to Antigravity
    try {
      chrome.tabs.captureVisibleTab(null, { format: "png" }, async (dataUrl) => {
        if (!dataUrl) return;
        const pageTitle = tab.title ? tab.title.split("-")[0].trim() : "3D Model";

        const payload = {
          mainObject: pageTitle || "Full Tab View",
          targetSoftware: "AUTO (AI Smart Choice)",
          sourceUrl: tab.url || "",
          views: [{ dataUrl, angleTag: "full_viewport", label: "Instant Tab Beam" }],
          includeAudit: true
        };

        const res = await fetch(`${BRIDGE_URL}/build`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });

        if (res.ok) {
          notifyTab(tab.id, "🚀 Full tab beamed to Antigravity 3D! Pro Vision analyzing...");
        } else {
          notifyTab(tab.id, "⚠️ Bridge returned error.");
        }
      });
    } catch (err) {
      notifyTab(tab.id, "❌ Bridge offline: Run python3 scripts/bridge/antigravity_bridge.py");
    }
  }
});

// Handle messages from content script or popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === "CAPTURE_VISIBLE_TAB") {
    chrome.tabs.captureVisibleTab(null, { format: "png" }, (dataUrl) => {
      sendResponse({ dataUrl });
    });
    return true; // Keep channel open for async response
  }
});

async function fetchImageAsDataUrl(url) {
  if (url.startsWith("data:")) return url;

  const response = await fetch(url);
  const blob = await response.blob();

  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

function notifyTab(tabId, message) {
  if (!tabId) return;
  chrome.scripting.executeScript({
    target: { tabId },
    func: (msg) => {
      const toast = document.createElement("div");
      toast.className = "imgprompt-snip-floating-toast";
      toast.innerHTML = msg;
      document.body.appendChild(toast);
      setTimeout(() => toast.remove(), 4000);
    },
    args: [message],
  });
}
