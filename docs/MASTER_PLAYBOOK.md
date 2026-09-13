# 🚀 The Ultimate Master Playbook: `blender-core` 3D Invention Factory

> **Historical reference:** This playbook describes legacy and experimental
> workflows. They are out of scope for the active product path. Use
> [Supported Scope](SCOPE.md) for the current Blender-MCP-centered workflow.

> **Welcome to `blender-core`!** 🎨✨  
> Think of this repository as a **super-smart, robotic 3D invention factory**. If you can imagine something, sketch it on a napkin, take a photo of a broken toy, or write a single sentence, this factory turns your idea into a real, physical plastic object printed on your **Bambu Lab P1S 3D printer**!

---

## 🗺️ Table of Contents
1. [🌟 The Big Picture: How the Magic Factory Works](#1--the-big-picture-how-the-magic-factory-works)
2. [🤖 Meet the 8 Superpower Engines](#2--meet-the-8-superpower-engines)
   - [Engine 1: Blueprint to 3D Model (Sketch ➡️ 3D Solid)](#engine-1-blueprint-to-3d-model-sketch-to-3d-solid)
   - [Engine 2: Adaptive Print Optimizer (Smart Plastic & Speed Superhero)](#engine-2-adaptive-print-optimizer-smart-plastic--speed-superhero)
   - [Engine 3: OpenSCAD AI Bridge (Code & Parametric Customizer)](#engine-3-openscad-ai-bridge-code--parametric-customizer)
   - [Engine 4: Headless Bambu Studio Slicer (The 3D Chef)](#engine-4-headless-bambu-studio-slicer-the-3d-chef)
   - [Engine 5: Fusion 360 Live CAD Bridge (Robot Hands in Fusion)](#engine-5-fusion-360-live-cad-bridge-robot-hands-in-fusion)
   - [Engine 6: Antigravity Chrome Bridge (Web Capture Magic)](#engine-6-antigravity-chrome-bridge-web-capture-magic)
   - [Engine 7: Instant 3D Generator & Blender Toolkit](#engine-7-instant-3d-generator--blender-toolkit)
   - [Engine 8: ParamaCraft Visual Studio & Customizer (MakerLab Workflow)](#engine-8-paramacraft-visual-studio--customizer-makerlab-workflow)
3. [🎯 The 7 Core Real-World Use Cases (With Copy-Paste Prompts!)](#3--the-7-core-real-world-use-cases-with-copy-paste-prompts)
   - [Use Case 1: "Turn My Drawing / Blueprint into a Real 3D Print"](#use-case-1-turn-my-drawing--blueprint-into-a-real-3d-print)
   - [Use Case 2: "Make My Print 2x Faster and Save 30% Plastic, But Keep It Super Strong!"](#use-case-2-make-my-print-2x-faster-and-save-30-plastic-but-keep-it-super-strong)
   - [Use Case 3: "Build Me a Custom Desk Organizer or Keychain"](#use-case-3-build-me-a-custom-desk-organizer-or-keychain)
   - [Use Case 4: "Capture a 3D Concept from Chrome and Send to IDE"](#use-case-4-capture-a-3d-concept-from-chrome-and-send-to-ide)
   - [Use Case 5: "Sculpt in Fusion 360 or OpenSCAD with Plain English"](#use-case-5-sculpt-in-fusion-360-or-openscad-with-plain-english)
   - [Use Case 6: "Pre-Flight Safety Check: Will This Print Safely on P1S?"](#use-case-6-pre-flight-safety-check-will-this-print-safely-on-p1s)
   - [Use Case 7: "Interactive Web Customizer: Tweak Sliders, 3D Preview & 1-Click P1S Slicing"](#use-case-7-interactive-web-customizer-tweak-sliders-3d-preview--1-click-p1s-slicing)
4. [🛡️ The Quality Gates: How We Guarantee Zero Failed Prints](#4--the-quality-gates-how-we-guarantee-zero-failed-prints)
5. [🖨️ Bambu Lab P1S Target Rules & Constraints](#5--bambu-lab-p1s-target-rules--constraints)
6. [🆘 Troubleshooting & Plain-English Error Decoder](#6--troubleshooting--plain-english-error-decoder)

---

## 1. 🌟 The Big Picture: How the Magic Factory Works

### 🧒 The 10-Year-Old Explanation:
Imagine you have a magical box with robot arms, high-tech measuring laser beams, and a super-fast 3D printer:
1. **You give it an idea:** A photo, a drawing, or a sentence like *"Make me a dinosaur pencil stand."*
2. **The Engineers Build the Blueprint:** Math wizards (`build123d` & `OpenSCAD`) calculate the exact shape down to the millimeter.
3. **The Armor Specialist Optimizes:** It adds thick armor around screw holes so it never breaks, but makes the inside light like a honeycomb so you don't waste your plastic filament.
4. **The Quality Inspector Checks:** It tests if the part is waterproof, fits inside the printer bed, and won't fall over.
5. **The Slicer Chef Bakes the File:** Bambu Studio creates the exact printing instructions (`.3mf` / G-code).
6. **You Press Print:** Your Bambu Lab P1S prints the perfect part!

```mermaid
graph TD
    A["💡 Your Idea / Sketch / Webpage"] --> B["📐 Precision 3D Modeling (build123d / OpenSCAD / Fusion 360)"]
    B --> C["🔍 3D Quality & Manifold Inspection (model_qa)"]
    C --> D["⚡ Adaptive Print Optimization (print-optimizer: 9-Zone Armor & Lightening)"]
    D --> E["🧑‍🍳 Headless Bambu Studio Slicing & Verification"]
    E --> F["🎁 Ready-to-Print 3MF File for Bambu Lab P1S!"]
```

---

## ⚡ 100X Agentic Skills Ecosystem

Synthesized from **`obra/superpowers`**, **`addyosmani/agent-skills`**, and **`Shubhamsaboo/awesome-llm-apps`**, `blender-core` implements an autonomous 6-stage engineering lifecycle:

```
  DEFINE (/spec)     PLAN (/plan)      BUILD (/build)    VERIFY (/test)    REVIEW (/review)    SHIP (/ship)
 ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐  ┌──────────────┐
 │ Interrogate  │─▶│ Architecture │─▶│ Parametric   │─▶│ Manifold QA  │─▶│ Slicing Audit  │─▶│ Bambu 3MF &  │
 │ Tolerances   │  │ Breakdown    │  │ Code Impl    │  │ & Bed Check  │  │ & Overhangs    │  │ STEP Release │
 └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘  └────────────────┘  └──────────────┘
```

### 🧠 Core Agent Skills in `.agents/skills/`
1. [`cad-spec-driven-design`](file:///Users/visva/blender-core/.agents/skills/cad-spec-driven-design/SKILL.md) — 5-axis requirements interrogation (Envelope, Fit & Tolerances, Mechanical Shear Vectors, Overhangs, Parameter Schemas) before writing a single line of CAD.
2. [`parametric-tdd-and-qa`](file:///Users/visva/blender-core/.agents/skills/parametric-tdd-and-qa/SKILL.md) — 3D Test-Driven Development with closed-loop geometry verification, manifold integrity gates, and headless Bambu Studio proof.
3. [`advisor-orchestrator-cad`](file:///Users/visva/blender-core/.agents/skills/advisor-orchestrator-cad/SKILL.md) — 3-tier multi-agent coordination loop (Advisor $\to$ Orchestrator $\to$ Worker) for complex multi-component 3D assemblies.
4. [`print-performance-audit`](file:///Users/visva/blender-core/.agents/skills/print-performance-audit/SKILL.md) — Automated manufacturing performance audit measuring exact print time, filament mass ($g$), layer count, and cost.
5. [`blueprint-to-3d-model`](file:///Users/visva/blender-core/.agents/skills/blueprint-to-3d-model/SKILL.md) — Converts 2D drawings and technical blueprints into validated 3D STEP/3MF models.
6. [`adaptive-print-optimization`](file:///Users/visva/blender-core/.agents/skills/adaptive-print-optimization/SKILL.md) — 9-zone reinforcement & speed optimizer for Bambu Lab P1S.

---

### Engine 1: Blueprint to 3D Model (Sketch to 3D Solid)
* **What is it?** A system that takes an image, technical drawing, or blueprint and builds a real, solid CAD model (`.step`, `.stl`, `.3mf`).
* **Kid Metaphor:** Like giving a sketch of a castle to a master LEGO builder who turns it into real, interlocking precision bricks!
* **Key Files:**
  - Skill: [`.agents/skills/blueprint-to-3d-model/SKILL.md`](file:///Users/visva/blender-core/.agents/skills/blueprint-to-3d-model/SKILL.md)
  - Scripts: `scripts/build_part.py`, `scripts/validate_spec.py`, `scripts/inspect_mesh.py`

#### How to use it:
1. Put your blueprint image in `blueprints/` or use an existing one.
2. Tell the AI: *"I want to build a 3D model from this blueprint."*
3. The AI creates a `build_spec.json`, verifies every dimension, runs `build_part.py` using `build123d`, and gives you a `.step` and `.3mf` file!

---

### Engine 2: Adaptive Print Optimizer (Smart Plastic & Speed Superhero)
* **What is it?** Normal slicers fill the entire inside of a print with the exact same density. Our optimizer creates **9 different zones** in the model: it makes bolt holes and necks super strong (5 walls, 60% infill), but makes big bulky middles light (2 walls, 8% lightning/gyroid infill).
* **Kid Metaphor:** Like giving a superhero heavy titanium armor on their chest and shield arm, but lightweight running shoes on their feet so they can run super fast!
* **Key Files:**
  - Skill: [`.agents/skills/adaptive-print-optimization/SKILL.md`](file:///Users/visva/blender-core/.agents/skills/adaptive-print-optimization/SKILL.md)
  - Pipeline: [`tools/print_opt/pipeline.py`](file:///Users/visva/blender-core/tools/print_opt/pipeline.py)
  - Playbook: [`.agents/skills/adaptive-print-optimization/resources/master-playbook.md`](file:///Users/visva/blender-core/.agents/skills/adaptive-print-optimization/resources/master-playbook.md)

#### How to use it (One-Line CLI):
```bash
python tools/print_opt/pipeline.py path/to/my_model.stl artifacts/task-01/ --intent functional-structural
```
* **Output:** Creates `baseline.3mf` (normal slicer) and `optimized.3mf` (smart slicer), slices both in Bambu Studio, and proves exact filament and time savings!

---

### Engine 3: OpenSCAD AI Bridge (Code & Parametric Customizer)
* **What is it?** A system that writes 3D models using pure mathematical code (`.scad`). You can change the height, width, hole diameter, or wall thickness with simple sliders or chat prompts.
* **Kid Metaphor:** Like a recipe for cookies where you can type *"make it 2 times taller and add 3 chocolate chips"*, and the oven bakes it immediately!
* **Key Files:**
  - Orchestrator: [`src/blender_core/openscad/openscad_workflow.py`](file:///Users/visva/blender-core/src/blender_core/openscad/openscad_workflow.py)
  - Parser & AI Bridge: [`src/blender_core/openscad/openscad_ai_bridge.py`](file:///Users/visva/blender-core/src/blender_core/openscad/openscad_ai_bridge.py)
  - Renderer: [`src/blender_core/openscad/openscad_renderer.py`](file:///Users/visva/blender-core/src/blender_core/openscad/openscad_renderer.py)

#### How to use it:
```python
from blender_core.openscad.openscad_workflow import OpenSCADWorkflow

flow = OpenSCADWorkflow()
flow.load_scad("assets/models/box.scad")
flow.apply_prompt("Make the box 120mm wide and round the outer corners by 5mm")
flow.render_stl()
```

---

### Engine 4: Headless Bambu Studio Slicer (The 3D Chef)
* **What is it?** A background controller that runs **Bambu Studio** automatically without opening any windows. It calculates print time, filament grams, layer speeds, and warns you if overhangs will droop.
* **Kid Metaphor:** A master chef who looks at your recipe, calculates how long it will bake down to the exact second, and tells you if your cake might collapse before putting it in the oven!
* **Key Files:**
  - Slicer Script: [`src/blender_core/slicer/bambu_ai_slicer.py`](file:///Users/visva/blender-core/src/blender_core/slicer/bambu_ai_slicer.py)
  - Prompts Guide: [`docs/mcp_slicer_prompts.md`](file:///Users/visva/blender-core/docs/mcp_slicer_prompts.md)

#### How to use it:
```bash
python src/blender_core/slicer/bambu_ai_slicer.py my_model.stl
```
* **Output:** Instant JSON with `print_time_str`, `filament_used_m`, `layer_count`, and `warnings`.

---

### Engine 5: Fusion 360 Live CAD Bridge (Robot Hands in Fusion)
* **What is it?** Direct communication between this AI assistant and **Autodesk Fusion 360**. You type what you want in chat, and it draws sketches, extrudes shapes, and fillets corners live on your screen in Fusion 360!
* **Kid Metaphor:** Remote-controlled robot hands that take control of Fusion 360 and build 3D models while you watch!
* **Key Files:**
  - Python Client: [`src/blender_core/mcp/fusion_mcp_client.py`](file:///Users/visva/blender-core/src/blender_core/mcp/fusion_mcp_client.py)
  - Setup Guide: [`docs/FUSION_MCP_GUIDE.md`](file:///Users/visva/blender-core/docs/FUSION_MCP_GUIDE.md)

#### How to use it:
```python
from blender_core.mcp.fusion_mcp_client import FusionMCPClient

client = FusionMCPClient()
client.create_rectangle(length=80.0, width=40.0)
client.extrude_profile(distance=25.0)
client.fillet_edges(radius=3.0)
```

---

### Engine 6: Antigravity Chrome Bridge & ImgPrompt Extension (Zero-API Web Snip)
* **What is it?** A zero-API-key Chrome extension and local bridge daemon on port `8765`. Snip any blueprint, 3D photo, or diagram on the web, or right-click any image $\to$ "⚡ Beam image to Antigravity 3D".
* **AI Scene Decomposition & Exclusion**: When Antigravity receives the image, its **Pro Vision Model** automatically detects all objects in the scene (separating the target part from scale props like pens, coins, hands, and background clutter) and interactively confirms exclusions before generating CAD!
* **Kid Metaphor:** A magic camera on your browser where you click on any picture on the internet, and your 3D workshop builds it instantly!
* **Key Files:**
  - Chrome Extension (Manifest V3): [`tools/chrome_extension/`](file:///Users/visva/blender-core/tools/chrome_extension/)
  - Bridge Daemon: [`scripts/bridge/antigravity_bridge.py`](file:///Users/visva/blender-core/scripts/bridge/antigravity_bridge.py)
  - Incoming Task Target: `blueprints/incoming_task.json`

#### How to install the Chrome Extension:
1. Open Chrome $\to$ `chrome://extensions/` $\to$ Enable **Developer mode**.
2. Click **Load unpacked** $\to$ Select `/Users/visva/blender-core/tools/chrome_extension`.

#### How to start the Bridge Daemon:
```bash
python3 scripts/bridge/antigravity_bridge.py
# Or:
python3 scripts/paramacraft.py bridge
```

---

### Engine 7: Instant 3D Generator & Blender Toolkit
* **What is it?** A collection of ready-to-run Python scripts that instantly generate practical everyday objects or manipulate complex meshes in Blender.
* **Kid Metaphor:** A toy box full of pre-made templates you can build in 2 seconds!
* **Included Generators:**
  - 🗄️ **Desk Organizers:** [`scripts/generators/generate_desk_organizer.py`](file:///Users/visva/blender-core/scripts/generators/generate_desk_organizer.py)
  - 🔑 **Keychains:** [`scripts/generators/generate_keychain.py`](file:///Users/visva/blender-core/scripts/generators/generate_keychain.py)
  - 🗑️ **Trash Bins:** [`scripts/generators/generate_trash_bin.py`](file:///Users/visva/blender-core/scripts/generators/generate_trash_bin.py)
  - 🌵 **Cactus Stands:** [`scripts/generators/generate_cactus_stand.py`](file:///Users/visva/blender-core/scripts/generators/generate_cactus_stand.py)
  - 🖼️ **Photo Stands:** [`scripts/blender/make_photo_stand.py`](file:///Users/visva/blender-core/scripts/blender/make_photo_stand.py)
  - ✂️ **Multi-Part Model Splitter:** [`scripts/utils/separate_model_parts.py`](file:///Users/visva/blender-core/scripts/utils/separate_model_parts.py)

---

### Engine 8: ParamaCraft Visual Studio & Customizer (MakerLab Workflow)
* **What is it?** A local visual parametric 3D customizer web studio mirroring MakerWorld MakerLab ParamaCraft. It gives you an interactive 3D WebGL viewport on a Bambu Lab P1S build plate, live slider controls, collapsible section accordions, search & filter bars, quick preset profiles, dual Customizer vs Editor (`/edit`) modes, manifold quality gates, **21 built-in parametric templates** across 7 categories, and direct **Headless Bambu Slicing verification** with print time, layer count, and filament metrics!
* **Kid Metaphor:** A video game customizer screen where you slide bars to customize your 3D parts, pick quick presets like "Medium Toolbox" or "AA Battery Caddy", preview them in 3D on your Bambu bed, test slicing metrics in seconds, and download ready-to-print 3MF / STL / STEP files!
* **Key Files:**
  - Guide: [`docs/PARAMACRAFT_GUIDE.md`](file:///Users/visva/blender-core/docs/PARAMACRAFT_GUIDE.md)
  - CLI & Server: [`scripts/paramacraft.py`](file:///Users/visva/blender-core/scripts/paramacraft.py)
  - Core Package: [`src/blender_core/paramacraft/`](file:///Users/visva/blender-core/src/blender_core/paramacraft/)

#### How to start the Web Studio:
```bash
python3 scripts/paramacraft.py serve --port 8766
```
👉 Open **`http://localhost:8766`** in your browser!

---

## 3. 🎯 The 7 Core Real-World Use Cases (With Copy-Paste Prompts!)

Here is exactly how to achieve anything in this repository. Just copy and paste these prompts!

---

### Use Case 1: "Turn My Drawing / Blueprint into a Real 3D Print"

> **Goal:** You have a technical drawing, sketch, or photo and want an accurate CAD file ready to manufacture.

#### 💬 Copy-Paste Prompt:
```text
I have a blueprint image in blueprints/view_1.png. 
Please follow the blueprint-to-3d-model workflow:
1. Run preflight doctor check.
2. Analyze all dimensions and build an evidence ledger.
3. Create the implementation_plan.md and build_spec.json.
4. Validate the spec and generate the 3D model (STEP + STL + 3MF).
5. Run dimensional, topological, and Bambu P1S printability gates.
```

#### ⚙️ What Happens Under the Hood:
1. Preflight verifies `build123d` and Blender MCP tools.
2. The AI measures every feature (height, width, holes, chamfers) and labels them `OBSERVED`, `INFERRED`, or `ASSUMED`.
3. `build123d` creates true BREP solid CAD geometry (STEP format).
4. `scripts/inspect_mesh.py` verifies the model is 100% manifold (watertight with no holes).
5. You receive your finished `.step` and `.3mf` files!

---

### Use Case 2: "Make My Print 2x Faster and Save 30% Plastic, But Keep It Super Strong!"

> **Goal:** You downloaded or created a heavy STL file and want to optimize it for your Bambu Lab P1S.

#### 💬 Copy-Paste Prompt:
```text
Please optimize my 3D model located at assets/models/heavy_bracket.stl for my Bambu Lab P1S.
1. Classify the part intent (Functional-Structural).
2. Segment the 9 critical zones (reinforce bolt collars and necks; lighten the interior core).
3. Generate modifier meshes and write both baseline.3mf and optimized.3mf.
4. Run headless closed-loop slicing in Bambu Studio.
5. Report the exact filament savings in grams and time saved in minutes.
```

#### ⚙️ What Happens Under the Hood:
1. `tools/print_opt/analysis` finds fastener holes, thin necks, and internal bulk volume.
2. The engine generates watertight modifier boxes/cylinders around the bolt holes (5 walls, 60% infill) and interior (2 walls, 8% gyroid).
3. Both files are sliced headlessly using Bambu Studio CLI.
4. A comparison table shows:
   | Metric | Baseline | Optimized | Savings |
   |---|---|---|---|
   | **Print Time** | 4h 12m | 2h 35m | **-38.5% (1h 37m faster)** |
   | **Filament Mass** | 185g | 114g | **-38.4% (71g saved)** |

---

### Use Case 3: "Build Me a Custom Desk Organizer or Keychain"

> **Goal:** Generate a clean, parametric everyday object right now.

#### 💬 Copy-Paste Prompt:
```text
Generate a multi-compartment desk organizer with:
- Left compartment: Oval pen holder (90mm x 70mm x 110mm tall)
- Right back: Notebook / phone slot (90mm x 25mm x 95mm tall)
- Front tray: Sticky note & paperclip holder with 8mm rounded corners
- Target machine: Bambu Lab P1S
Export the final model to artifacts/desk_organizer.stl and run a slicing check.
```

#### 💻 Direct CLI Command:
```bash
blender -b -P scripts/generators/generate_desk_organizer.py
```

---

### Use Case 4: "Capture a 3D Concept from Chrome and Send to IDE"

> **Goal:** Found something inspiring on a 3D repository or web page and want to immediately model it.

#### 🛠️ Workflow Steps:
1. Open your terminal in this repository and start the bridge:
   ```bash
   ./toggle_bridge.sh
   ```
2. In Google Chrome, open the **ImgPrompt 3D Engine** extension on the page.
3. Click **"Send 3D Blueprint to IDE"**.
4. The bridge receives the data, writes `blueprints/incoming_task.json` with all camera views, and triggers an AppleScript system notification on your Mac.
5. In Antigravity IDE, type:
   ```text
   Process the incoming blueprint task from blueprints/incoming_task.json and build the 3D model.
   ```

---

### Use Case 5: "Sculpt in Fusion 360 or OpenSCAD with Plain English"

> **Goal:** Live parametric CAD modeling without manually clicking hundreds of buttons.

#### 💬 Fusion 360 Prompt:
```text
I have Autodesk Fusion 360 open with fusion_http_server running on port 8080.
Please create a mounting bracket:
1. Base rectangle: 100mm x 50mm on the XZ plane.
2. Extrude by 8mm.
3. Add 4 screw holes of diameter 5mm spaced 10mm from each corner.
4. Fillet all outer vertical edges by 4mm.
```

#### 💬 OpenSCAD Prompt:
```text
Using the OpenSCAD workflow, create a parametric stackable parts tray with customizable length, width, height, and partition dividers. Render a preview image and the final STL to artifacts/tray.stl.
```

---

### Use Case 6: "Pre-Flight Safety Check: Will This Print Safely on P1S?"

> **Goal:** Run an automated audit on any 3D model to make sure it will not fail, waste plastic, or collide with the printer.

#### 💬 Copy-Paste Prompt:
```text
Run a complete quality assurance and printability audit on artifacts/my_part.stl using tools/model_qa:
1. Check watertightness and manifold geometry (no self-intersections or open holes).
2. Check Bambu Lab P1S build envelope (<= 250x250x250mm).
3. Check bed contact footprint area (>= 100mm²).
4. Detect un-supported steep overhangs (>45°).
5. Output a Go/No-Go report.
```

---

### Use Case 7: "Interactive Web Customizer: Tweak Sliders, 3D Preview & 1-Click P1S Slicing"

> **Goal:** Customize everyday parametric designs (organizers, vases, phone stands, boxes, keychains, jars, brackets) with a visual slider UI in your web browser, see live 3D changes in real-time, and get exact print time and filament usage from Bambu Studio.

#### 💬 Copy-Paste Prompt:
```text
Start the ParamaCraft Web Customizer studio on port 8766.
```

#### ⚙️ What Happens Under the Hood:
1. Launches the lightweight HTTP API server at `http://localhost:8766`.
2. Serves a rich Three.js WebGL 3D viewport rendered on top of a **Bambu Lab P1S 256×256 mm build plate**.
3. Dynamically builds slider/dropdown controls from OpenSCAD comments and build123d schemas.
4. Updates the 3D mesh in real-time as you drag sliders.
5. Slices headlessly in Bambu Studio in ~2 seconds to tell you exact print time and filament grams.
6. Exports 1-click Bambu Studio `.3mf` archives ready for printing!

---

## 4. 🛡️ The Quality Gates: How We Guarantee Zero Failed Prints

In our factory, no model goes to the printer without passing through **6 strict Quality Gates**:

```mermaid
graph LR
    G1["G1: Spec Check<br/>Schema Validated"] --> G2["G2: Dimensions<br/>Matches Blueprint"]
    G2 --> G3["G3: Topology<br/>100% Watertight"]
    G3 --> G4["G4: Printability<br/>Fits Bambu P1S Bed"]
    G4 --> G5["G5: Drawing Match<br/>SVG Fidelity"]
    G5 --> G6["G6: Silhouette<br/>Visual IoU Match"]
```

1. **Gate 1 (Spec Gate):** `build_spec.json` has all required fields, units, and tolerances.
2. **Gate 2 (Dimensional Gate):** The 3D model's bounding box and hole diameters match the numbers in the blueprint.
3. **Gate 3 (Topological Gate):** 
   - **Manifold Check:** The 3D mesh is a closed solid with no missing faces or holes (leak-proof balloon).
   - **No Self-Intersections:** Faces do not cross through each other illegally.
4. **Gate 4 (Printability Gate):**
   - Fits inside the **250 x 250 x 250 mm** safe design envelope of the Bambu Lab P1S.
   - Bed contact footprint $\ge 100 \text{ mm}^2$ (so the part sticks firmly and doesn't get knocked off).
   - Flags overhangs steeper than $45^\circ$ that require support.
5. **Gate 5 (Drawing Fidelity Gate):** Cross-sections generated from the 3D model align with the 2D blueprint.
6. **Gate 6 (Visual Match Gate):** Rendered camera views match the reference silhouette.

---

## 5. 🖨️ Bambu Lab P1S Target Rules & Constraints

Whenever creating or slicing models in this repository, always remember our machine's physical limits:

| Parameter | Constraint Value | Why It Matters |
|---|---|---|
| **3D Printer Model** | **Bambu Lab P1S** | High-speed CoreXY enclosed FDM printer |
| **Nozzle Diameter** | **0.4 mm** | Minimum wall line width is ~0.42 mm |
| **Max Build Plate Size** | **256 x 256 x 256 mm** | Absolute hard maximum physical boundary |
| **Safe Design Envelope** | **250 x 250 x 250 mm** | 3mm safety margin away from bed edges/purge line |
| **Min Bed Contact Footprint**| **$\ge 100 \text{ mm}^2$** | Prevents print from detaching from textured PEI plate |
| **Max Overhang Without Support**| **$45^\circ$** | Angles $>45^\circ$ need supports or $45^\circ$ chamfers |
| **Min Wall Thickness** | **1.2 mm (3 wall loops)** | Ensures watertight and mechanically stiff walls |
| **Default Machine Profile** | `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json` |

---

## 6. 🆘 Troubleshooting & Plain-English Error Decoder

### 1. "Non-Manifold Mesh Detected"
* **What it means:** Your 3D model is like a balloon with a hole or two bubbles sharing a zero-thickness wall.
* **How to fix it:** Run `scripts/inspect_mesh.py` or use Blender's 3D Print Toolbox `Make Manifold` / Remesh modifier.

### 2. "Build Envelope Exceeded (>250mm)"
* **What it means:** The model is too big to fit inside the Bambu Lab P1S build chamber!
* **How to fix it:** Use `scripts/utils/separate_model_parts.py` to split the part into interlocking sections with alignment pins or dovetail joints.

### 3. "Overhang Angle > 45° Detected"
* **What it means:** Plastic is being printed in mid-air and will droop like cooked spaghetti!
* **How to fix it:** Reorient the part to lay flat on the bed, add $45^\circ$ chamfers, or enable tree supports in Bambu Studio.

### 4. "BambuStudio CLI Not Found"
* **What it means:** The background slicer cannot find the BambuStudio app.
* **How to fix it:** Ensure BambuStudio is installed in `/Applications/BambuStudio.app` (macOS standard path).

### 5. "Fusion MCP Connection Refused"
* **What it means:** Fusion 360 is not running or the HTTP add-in script is paused.
* **How to fix it:** In Fusion 360, press `Shift + S`, select `fusion_http_server`, and click **Run**.

---

## 🏁 Summary: You are Ready to Build!

With `blender-core`, you have the most advanced, automated 3D design and manufacturing assistant at your fingertips. 

* Want to build from an image? Use **Engine 1**.
* Want to save print time and filament? Use **Engine 2**.
* Want to customize with code? Use **Engine 3**.
* Want to inspect and slice? Use **Engine 4 & 7**.

**Happy 3D Printing on your Bambu Lab P1S!** 🚀🎉
