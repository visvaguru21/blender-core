/**
 * ParamaCraft Studio Frontend Controller
 * Live Three.js 3D Viewport, Parametric Schema Binding, Debounced Generation,
 * Bambu Lab P1S 3MF Exporter & Slicer Bridge.
 */

// --- Global State ---
let scene, camera, renderer, controls;
let currentMesh = null;
let armorGroup = null;
let wireframeMaterial = null;
let solidMaterial = null;
let armorMaterial = null;
let isWireframe = false;
let isAutoRotating = false;
let isArmorVisible = true;

let templates = [];
let activeTemplate = null;
let activeParams = {};
let activeStlUrl = null;
let activeStepUrl = null;
let activeGenFilename = null;
let activeOptimized3mfUrl = null;

let debounceTimer = null;

// --- Initialization ---
document.addEventListener("DOMContentLoaded", () => {
  initThree();
  initEventListeners();
  loadTemplates();
});

// --- Three.js Viewport Setup ---
function initThree() {
  const container = document.getElementById("viewportContainer");
  const width = container.clientWidth;
  const height = container.clientHeight;

  // Scene
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0a0d14);

  // Camera
  camera = new THREE.PerspectiveCamera(45, width / height, 1, 2000);
  camera.position.set(180, -220, 160);
  camera.up.set(0, 0, 1);

  // Renderer
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(width, height);
  renderer.setPixelRatio(window.devicePixelRatio || 1);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.appendChild(renderer.domElement);

  // Orbit Controls
  controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.05;
  controls.target.set(0, 0, 20);
  controls.maxPolarAngle = Math.PI / 2 + 0.1; // Don't flip below bed

  // Lighting
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.4);
  scene.add(ambientLight);

  const keyLight = new THREE.DirectionalLight(0xffffff, 0.8);
  keyLight.position.set(200, 200, 300);
  keyLight.castShadow = true;
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0x00ae42, 0.3);
  fillLight.position.set(-200, -200, 150);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0x06b6d4, 0.4);
  rimLight.position.set(0, 250, -100);
  scene.add(rimLight);

  // Bambu Lab P1S 256x256 Build Plate
  buildBambuBed();

  // Materials
  solidMaterial = new THREE.MeshStandardMaterial({
    color: 0x00ae42, // Bambu Emerald Green
    roughness: 0.35,
    metalness: 0.1,
  });

  wireframeMaterial = new THREE.MeshBasicMaterial({
    color: 0x06b6d4,
    wireframe: true,
  });

  // Handle Window Resize
  window.addEventListener("resize", onWindowResize);

  // Animation Loop
  animate();
}

function buildBambuBed() {
  const bedSize = 256; // Bambu Lab P1S bed size in mm

  // Bed Surface Plate
  const plateGeo = new THREE.PlaneGeometry(bedSize, bedSize);
  const plateMat = new THREE.MeshStandardMaterial({
    color: 0x151c28,
    roughness: 0.8,
    metalness: 0.2,
  });
  const plate = new THREE.Mesh(plateGeo, plateMat);
  plate.receiveShadow = true;
  scene.add(plate);

  // 10mm Grid Helper
  const grid = new THREE.GridHelper(bedSize, 25.6, 0x00ae42, 0x243247);
  grid.rotation.x = Math.PI / 2;
  grid.position.z = 0.1;
  scene.add(grid);

  // Bed Outer Border
  const borderGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(bedSize, bedSize, 2));
  const borderMat = new THREE.LineBasicMaterial({ color: 0x00ae42, linewidth: 2 });
  const border = new THREE.LineSegments(borderGeo, borderMat);
  border.position.z = -1;
  scene.add(border);
}

function onWindowResize() {
  const container = document.getElementById("viewportContainer");
  if (!container || !camera || !renderer) return;
  const width = container.clientWidth;
  const height = container.clientHeight;
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height);
}

function animate() {
  requestAnimationFrame(animate);
  if (isAutoRotating && currentMesh) {
    currentMesh.rotation.z += 0.008;
  }
  controls.update();
  renderer.render(scene, camera);
}

// --- API & State Handling ---

