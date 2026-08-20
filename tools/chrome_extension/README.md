# ⚡ ImgPrompt 3D Snip Extension for Antigravity

A zero-API-key Chrome extension that lets you snip blueprints, CAD technical drawings, or 3D product photos on any webpage and beam them directly into **Antigravity** for analysis by frontier **Pro Vision Models**.

---

## 🚀 Key Advantages
- **Zero API Keys & Zero Token Costs**: Uses Antigravity's built-in Pro AI model instead of requiring third-party OpenAI/Gemini/Claude API keys.
- **Interactive Screen Area Snip**: Click and drag a rectangle over any blueprint, diagram, or photo.
- **Right-Click Context Menu**: Right-click any image on the web $\to$ **"⚡ Beam image to Antigravity 3D"**.
- **Full CAD Automation**: Directly triggers `blueprint-to-3d-model` and `cad-spec-driven-design` in `blender-core`.

---

## ⌨️ Global Keyboard Shortcuts (Instant Snip on Any Tab)

| Action | 🍎 Mac Shortcut | 🪟 Windows / Linux | Description |
| :--- | :--- | :--- | :--- |
| **Instant 3D Area Snip** | **`Option + S` (`⌥S`)** | `Alt + S` | Darkens screen instantly so you can drag-and-crop any blueprint/photo. |
| **Instant Full Tab Beam** | **`Option + B` (`⌥B`)** | `Alt + B` | Instantly captures entire viewport and beams to Antigravity. |
| **Right-Click Snip** | Right-Click Image | Right-Click Image | "⚡ Beam image to Antigravity 3D" |

*Tip: You can customize these shortcuts anytime in Chrome by visiting `chrome://extensions/shortcuts`.*

---

## 📦 How to Install (30 Seconds)

1. Open **Google Chrome** and navigate to `chrome://extensions/`.
2. Toggle **Developer mode** in the top-right corner.
3. Click **Load unpacked** (top-left).
4. Select the directory:
   ```
   /Users/visva/blender-core/tools/chrome_extension
   ```
5. The **ImgPrompt 3D** icon will appear in your Chrome toolbar!

---

## 🔌 Running the Antigravity Bridge Daemon

Make sure the bridge daemon is running in the background:
```bash
python3 scripts/bridge/antigravity_bridge.py
```
*(Or via `python3 scripts/paramacraft.py bridge`)*

- The extension's status pill will turn **🟢 Bridge Online**.
- When you click **"Beam to Antigravity 3D"**, reference images are saved to `blueprints/` and a native macOS alert notifies you that your 3D task is ready in Antigravity!
