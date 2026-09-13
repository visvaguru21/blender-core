# MCP Agent Slicer Prompts

> **Out of scope:** These slicer prompts describe an experimental legacy path and
> are not supported product behavior. See [Supported Scope](SCOPE.md).

You can provide these system prompts (or user instructions) to an MCP-based AI agent to leverage the `bambu_ai_slicer.py` script effectively for the different use cases.

## 1. Automated Print Optimization (A/B Testing)
Use this prompt when you want the agent to find the best compromise between print time, strength, and material cost.

**Prompt Template:**
> "You are an expert 3D printing optimization agent. I have an STL file located at `[PATH_TO_STL]`. I need you to find the most efficient slicing configuration. 
> 
> Please use the `bambu_ai_slicer.py` tool to slice this model using three different configurations: 
> 1. Standard (0.2mm layer height, 15% grid infill)
> 2. Fast & Weak (0.28mm layer height, 5% lightning infill)
> 3. Strong (0.16mm layer height, 40% gyroid infill, 4 walls)
> 
> Provide a comparative table showing Print Time, Filament Used (in grams), and Max Speed for each configuration. Finally, recommend the best configuration if my priority is `[GOAL: e.g., minimizing print time while maintaining structural integrity]`."

---

## 2. Pre-Print Safety & Quality Assurance
Use this prompt before sending a complex or long print to the printer.

**Prompt Template:**
> "I am about to print `[PATH_TO_STL]`. Before I send this to my printer, I need a comprehensive safety and quality analysis. 
> 
> Execute `bambu_ai_slicer.py` on this file and thoroughly review the JSON output. 
> 1. Check the `diagnostics` section for any warnings related to overhangs or excessive travel speeds. 
> 2. Determine if the print time and filament usage seem abnormally high for a model of this size. 
> 3. If the maximum speed exceeds `[THRESHOLD: e.g., 250 mm/s]`, flag it as a potential risk for ghosting or layer shifting. 
> 
> Output a 'Go/No-Go' recommendation with your technical reasoning."

---

## 3. Iterative Design Assistant (Blender Integration)
Use this prompt while you are actively modifying a 3D model in Blender to get instant feedback on your design's printability.

**Prompt Template:**
> "I just made structural changes to the model I am designing in Blender. I have exported the current iteration to `[PATH_TO_STL]`. 
> 
> Please run a quick headless slice using `bambu_ai_slicer.py`. I don't need a deep analysis—just give me a rapid summary:
> - What is the new estimated print time?
> - How much filament does it use?
> - Did my design changes introduce any severe overhangs or new warnings?
> 
> Compare this to the previous iteration (`[X hours, Y grams]`) and tell me if my design is becoming more or less efficient to print."

---

## 4. Bulk Slicing for Print Farms
Use this prompt when managing multiple files that need to be processed automatically.

**Prompt Template:**
> "You are managing a print farm queue. I have a directory containing multiple STL files at `[PATH_TO_DIRECTORY]`. 
> 
> Please automate the slicing process for every `.stl` file in this folder using `bambu_ai_slicer.py`. For each file, capture the Print Time (in hours and minutes) and Filament Used (in grams). 
> 
> Do not output the raw JSON. Instead, compile all the data into a markdown table with columns: 'Filename', 'Time', 'Filament (g)', and 'Any Warnings'. Sum up the total time and total filament required for the entire batch at the bottom."

---

## 5. Automated Quoting & Cost Estimation
Use this prompt when a client requests a quote for a custom 3D model.

**Prompt Template:**
> "A client has requested a quote to print `[PATH_TO_STL]`. 
> 
> Run `bambu_ai_slicer.py` on the file to extract the print time and filament weight. 
> Calculate the total quote using the following formula:
> - Material Cost: `$0.025` per gram of filament.
> - Machine Time Cost: `$1.50` per hour of print time.
> - Setup Fee: `$5.00` flat rate.
> 
> Generate a professional, client-facing invoice breakdown showing the estimated print time, material usage, itemized costs, and the final total price. Do not show the client the raw speed diagnostics or JSON data."

---

## 6. Parametric Model Customization (OpenSCAD)
Use this prompt when the user provides OpenSCAD code from MakerWorld and wants to customize it with natural language.

**Prompt Template:**
> "I have this OpenSCAD template code from MakerWorld:
> ```
> [PASTE .SCAD CODE HERE]
> ```
> 
> I want to customize it: `[NATURAL LANGUAGE REQUEST, e.g., "Make the box 100mm wide with 'VISVA' engraved, no lid"]`.
> 
> Use the `openscad_workflow.py` pipeline to:
> 1. Parse the template and extract all customizable parameters.
> 2. Map my request to specific parameter values using the AI bridge.
> 3. Validate the values against the parameter constraints.
> 4. Render the customized model to STL using OpenSCAD CLI.
> 5. Slice it for my Bambu Lab P1S using `bambu_ai_slicer.py`.
> 
> Show me the parameter changes you made, the render result, and the slicing analysis."

---

## 7. Template Library Browse & Customize
Use this prompt to explore available templates and pick one to customize.

**Prompt Template:**
> "Show me all available OpenSCAD templates in the library. I want to make a `[DESCRIPTION, e.g., "desk organizer for 6 cables with screw mounting"]`.
> 
> Which template fits best? List all templates with their parameters so I can choose.
> 
> Once I pick a template, customize it with `[PARAMETERS]` and prepare it for printing on my Bambu Lab P1S.
> Use `template_manager.py` to list templates and `openscad_workflow.py` for the full pipeline."

---

## 8. Parametric A/B Variations
Use this prompt to generate and compare multiple parameter variations of the same template.

**Prompt Template:**
> "Using the OpenSCAD template at `[PATH_TO_SCAD or TEMPLATE_NAME]`, generate `[N]` variations:
> 1. `[Variation 1 description, e.g., "Small: 50mm width"]`
> 2. `[Variation 2 description, e.g., "Medium: 100mm width"]`
> 3. `[Variation 3 description, e.g., "Large: 150mm width"]`
> 
> Render all variations to STL and slice each one. Present a comparison table with columns: Variation Name, Key Parameters, File Size, Print Time, Filament Used, and Warnings.
> 
> Use `openscad_workflow.py` render_variations() for batch rendering."