async function loadTemplates() {
  try {
    const res = await fetch("/api/templates");
    const data = await res.json();
    templates = data.templates || [];

    const select = document.getElementById("templateSelect");
    select.textContent = "";

    // Group by category
    const categories = {};
    templates.forEach((t) => {
      const cat = t.category || "General";
      if (!categories[cat]) categories[cat] = [];
      categories[cat].push(t);
    });

    for (const [cat, tmpls] of Object.entries(categories)) {
      const group = document.createElement("optgroup");
      group.label = cat;
      tmpls.forEach((t) => {
        const opt = document.createElement("option");
        opt.value = t.id;
        opt.textContent = t.name;
        group.appendChild(opt);
      });
      select.appendChild(group);
    }

    if (templates.length > 0) {
      selectTemplate(templates[0].id);
    }
  } catch (err) {
    showToast("Failed to load template catalog: " + err.message);
  }
}

// --- Built-in Quick Sizing Presets ---
const TEMPLATE_PRESETS = {
  gridfinity_bin: [
    { label: "1x1 Standard", params: { grid_x: 1, grid_y: 1, grid_z: 3, compartments_x: 1, compartments_y: 1 } },
    { label: "2x1 Double", params: { grid_x: 2, grid_y: 1, grid_z: 3, compartments_x: 2, compartments_y: 1 } },
    { label: "3x2 Deep Bin", params: { grid_x: 3, grid_y: 2, grid_z: 6, compartments_x: 3, compartments_y: 2 } },
  ],
  rugged_box: [
    { label: "Compact Pocket", params: { inner_length: 60, inner_width: 40, base_depth: 20, dividers_x: 1, dividers_y: 1 } },
    { label: "Medium Toolbox", params: { inner_length: 110, inner_width: 70, base_depth: 35, dividers_x: 2, dividers_y: 1 } },
    { label: "4-Bay Tackle Box", params: { inner_length: 140, inner_width: 80, base_depth: 30, dividers_x: 2, dividers_y: 2 } },
  ],
  hex_bit_holder: [
    { label: "Pocket 12-Bit", params: { rows: 2, cols: 6, tilt_angle: 15 } },
    { label: "Workshop 24-Bit", params: { rows: 3, cols: 8, tilt_angle: 20 } },
    { label: "Flat 16-Bit Tray", params: { rows: 2, cols: 8, tilt_angle: 0 } },
  ],
  caliper_stand: [
    { label: "Standard 150mm", params: { beam_width: 17.5, beam_thickness: 4.2, slot_depth: 40, lean_angle: 12 } },
    { label: "Heavy 200mm", params: { beam_width: 20.0, beam_thickness: 5.0, slot_depth: 50, lean_angle: 15 } },
  ],
  measuring_scoop: [
    { label: "1 Tsp (5ml)", params: { scoop_volume_ml: 5, handle_length: 50, bowl_shape: "hemisphere" } },
    { label: "1 Tbsp (15ml)", params: { scoop_volume_ml: 15, handle_length: 65, bowl_shape: "hemisphere" } },
    { label: "1/4 Cup (60ml)", params: { scoop_volume_ml: 60, handle_length: 85, bowl_shape: "cylinder" } },
  ],
  sd_card_case: [
    { label: "Photographer (4 SD + 4 MSD)", params: { sd_slots: 4, micro_sd_slots: 4, case_thickness: 7.0 } },
    { label: "Drone Pilot (2 SD + 8 MSD)", params: { sd_slots: 2, micro_sd_slots: 8, case_thickness: 6.5 } },
  ],
  wire_duct: [
    { label: "Short (80mm)", params: { duct_length: 80, duct_width: 25, duct_height: 20 } },
    { label: "Standard (150mm)", params: { duct_length: 150, duct_width: 35, duct_height: 30 } },
  ],
  desk_organizer: [
    { label: "Dual Compartment", params: { compartments_x: 2, compartments_y: 1, height: 30 } },
    { label: "Quad Tray", params: { compartments_x: 2, compartments_y: 2, height: 40 } },
    { label: "Six-Bay Caddy", params: { compartments_x: 3, compartments_y: 2, height: 45 } },
  ],
  battery_dispenser: [
    { label: "AA (8x)", params: { battery_type: "AA", rows: 2, cols: 4 } },
    { label: "AAA (12x)", params: { battery_type: "AAA", rows: 3, cols: 4 } },
    { label: "18650 (4x)", params: { battery_type: "18650", rows: 1, cols: 4 } },
  ],
  spur_gear: [
    { label: "20T Drive", params: { teeth_count: 20, module_pitch: 1.5, gear_thickness: 8.0, bore_diameter: 5.0 } },
    { label: "36T Large", params: { teeth_count: 36, module_pitch: 1.5, gear_thickness: 10.0, bore_diameter: 8.0 } },
  ],
};

function selectTemplate(templateId) {
  const tmpl = templates.find((t) => t.id === templateId);
  if (!tmpl) return;

  activeTemplate = tmpl;
  document.getElementById("templateSelect").value = tmpl.id;
  document.getElementById("templateTitle").textContent = tmpl.name;
  document.getElementById("templateDesc").textContent = tmpl.description || "";
  document.getElementById("engineTag").textContent = tmpl.engine;

  // Initialize parameters to default values
  activeParams = {};
  (tmpl.parameters || []).forEach((p) => {
    activeParams[p.name] = p.default;
  });

  renderPresets(tmpl.id);
  renderParametersForm(tmpl);
  resetSlicerDisplay();
  generateModel();
}

function renderPresets(templateId) {
  const container = document.getElementById("presetsBar");
  const list = document.getElementById("presetsList");
  list.textContent = "";

  const presets = TEMPLATE_PRESETS[templateId];
  if (!presets || presets.length === 0) {
    container.classList.add("hidden");
    return;
  }

  container.classList.remove("hidden");
  presets.forEach((p) => {
    const chip = document.createElement("button");
    chip.className = "preset-chip";
    chip.textContent = p.label;
    chip.addEventListener("click", () => {
      // Highlight active preset chip
      document.querySelectorAll(".preset-chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");

      // Apply preset values
      Object.assign(activeParams, p.params);
      renderParametersForm(activeTemplate);
      generateModel();
      showToast(`Applied preset: ${p.label}`);
    });
    list.appendChild(chip);
  });
}

function renderParametersForm(template) {
  const container = document.getElementById("parameterContainer");
  container.textContent = "";

  const sections = {};
  const sectionList = template.sections && template.sections.length > 0 ? template.sections : ["Parameters"];

  sectionList.forEach((s) => {
    sections[s] = [];
  });

  (template.parameters || []).forEach((p) => {
    const sec = p.section || "Parameters";
    if (!sections[sec]) sections[sec] = [];
    sections[sec].push(p);
  });

  for (const [sectionName, params] of Object.entries(sections)) {
    if (params.length === 0) continue;

    const secEl = document.createElement("div");
    secEl.className = "param-section";
    secEl.dataset.sectionName = sectionName;

    // Collapsible Header
    const headerEl = document.createElement("div");
    headerEl.className = "param-section-header";

    const titleWrap = document.createElement("div");
    titleWrap.className = "section-title-wrap";

    const chevron = document.createElement("span");
    chevron.className = "section-chevron";
    chevron.textContent = "▼";

    const titleEl = document.createElement("h4");
    titleEl.className = "section-title";
    titleEl.textContent = sectionName;

    titleWrap.appendChild(chevron);
    titleWrap.appendChild(titleEl);

    const countBadge = document.createElement("span");
    countBadge.className = "section-count-badge";
    countBadge.textContent = `${params.length} params`;

    headerEl.appendChild(titleWrap);
    headerEl.appendChild(countBadge);

    // Toggle collapse on click
    headerEl.addEventListener("click", () => {
      secEl.classList.toggle("collapsed");
    });

    secEl.appendChild(headerEl);

    // Controls Body
    const bodyEl = document.createElement("div");
    bodyEl.className = "param-controls-body";

    params.forEach((param) => {
      const groupEl = document.createElement("div");
      groupEl.className = "param-control-group";
      groupEl.dataset.paramName = param.name.toLowerCase();

      const labelRow = document.createElement("div");
      labelRow.className = "param-label-row";

      const label = document.createElement("span");
      label.className = "param-label";
      label.textContent = formatParamName(param.name);

      const valBadge = document.createElement("span");
      valBadge.className = "param-badge";
      valBadge.id = `badge_${param.name}`;
      valBadge.textContent = `${activeParams[param.name]} ${param.unit || ""}`;

      labelRow.appendChild(label);
      labelRow.appendChild(valBadge);
      groupEl.appendChild(labelRow);

      // Input Element based on type
      if (param.type === "slider") {
        const sliderWrap = document.createElement("div");
        sliderWrap.className = "slider-wrapper";

        const slider = document.createElement("input");
        slider.type = "range";
        slider.className = "styled-slider";
        slider.min = param.min_value !== null ? param.min_value : 1;
        slider.max = param.max_value !== null ? param.max_value : 100;
        slider.step = param.step !== null ? param.step : 1;
        slider.value = activeParams[param.name];

        const numInput = document.createElement("input");
        numInput.type = "number";
        numInput.className = "styled-input-num";
        numInput.min = slider.min;
        numInput.max = slider.max;
        numInput.step = slider.step;
        numInput.value = slider.value;

        // Sync slider & num input
        slider.addEventListener("input", (e) => {
          const val = parseFloat(e.target.value);
          numInput.value = val;
          onParamChanged(param.name, val, param.unit);
        });

        numInput.addEventListener("change", (e) => {
          const val = parseFloat(e.target.value);
          slider.value = val;
          onParamChanged(param.name, val, param.unit);
        });

        sliderWrap.appendChild(slider);
        sliderWrap.appendChild(numInput);
        groupEl.appendChild(sliderWrap);

      } else if (param.type === "boolean") {
        const switchWrap = document.createElement("label");
        switchWrap.className = "switch-wrapper";

        const chk = document.createElement("input");
        chk.type = "checkbox";
        chk.className = "styled-checkbox";
        chk.checked = !!activeParams[param.name];

        chk.addEventListener("change", (e) => {
          onParamChanged(param.name, e.target.checked);
        });

        const span = document.createElement("span");
        span.textContent = param.description || "Enable feature";
        span.className = "param-desc";

        switchWrap.appendChild(chk);
        switchWrap.appendChild(span);
        groupEl.appendChild(switchWrap);

      } else if (param.type === "choice" && param.choices) {
        const select = document.createElement("select");
        select.className = "styled-select";

        param.choices.forEach((c) => {
          const opt = document.createElement("option");
          opt.value = typeof c === "object" ? c.value : c;
          opt.textContent = typeof c === "object" ? c.label : c;
          if (opt.value === activeParams[param.name]) opt.selected = true;
          select.appendChild(opt);
        });

        select.addEventListener("change", (e) => {
          onParamChanged(param.name, e.target.value);
        });

        groupEl.appendChild(select);

      } else {
        // String / generic text input
        const textInput = document.createElement("input");
        textInput.type = "text";
        textInput.className = "styled-input";
        textInput.value = activeParams[param.name] || "";

        textInput.addEventListener("input", (e) => {
          onParamChanged(param.name, e.target.value);
        });

        groupEl.appendChild(textInput);
      }

      bodyEl.appendChild(groupEl);
    });

    secEl.appendChild(bodyEl);
    container.appendChild(secEl);
  }

  // If search filter is active, re-apply
  const searchVal = document.getElementById("paramSearchInput").value;
  if (searchVal) filterParameters(searchVal);
}

function filterParameters(query) {
  const q = query.toLowerCase().trim();
  const sections = document.querySelectorAll(".param-section");
  const clearBtn = document.getElementById("btnClearSearch");

  if (q.length > 0) {
    clearBtn.classList.remove("hidden");
  } else {
    clearBtn.classList.add("hidden");
  }

  sections.forEach((sec) => {
    const groups = sec.querySelectorAll(".param-control-group");
    let visibleCount = 0;

    groups.forEach((g) => {
      const name = g.dataset.paramName || "";
      if (name.includes(q) || q === "") {
        g.style.display = "";
        visibleCount++;
      } else {
        g.style.display = "none";
      }
    });

    if (visibleCount > 0) {
      sec.style.display = "";
      sec.classList.remove("collapsed");
    } else {
      sec.style.display = "none";
    }
  });
}

function formatParamName(str) {
  return str
    .replace(/_/g, " ")
    .replace(/([A-Z])/g, " $1")
    .replace(/^./, (s) => s.toUpperCase());
}

function onParamChanged(name, value, unit = "") {
  activeParams[name] = value;
  const badge = document.getElementById(`badge_${name}`);
  if (badge) {
    badge.textContent = `${value} ${unit}`;
  }

  // Debounced model generation
  if (debounceTimer) clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    generateModel();
  }, 350);
}

// --- Live Generation & 3D Render ---

async function generateModel() {
  if (!activeTemplate) return;

  const loader = document.getElementById("loadingOverlay");
  loader.classList.remove("hidden");
  document.getElementById("loaderMessage").textContent = "Generating 3D Geometry...";

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        template_id: activeTemplate.id,
        parameters: activeParams,
      }),
    });

    const result = await res.json();
    if (!result.success) {
      showToast("Generation failed: " + (result.errors || []).join(", "));
      loader.classList.add("hidden");
      return;
    }

    activeStlUrl = result.stl_url;
    activeStepUrl = result.step_url || null;
    activeGenFilename = result.stl_url.split("/").pop();

    // Update HUD & QA Metrics
    updateMetricsDisplay(result);

    // Load STL mesh into Three.js scene
    loadSTLToScene(result.stl_url);

    // Enable export buttons
    document.getElementById("btnExport3MF").disabled = false;
    document.getElementById("btnExportSTL").disabled = false;
    document.getElementById("btnExportSTEP").disabled = !activeStepUrl;

  } catch (err) {
    showToast("Error generating model: " + err.message);
  } finally {
    loader.classList.add("hidden");
  }
}

function loadSTLToScene(stlUrl) {
  const loader = new THREE.STLLoader();
  loader.load(
    stlUrl,
    (geometry) => {
      if (currentMesh) {
        scene.remove(currentMesh);
        currentMesh.geometry.dispose();
      }

      // Clear any prior armor overlay
      if (armorGroup) {
        while (armorGroup.children.length > 0) {
          const obj = armorGroup.children[0];
          armorGroup.remove(obj);
          if (obj.geometry) obj.geometry.dispose();
        }
      }

      geometry.computeVertexNormals();
      geometry.computeBoundingBox();
      const bbox = geometry.boundingBox;
      const center = new THREE.Vector3();
      bbox.getCenter(center);

      // Store centering offset so modifier volumes align with zero error!
      window.activeModelCenteringOffset = {
        x: -center.x,
        y: -center.y,
        z: -bbox.min.z,
      };

      // Position bottom of model on bed at z = 0
      geometry.translate(-center.x, -center.y, -bbox.min.z);

      currentMesh = new THREE.Mesh(geometry, isWireframe ? wireframeMaterial : solidMaterial);
      currentMesh.castShadow = true;
      currentMesh.receiveShadow = true;
      scene.add(currentMesh);
    },
    undefined,
    (err) => {
      showToast("Failed to render 3D STL: " + err.message);
    }
  );
}

function updateMetricsDisplay(result) {
  const dims = result.dimensions_mm || { x: 0, y: 0, z: 0 };
  const dimStr = `${dims.x.toFixed(1)} × ${dims.y.toFixed(1)} × ${dims.z.toFixed(1)} mm`;

  document.getElementById("hudDimVal").textContent = dimStr;
  document.getElementById("metricVolume").textContent = `${result.volume_cm3.toFixed(1)} cm³`;
  document.getElementById("metricTriangles").textContent = result.triangle_count.toLocaleString();
  document.getElementById("metricGenTime").textContent = `${result.generation_time_ms} ms`;

  const wtEl = document.getElementById("metricWatertight");
  if (result.is_watertight) {
    wtEl.textContent = "Verified Manifold";
    wtEl.className = "m-val pass";
  } else {
    wtEl.textContent = "Non-Manifold";
    wtEl.className = "m-val fail";
  }

  const bedFitVal = document.getElementById("hudBedFitVal");
  const bedFitIndicator = document.querySelector("#hudBedFit .status-indicator");
  if (result.fits_bambu_p1s) {
    bedFitVal.textContent = "Fits Bambu P1S Bed";
    bedFitIndicator.className = "status-indicator pass";
  } else {
    bedFitVal.textContent = "Exceeds P1S Envelope!";
    bedFitIndicator.className = "status-indicator fail";
  }
}

// --- Headless Bambu Slicer Bridge ---

async function runBambuSlicer() {
  if (!activeGenFilename) {
    showToast("Please generate a model first.");
    return;
  }

  const btn = document.getElementById("btnRunSlicer");
  btn.textContent = "Slicing on P1S...";
  btn.disabled = true;

  try {
    const res = await fetch("/api/slice", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stl_filename: activeGenFilename }),
    });

    const data = await res.json();
    const metrics = data.slicer_metrics;

    if (metrics) {
      document.getElementById("slicePrintTime").textContent = metrics.print_time_str || "--";
      document.getElementById("sliceFilament").textContent = `${metrics.filament_weight_g || 0}g (${metrics.filament_used_m || 0}m)`;
      document.getElementById("sliceLayers").textContent = metrics.layer_count || "--";
      document.getElementById("sliceCost").textContent = `$${(metrics.estimated_cost_usd || 0).toFixed(2)}`;

      const warnBox = document.getElementById("slicerWarningBox");
      if (metrics.warnings && metrics.warnings.length > 0) {
        warnBox.textContent = metrics.warnings.join(" • ");
        warnBox.classList.remove("hidden");
      } else {
        warnBox.classList.add("hidden");
      }
      showToast("Slicing verified successfully!");
    }
  } catch (err) {
    showToast("Slicing error: " + err.message);
  } finally {
    btn.textContent = "Slice Model";
    btn.disabled = false;
  }
}

function resetSlicerDisplay() {
  document.getElementById("slicePrintTime").textContent = "--";
  document.getElementById("sliceFilament").textContent = "--";
  document.getElementById("sliceLayers").textContent = "--";
  document.getElementById("sliceCost").textContent = "--";
  document.getElementById("slicerWarningBox").classList.add("hidden");
}

// --- Manufacturing Exports ---

async function exportBambu3MF() {
  if (!activeGenFilename) return;

  const btn = document.getElementById("btnExport3MF");
  btn.disabled = true;

  try {
    const res = await fetch("/api/export/3mf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        stl_filename: activeGenFilename,
        object_name: activeTemplate ? activeTemplate.id : "paramacraft_part",
        layer_height: 0.20,
        infill_density: "15%",
        wall_loops: 3,
      }),
    });

    const data = await res.json();
    if (data.success && data.three_mf_url) {
      triggerDownload(data.three_mf_url, data.filename);
      showToast("Bambu Studio 3MF Project downloaded!");
    } else {
      showToast("3MF export failed: " + (data.error || "Unknown"));
    }
  } catch (err) {
    showToast("Export error: " + err.message);
  } finally {
    btn.disabled = false;
  }
}

function exportSTL() {
  if (activeStlUrl) {
    triggerDownload(activeStlUrl, `${activeTemplate.id}.stl`);
  }
}

function exportSTEP() {
  if (activeStepUrl) {
    triggerDownload(activeStepUrl, `${activeTemplate.id}.step`);
  }
}

function triggerDownload(url, filename) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || "model";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

// --- Editor Mode (/edit) ---

async function loadTemplateIntoEditor(templateId) {
  try {
    const res = await fetch(`/api/templates/${templateId}`);
    const data = await res.json();

    document.getElementById("editTmplId").value = data.id || "";
    document.getElementById("editTmplName").value = data.name || "";
    document.getElementById("editTmplEngine").value = data.engine || "openscad";
    document.getElementById("editTmplCategory").value = data.category || "Custom";
    document.getElementById("editTmplDesc").value = data.description || "";
    document.getElementById("codeEditorArea").value = data.code || "";
    document.getElementById("editorFilenameTab").textContent = data.filename || "script";
  } catch (err) {
    showToast("Failed to load template into editor: " + err.message);
  }
}

async function saveTemplateFromEditor() {
  const id = document.getElementById("editTmplId").value.trim();
  const name = document.getElementById("editTmplName").value.trim();
  const engine = document.getElementById("editTmplEngine").value;
  const category = document.getElementById("editTmplCategory").value.trim();
  const desc = document.getElementById("editTmplDesc").value.trim();
  const code = document.getElementById("codeEditorArea").value;

  if (!id || !name || !code) {
    showToast("Please provide Template ID, Name, and Code.");
    return;
  }

  try {
    const res = await fetch("/api/templates/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id,
        name,
        engine,
        category,
        description: desc,
        code,
      }),
    });

    const data = await res.json();
    if (data.success) {
      showToast(`Template '${name}' saved to catalog!`);
      await loadTemplates();
      selectTemplate(id);
      switchMode("customizer");
    } else {
      showToast("Save failed: " + (data.error || "Unknown"));
    }
  } catch (err) {
    showToast("Error saving template: " + err.message);
  }
}

// --- UI Event Handlers ---

function initEventListeners() {
  // Template Select Dropdown
  document.getElementById("templateSelect").addEventListener("change", (e) => {
    selectTemplate(e.target.value);
  });

  // Mode Switching
  document.getElementById("btnCustomizerMode").addEventListener("click", () => {
    switchMode("customizer");
  });

  document.getElementById("btnEditorMode").addEventListener("click", () => {
    switchMode("editor");
  });

  // Parameter Search & Filter
  const searchInput = document.getElementById("paramSearchInput");
  const clearSearchBtn = document.getElementById("btnClearSearch");

  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      filterParameters(e.target.value);
    });
  }

  if (clearSearchBtn) {
    clearSearchBtn.addEventListener("click", () => {
      searchInput.value = "";
      filterParameters("");
    });
  }

  // Parameter Actions
  document.getElementById("btnResetParams").addEventListener("click", () => {
    if (activeTemplate) {
      selectTemplate(activeTemplate.id);
      showToast("Reset all parameters to defaults");
    }
  });

  document.getElementById("btnCopyConfig").addEventListener("click", () => {
    const jsonStr = JSON.stringify(activeParams, null, 2);
    navigator.clipboard.writeText(jsonStr).then(() => {
      showToast("📋 Copied parameters JSON to clipboard!");
    }).catch(() => {
      prompt("Copy parameters JSON:", jsonStr);
    });
  });

  document.getElementById("btnImportConfig").addEventListener("click", () => {
    const input = prompt("Paste parameters JSON object:");
    if (!input) return;
    try {
      const parsed = JSON.parse(input);
      if (typeof parsed === "object" && parsed !== null) {
        Object.assign(activeParams, parsed);
        renderParametersForm(activeTemplate);
        generateModel();
        showToast("📥 Parameters JSON imported successfully!");
      } else {
        showToast("Invalid JSON object");
      }
    } catch (err) {
      showToast("JSON Parse Error: " + err.message);
    }
  });

  document.getElementById("btnGenerateModel").addEventListener("click", () => {
    generateModel();
  });

  // Viewport Controls
  document.getElementById("btnToggleWireframe").addEventListener("click", function () {
    isWireframe = !isWireframe;
    this.classList.toggle("active", isWireframe);
    if (currentMesh) {
      currentMesh.material = isWireframe ? wireframeMaterial : solidMaterial;
    }
  });

  document.getElementById("btnToggleAutoRotate").addEventListener("click", function () {
    isAutoRotating = !isAutoRotating;
    this.classList.toggle("active", isAutoRotating);
  });

  document.getElementById("btnResetCamera").addEventListener("click", () => {
    camera.position.set(180, -220, 160);
    controls.target.set(0, 0, 20);
  });

  // Slicer & Exports
  document.getElementById("btnRunSlicer").addEventListener("click", runBambuSlicer);
  document.getElementById("btnExport3MF").addEventListener("click", exportBambu3MF);
  document.getElementById("btnExportSTL").addEventListener("click", exportSTL);
  document.getElementById("btnExportSTEP").addEventListener("click", exportSTEP);

  // Editor Actions
  document.getElementById("btnSaveTemplate").addEventListener("click", saveTemplateFromEditor);
  document.getElementById("btnTestRender").addEventListener("click", () => {
    saveTemplateFromEditor();
  });
}

function switchMode(mode) {
  const custView = document.getElementById("customizerView");
  const editView = document.getElementById("editorView");
  const btnCust = document.getElementById("btnCustomizerMode");
  const btnEdit = document.getElementById("btnEditorMode");

  if (mode === "customizer") {
    custView.classList.add("active");
    editView.classList.remove("active");
    btnCust.classList.add("active");
    btnEdit.classList.remove("active");
    onWindowResize();
  } else {
    custView.classList.remove("active");
    editView.classList.add("active");
    btnCust.classList.remove("active");
    btnEdit.classList.add("active");
    if (activeTemplate) {
      loadTemplateIntoEditor(activeTemplate.id);
    }
  }
}

function showToast(msg) {
  const toast = document.getElementById("toastNotification");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  setTimeout(() => {
    toast.classList.add("hidden");
  }, 3500);
}
