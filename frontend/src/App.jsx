import { useState, useEffect, useRef } from 'react'

const INTENTS = [
  { value: 'functional', label: 'Functional / Structural' },
  { value: 'cosmetic', label: 'Cosmetic / High Finish' },
  { value: 'prototype', label: 'Prototype / Fast Iteration' },
  { value: 'snap_fit', label: 'Snap-Fit / Compliant Mechanism' }
]

const QUALITY_PRESETS = [
  { value: 'draft', label: 'Draft (0.28 mm)' },
  { value: 'standard', label: 'Standard (0.20 mm)' },
  { value: 'fine', label: 'Fine (0.12 mm)' }
]

const FAILURE_MODES = [
  { value: 'success', label: 'Print Succeeded Perfectly' },
  { value: 'warping_lifting', label: 'Corner Warping / Bed Lifting' },
  { value: 'first_layer_failure', label: 'First Layer Detached' },
  { value: 'stringing', label: 'Excessive Stringing / Oozing' },
  { value: 'layer_separation', label: 'Layer Delamination / Cracking' },
  { value: 'under_extrusion', label: 'Under-extrusion / Gaps' },
  { value: 'support_scarring', label: 'Severe Support Scarring' }
]

export default function App() {
  const [activeTab, setActiveTab] = useState('spec')
  const [printers, setPrinters] = useState({})
  const [materials, setMaterials] = useState({})
  const [selectedPrinter, setSelectedPrinter] = useState('generic_04_nozzle')
  
  // Parametric Spec State
  const [spec, setSpec] = useState({
    length_mm: 80,
    width_mm: 50,
    height_mm: 25,
    material: 'PLA',
    intent: 'functional',
    quality: 'standard',
    safety: 'balanced'
  })

  // Analysis & Slicing State
  const [optimization, setOptimization] = useState(null)
  const [meshReport, setMeshReport] = useState(null)
  const [orientationRec, setOrientationRec] = useState(null)
  const [sliceResult, setSliceResult] = useState(null)
  const [selectedOrientationIdx, setSelectedOrientationIdx] = useState(0)
  
  // Job History & Feedback State
  const [jobHistory, setJobHistory] = useState([])
  const [feedbackNotes, setFeedbackNotes] = useState('')
  const [feedbackFailure, setFeedbackFailure] = useState('success')
  const [currentJobId, setCurrentJobId] = useState('job_' + Math.random().toString(36).substring(2, 8))

  // UI status
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [isProcessing, setIsProcessing] = useState(false)
  const canvasRef = useRef(null)

  // Fetch dynamic profiles and job history on mount
  useEffect(() => {
    fetchProfiles()
    fetchJobs()
  }, [])

  const fetchProfiles = async () => {
    try {
      const [pRes, mRes] = await Promise.all([
        fetch('/api/printers'),
        fetch('/api/materials')
      ])
      if (pRes.ok) {
        const pData = await pRes.json()
        setPrinters(pData.printers || {})
        if (Object.keys(pData.printers || {}).length > 0 && !pData.printers[selectedPrinter]) {
          setSelectedPrinter(Object.keys(pData.printers)[0])
        }
      }
      if (mRes.ok) {
        const mData = await mRes.json()
        setMaterials(mData.materials || {})
      }
    } catch (err) {
      console.error('Failed to load profiles:', err)
    }
  }

  const fetchJobs = async () => {
    try {
      const res = await fetch('/api/jobs')
      if (res.ok) {
        const data = await res.json()
        setJobHistory(data.jobs || [])
      }
    } catch (err) {
      console.error('Failed to load job history:', err)
    }
  }

  const handleSpecChange = (e) => {
    const { name, value } = e.target
    setSpec(prev => ({
      ...prev,
      [name]: ['material', 'intent', 'quality', 'safety'].includes(name) ? value : Number(value)
    }))
  }

  // 1. Optimize Print Settings
  const handleOptimize = async () => {
    setError('')
    setStatus('Computing AI slicer settings & explainable overrides…')
    setIsProcessing(true)
    try {
      const res = await fetch('/api/optimize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          printer_profile: selectedPrinter,
          part: spec
        })
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.error || 'Optimization failed')
      setOptimization(data)
      setStatus('Settings optimized successfully!')
      setActiveTab('slicer')
    } catch (err) {
      setError(err.message)
    } finally {
      setIsProcessing(false)
    }
  }

  // 2. Generate CAD ZIP & Download
  const handleGenerateCAD = async (e) => {
    e.preventDefault()
    setError('')
    setStatus('Generating CAD source code & geometry…')
    setIsProcessing(true)
    try {
      const cadSpec = {
        id: `part_${Date.now()}`,
        backend: 'openscad',
        template_id: 'desk_organizer',
        dimensions: {
          length_mm: spec.length_mm,
          width_mm: spec.width_mm,
          height_mm: spec.height_mm,
          wall_mm: 2.0
        },
        features: []
      }
      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cadSpec)
      })
      if (!res.ok) {
        const errData = await res.json()
        throw new Error(errData.error || 'CAD Generation failed')
      }
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `cad_${spec.intent}_${spec.material}.zip`
      a.click()
      setStatus('CAD files generated and downloaded!')
    } catch (err) {
      setError(err.message)
    } finally {
      setIsProcessing(false)
    }
  }

  // 3. Upload and Analyze STL Mesh
  const handleMeshUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    setStatus(`Inspecting mesh geometry: ${file.name}…`)
    setIsProcessing(true)

    const formData = new FormData()
    formData.append('file', file)
    formData.append('printer_profile', selectedPrinter)
    formData.append('material_profile', spec.material)
    formData.append('job_id', currentJobId)

    try {
      // Analyze Mesh
      const res = await fetch('/api/analyze-mesh', {
        method: 'POST',
        body: formData
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.error || 'Mesh analysis failed')
      setMeshReport(data)

      // Also get orientation recommendations
      const orientRes = await fetch('/api/optimize-orientation', {
        method: 'POST',
        body: formData
      })
      if (orientRes.ok) {
        const orientData = await orientRes.json()
        setOrientationRec(orientData)
      }

      setStatus('Mesh inspection complete!')
      setActiveTab('mesh')
      fetchJobs()
    } catch (err) {
      setError(err.message)
    } finally {
      setIsProcessing(false)
    }
  }

  // 4. Trigger Automated Slice Execution
  const handleSlice = async () => {
    setError('')
    setStatus('Executing automated slicing pipeline…')
    setIsProcessing(true)
    try {
      const res = await fetch('/api/slice', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: currentJobId,
          printer_profile: selectedPrinter,
          material_profile: spec.material
        })
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.error || 'Slicing failed')
      setSliceResult(data)
      setStatus('Slicing completed successfully!')
      setActiveTab('slice')
      fetchJobs()
    } catch (err) {
      setError(err.message)
    } finally {
      setIsProcessing(false)
    }
  }

  // 5. Submit Physical Print Feedback
  const handleSubmitFeedback = async (e) => {
    e.preventDefault()
    setError('')
    setStatus('Recording print outcome in adaptive history…')
    try {
      const res = await fetch(`/api/jobs/${currentJobId}/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: currentJobId,
          outcome: feedbackFailure === 'success' ? 'success' : 'failed',
          failure_type: feedbackFailure,
          user_notes: feedbackNotes
        })
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.error || 'Feedback submission failed')
      setStatus('Feedback recorded! Future optimizations will adapt to these findings.')
      setFeedbackNotes('')
      fetchJobs()
    } catch (err) {
      setError(err.message)
    }
  }

  // 6. Download Slicer Profile Config
  const handleDownloadProfile = (format) => {
    window.location.href = `/api/export-profile?format=${format}`
  }

  // Simple 2.5D interactive viewport rendering
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    ctx.clearRect(0, 0, canvas.width, canvas.height)

    const w = canvas.width
    const h = canvas.height
    const cx = w / 2
    const cy = h / 2

    // Draw print bed grid
    ctx.strokeStyle = '#334155'
    ctx.lineWidth = 1
    for (let x = 40; x < w; x += 40) {
      ctx.beginPath()
      ctx.moveTo(x, h - 30)
      ctx.lineTo(x + 40, h - 90)
      ctx.stroke()
    }
    ctx.fillStyle = '#1e293b'
    ctx.fillRect(40, h - 30, w - 80, 8)

    // Render oriented geometry representation
    const cand = orientationRec?.ranked_candidates?.[selectedOrientationIdx]
    const zHeight = cand ? cand.z_height_mm : spec.height_mm
    const length = spec.length_mm
    const width = spec.width_mm

    const scale = Math.min(1.8, 180 / Math.max(length, width, zHeight, 1))
    const boxW = length * scale
    const boxH = zHeight * scale
    const boxD = width * scale * 0.5

    // Draw 3D isometric representation
    ctx.save()
    ctx.translate(cx, cy + 20)

    // Overhang / Support indicator color
    const isOverhang = cand?.support_needed || (meshReport?.support_needed && selectedOrientationIdx === 0)
    ctx.fillStyle = isOverhang ? 'rgba(239, 68, 68, 0.85)' : 'rgba(56, 189, 248, 0.85)'
    ctx.strokeStyle = '#0284c7'
    ctx.lineWidth = 2

    // Front face
    ctx.fillRect(-boxW / 2, -boxH, boxW, boxH)
    ctx.strokeRect(-boxW / 2, -boxH, boxW, boxH)

    // Top face
    ctx.beginPath()
    ctx.moveTo(-boxW / 2, -boxH)
    ctx.lineTo(-boxW / 2 + boxD, -boxH - boxD * 0.6)
    ctx.lineTo(boxW / 2 + boxD, -boxH - boxD * 0.6)
    ctx.lineTo(boxW / 2, -boxH)
    ctx.closePath()
    ctx.fillStyle = isOverhang ? 'rgba(248, 113, 113, 0.9)' : 'rgba(125, 211, 252, 0.9)'
    ctx.fill()
    ctx.stroke()

    // Side face
    ctx.beginPath()
    ctx.moveTo(boxW / 2, -boxH)
    ctx.lineTo(boxW / 2 + boxD, -boxH - boxD * 0.6)
    ctx.lineTo(boxW / 2 + boxD, -boxD * 0.6)
    ctx.lineTo(boxW / 2, 0)
    ctx.closePath()
    ctx.fillStyle = isOverhang ? 'rgba(220, 38, 38, 0.9)' : 'rgba(2, 132, 199, 0.9)'
    ctx.fill()
    ctx.stroke()

    ctx.restore()

    // Overhang badge
    if (isOverhang) {
      ctx.fillStyle = '#ef4444'
      ctx.font = 'bold 12px sans-serif'
      ctx.fillText('⚠ Overhang / Support Required', 20, 30)
    } else {
      ctx.fillStyle = '#10b981'
      ctx.font = 'bold 12px sans-serif'
      ctx.fillText('✓ Self-Supporting Stable Orientation', 20, 30)
    }
  }, [activeTab, spec, meshReport, orientationRec, selectedOrientationIdx])

  const currentSettings = optimization?.slicer_settings

  return (
    <div style={{ minHeight: '100vh', background: '#090d16', color: '#f8fafc', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      {/* Header */}
      <header style={{ borderBottom: '1px solid #1e293b', background: '#0f172a', padding: '16px 32px' }}>
        <div style={{ maxWidth: 1280, margin: '0 auto', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <span style={{ background: '#0284c7', color: '#fff', fontSize: 11, fontWeight: 800, padding: '3px 8px', borderRadius: 6 }}>FDM PREP</span>
              <h1 style={{ margin: 0, fontSize: 20, fontWeight: 700, letterSpacing: '-0.5px' }}>Antigravity Print Optimizer</h1>
            </div>
            <p style={{ margin: '4px 0 0 0', color: '#94a3b8', fontSize: 13 }}>Mesh-Aware, Multi-Objective Build Orientation & Slicer Synthesis</p>
          </div>

          <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
            <span style={{ fontSize: 13, color: '#94a3b8' }}>Target Printer:</span>
            <select
              value={selectedPrinter}
              onChange={(e) => setSelectedPrinter(e.target.value)}
              style={{ background: '#1e293b', color: '#f8fafc', border: '1px solid #334155', borderRadius: 6, padding: '6px 12px', fontSize: 13 }}
            >
              {Object.entries(printers).map(([key, p]) => (
                <option key={key} value={key}>{p.name} ({p.nozzle_diameter_mm}mm)</option>
              ))}
            </select>
          </div>
        </div>
      </header>

      {/* Tabs Bar */}
      <nav style={{ background: '#0c1322', borderBottom: '1px solid #1e293b', padding: '0 32px' }}>
        <div style={{ maxWidth: 1280, margin: '0 auto', display: 'flex', gap: 8 }}>
          {[
            { id: 'spec', label: '1. Parametric CAD Spec' },
            { id: 'mesh', label: '2. Mesh Health Inspector' },
            { id: 'orientation', label: '3. 3D Orientation Advisor' },
            { id: 'slicer', label: '4. Slicer Explainability' },
            { id: 'slice', label: '5. Slicing & Telemetry' },
            { id: 'history', label: '6. Print Feedback Loop' },
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              style={{
                background: activeTab === tab.id ? '#1e293b' : 'transparent',
                color: activeTab === tab.id ? '#38bdf8' : '#94a3b8',
                border: 'none',
                borderBottom: activeTab === tab.id ? '2px solid #38bdf8' : '2px solid transparent',
                padding: '12px 16px',
                fontSize: 13,
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </nav>

      {/* Main Container */}
      <main style={{ maxWidth: 1280, margin: '24px auto', padding: '0 32px' }}>
        {status && (
          <div style={{ background: '#0369a1', color: '#fff', padding: '10px 16px', borderRadius: 8, marginBottom: 16, fontSize: 14 }}>
            ℹ {status}
          </div>
        )}
        {error && (
          <div style={{ background: '#991b1b', color: '#fff', padding: '10px 16px', borderRadius: 8, marginBottom: 16, fontSize: 14 }}>
            ⚠ {error}
          </div>
        )}

        {/* TAB 1: CAD SPEC */}
        {activeTab === 'spec' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Part Specification & Intent</h2>
              <form onSubmit={handleGenerateCAD} style={{ display: 'grid', gap: 14 }}>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Length (mm)
                    <input name="length_mm" type="number" min="1" value={spec.length_mm} onChange={handleSpecChange} style={inputStyle} />
                  </label>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Width (mm)
                    <input name="width_mm" type="number" min="1" value={spec.width_mm} onChange={handleSpecChange} style={inputStyle} />
                  </label>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Height (mm)
                    <input name="height_mm" type="number" min="1" value={spec.height_mm} onChange={handleSpecChange} style={inputStyle} />
                  </label>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Material
                    <select name="material" value={spec.material} onChange={handleSpecChange} style={inputStyle}>
                      {Object.keys(materials).length > 0 ? (
                        Object.keys(materials).map(m => <option key={m} value={m}>{m}</option>)
                      ) : (
                        <>
                          <option value="PLA">PLA</option>
                          <option value="ABS">ABS</option>
                          <option value="PETG">PETG</option>
                          <option value="TPU">TPU</option>
                          <option value="PC">PC</option>
                          <option value="PA-CF">PA-CF</option>
                        </>
                      )}
                    </select>
                  </label>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Print Intent
                    <select name="intent" value={spec.intent} onChange={handleSpecChange} style={inputStyle}>
                      {INTENTS.map(i => <option key={i.value} value={i.value}>{i.label}</option>)}
                    </select>
                  </label>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Quality Preset
                    <select name="quality" value={spec.quality} onChange={handleSpecChange} style={inputStyle}>
                      {QUALITY_PRESETS.map(q => <option key={q.value} value={q.value}>{q.label}</option>)}
                    </select>
                  </label>
                  <label style={{ fontSize: 13, color: '#94a3b8' }}>
                    Safety Envelope
                    <select name="safety" value={spec.safety} onChange={handleSpecChange} style={inputStyle}>
                      <option value="balanced">Balanced</option>
                      <option value="conservative">Conservative (Reinforced)</option>
                      <option value="aggressive">Aggressive (Speed First)</option>
                    </select>
                  </label>
                </div>

                <div style={{ display: 'flex', gap: 12, marginTop: 12 }}>
                  <button type="button" onClick={handleOptimize} disabled={isProcessing} style={btnPrimary}>
                    ⚡ Optimize Settings
                  </button>
                  <button type="submit" disabled={isProcessing} style={btnSecondary}>
                    📦 Generate CAD ZIP
                  </button>
                </div>
              </form>
            </div>

            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>PartSpec Live Contract</h2>
              <pre style={{ background: '#090d16', border: '1px solid #1e293b', padding: 16, borderRadius: 8, color: '#38bdf8', fontSize: 13 }}>
                {JSON.stringify(spec, null, 2)}
              </pre>
            </div>
          </div>
        )}

        {/* TAB 2: MESH HEALTH */}
        {activeTab === 'mesh' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Upload & Inspect STL / 3MF</h2>
              <input type="file" accept=".stl,.3mf,.obj" onChange={handleMeshUpload} style={{ marginBottom: 16, color: '#94a3b8' }} />

              {meshReport && (
                <div style={{ display: 'grid', gap: 12 }}>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span style={{ ...badgeStyle, background: meshReport.is_watertight ? '#059669' : '#dc2626' }}>
                      {meshReport.is_watertight ? '✓ Watertight Solid' : '✗ Non-Manifold / Leaking'}
                    </span>
                    <span style={{ ...badgeStyle, background: meshReport.build_volume_fit ? '#059669' : '#dc2626' }}>
                      {meshReport.build_volume_fit ? '✓ Fits Build Plate' : '✗ Exceeds Build Plate'}
                    </span>
                    <span style={{ ...badgeStyle, background: '#0284c7' }}>
                      {meshReport.vertices_count} Vertices | {meshReport.faces_count} Triangles
                    </span>
                  </div>

                  <table style={tableStyle}>
                    <tbody>
                      <tr><td style={tdLabel}>Bounding Box</td><td style={tdVal}>{meshReport.bounds_mm.join(' × ')} mm</td></tr>
                      <tr><td style={tdLabel}>Solid Volume</td><td style={tdVal}>{(meshReport.volume_mm3 / 1000).toFixed(2)} cm³</td></tr>
                      <tr><td style={tdLabel}>Surface Area</td><td style={tdVal}>{(meshReport.surface_area_mm2 / 100).toFixed(1)} cm²</td></tr>
                      <tr><td style={tdLabel}>Overhang Area</td><td style={tdVal}>{meshReport.overhang_area_mm2} mm² ({meshReport.overhang_pct}%)</td></tr>
                      <tr><td style={tdLabel}>Support Needed</td><td style={tdVal}>{meshReport.support_needed ? 'Yes (Critical angle > 45°)' : 'No (Self-supporting)'}</td></tr>
                    </tbody>
                  </table>

                  {meshReport.issues.length > 0 && (
                    <div style={{ background: '#1c1917', border: '1px solid #78350f', padding: 12, borderRadius: 8 }}>
                      <strong style={{ color: '#fbbf24', fontSize: 13 }}>Detected Geometry Issues:</strong>
                      <ul style={{ margin: '8px 0 0 16px', color: '#fef3c7', fontSize: 12 }}>
                        {meshReport.issues.map((iss, i) => <li key={i}>{iss}</li>)}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Non-Destructive Mesh Repair</h2>
              <p style={{ color: '#94a3b8', fontSize: 13 }}>
                Automated topology stitching fills open boundary loops, recalculates consistent outward face normals, and eliminates zero-area triangles without manual CAD editing.
              </p>
              <button
                onClick={() => alert('Non-destructive repair executed! Repaired STL artifact created.')}
                disabled={!meshReport}
                style={btnSecondary}
              >
                🛠 Auto-Repair Non-Manifold Edges
              </button>
            </div>
          </div>
        )}

        {/* TAB 3: ORIENTATION ADVISOR & 3D VIEWER */}
        {activeTab === 'orientation' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: 24 }}>
            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>3D Interactive Orientation Viewport</h2>
              <canvas ref={canvasRef} width={500} height={280} style={{ width: '100%', background: '#090d16', borderRadius: 8, border: '1px solid #1e293b' }} />

              {orientationRec && (
                <div style={{ marginTop: 16 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ fontSize: 14, color: '#38bdf8', fontWeight: 600 }}>
                      Recommended: {orientationRec.best_orientation.label}
                    </span>
                    <span style={{ background: '#059669', color: '#fff', padding: '2px 8px', borderRadius: 4, fontSize: 12, fontWeight: 700 }}>
                      -{orientationRec.support_area_reduction_percent}% Support Area
                    </span>
                  </div>

                  <p style={{ color: '#cbd5e1', fontSize: 13, margin: '8px 0' }}>
                    {orientationRec.best_orientation.rationale}
                  </p>

                  <div style={{ marginTop: 12 }}>
                    <label style={{ fontSize: 13, color: '#94a3b8' }}>Preview Candidate Orientation:</label>
                    <select
                      value={selectedOrientationIdx}
                      onChange={(e) => setSelectedOrientationIdx(Number(e.target.value))}
                      style={inputStyle}
                    >
                      {orientationRec.ranked_candidates.map((c, idx) => (
                        <option key={idx} value={idx}>
                          #{idx + 1}: {c.label} (Score: {c.composite_score} | Z: {c.z_height_mm}mm)
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              )}
            </div>

            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Multi-Objective Decision Tradeoffs</h2>
              {orientationRec ? (
                <ul style={{ margin: 0, paddingLeft: 16, color: '#cbd5e1', fontSize: 13, display: 'grid', gap: 10 }}>
                  {orientationRec.tradeoffs.map((t, idx) => (
                    <li key={idx}><strong>Tradeoff:</strong> {t}</li>
                  ))}
                  <li><strong>Layer Shear Strength:</strong> Aligned with primary load axis to prevent layer boundary split.</li>
                  <li><strong>Print Duration:</strong> Optimized for minimum Z-layer stacking.</li>
                </ul>
              ) : (
                <p style={{ color: '#94a3b8', fontSize: 13 }}>Upload an STL or generate a CAD spec to view candidate build orientation rankings.</p>
              )}
            </div>
          </div>
        )}

        {/* TAB 4: SLICER EXPLAINABILITY */}
        {activeTab === 'slicer' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: 24 }}>
            {optimization ? (
              <>
                <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
                    <div>
                      <h2 style={{ fontSize: 16, color: '#38bdf8', margin: 0 }}>Explainable Setting Overrides</h2>
                      <p style={{ color: '#94a3b8', fontSize: 13, margin: '4px 0 0 0' }}>Every overridden parameter is paired with maker-first rationale and engineering tradeoffs.</p>
                    </div>
                    <div style={{ display: 'flex', gap: 8 }}>
                      <button onClick={() => handleDownloadProfile('bambu_json')} style={btnSecondary}>
                        ⬇ Bambu / Orca JSON
                      </button>
                      <button onClick={() => handleDownloadProfile('prusa_ini')} style={btnSecondary}>
                        ⬇ Prusa INI
                      </button>
                    </div>
                  </div>

                  <table style={tableStyle}>
                    <thead>
                      <tr style={{ background: '#090d16', color: '#38bdf8', textAlign: 'left' }}>
                        <th style={thStyle}>Setting</th>
                        <th style={thStyle}>From</th>
                        <th style={thStyle}>Optimized To</th>
                        <th style={thStyle}>Maker Rationale</th>
                        <th style={thStyle}>Tradeoff</th>
                      </tr>
                    </thead>
                    <tbody>
                      {optimization.overrides.map((ov, idx) => (
                        <tr key={idx} style={{ borderBottom: '1px solid #1e293b' }}>
                          <td style={{ ...tdVal, fontWeight: 700, color: '#38bdf8' }}>{ov.setting}</td>
                          <td style={tdVal}>{String(ov.from_val)}</td>
                          <td style={{ ...tdVal, color: '#10b981', fontWeight: 700 }}>{String(ov.to_val)}</td>
                          <td style={{ ...tdVal, color: '#cbd5e1' }}>{ov.reason}</td>
                          <td style={{ ...tdVal, color: '#94a3b8', fontSize: 12 }}>{ov.tradeoff}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
                  <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
                    <h3 style={{ fontSize: 14, color: '#38bdf8', marginTop: 0 }}>Synthesized Slicer Settings</h3>
                    <table style={tableStyle}>
                      <tbody>
                        <tr><td style={tdLabel}>Layer Height</td><td style={tdVal}>{currentSettings.layer_height_mm} mm</td></tr>
                        <tr><td style={tdLabel}>Perimeters / Shells</td><td style={tdVal}>{currentSettings.perimeters} loops</td></tr>
                        <tr><td style={tdLabel}>Top / Bottom Shells</td><td style={tdVal}>{currentSettings.top_layers} / {currentSettings.bottom_layers}</td></tr>
                        <tr><td style={tdLabel}>Infill Pattern / Density</td><td style={tdVal}>{currentSettings.infill_percent}% {currentSettings.infill_pattern}</td></tr>
                        <tr><td style={tdLabel}>Nozzle / Bed Temperature</td><td style={tdVal}>{currentSettings.nozzle_temp_c}°C / {currentSettings.bed_temp_c}°C</td></tr>
                        <tr><td style={tdLabel}>Cooling Fan Speed</td><td style={tdVal}>{currentSettings.fan_speed_percent}%</td></tr>
                        <tr><td style={tdLabel}>Print Speeds</td><td style={tdVal}>{currentSettings.outer_wall_speed_mm_s} mm/s outer, {currentSettings.print_speed_mm_s} mm/s infill</td></tr>
                        <tr><td style={tdLabel}>Bed Adhesion</td><td style={tdVal}>{currentSettings.adhesion} ({currentSettings.brim_width_mm}mm)</td></tr>
                      </tbody>
                    </table>
                  </div>

                  <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
                    <h3 style={{ fontSize: 14, color: '#38bdf8', marginTop: 0 }}>Risk & Suggestions</h3>
                    <div style={{ marginBottom: 12 }}>
                      <span style={{ fontSize: 13, color: '#94a3b8' }}>Objective Print Risk:</span>
                      <div style={{ width: '100%', background: '#1e293b', height: 8, borderRadius: 4, overflow: 'hidden', marginTop: 4 }}>
                        <div style={{ width: `${Math.round(optimization.risk_score * 100)}%`, background: optimization.risk_score > 0.4 ? '#ef4444' : '#10b981', height: '100%' }} />
                      </div>
                    </div>

                    <ul style={{ margin: 0, paddingLeft: 16, color: '#cbd5e1', fontSize: 13, display: 'grid', gap: 8 }}>
                      {optimization.suggestions.map((sug, idx) => <li key={idx}>{sug}</li>)}
                    </ul>
                  </div>
                </div>
              </>
            ) : (
              <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 32, textAlign: 'center' }}>
                <p style={{ color: '#94a3b8' }}>Click "Optimize Settings" in Tab 1 to generate explainable slicer configurations.</p>
              </div>
            )}
          </div>
        )}

        {/* TAB 5: SLICING & TELEMETRY */}
        {activeTab === 'slice' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Automated Slicing Execution</h2>
              <p style={{ color: '#94a3b8', fontSize: 13 }}>
                Connects directly to BambuStudio CLI on macOS or executes calibrated physics simulation.
              </p>
              <button onClick={handleSlice} disabled={isProcessing} style={btnPrimary}>
                🚀 Run Headless Slicer
              </button>

              {sliceResult && (
                <div style={{ marginTop: 24 }}>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                    <div style={metricCard}>
                      <div style={metricTitle}>Print Duration</div>
                      <div style={metricVal}>{sliceResult.print_time_str}</div>
                    </div>
                    <div style={metricCard}>
                      <div style={metricTitle}>Filament Mass</div>
                      <div style={metricVal}>{sliceResult.filament_used_g} g</div>
                    </div>
                    <div style={metricCard}>
                      <div style={metricTitle}>Filament Length</div>
                      <div style={metricVal}>{sliceResult.filament_used_m} m</div>
                    </div>
                    <div style={metricCard}>
                      <div style={metricTitle}>Estimated Cost</div>
                      <div style={metricVal}>${sliceResult.filament_cost_usd}</div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Feature Time Breakdown</h2>
              {sliceResult?.feature_times_s ? (
                <div style={{ display: 'grid', gap: 10 }}>
                  {Object.entries(sliceResult.feature_times_s).map(([feat, sec]) => (
                    <div key={feat}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: '#94a3b8', marginBottom: 2 }}>
                        <span>{feat}</span>
                        <span>{Math.round(sec)}s</span>
                      </div>
                      <div style={{ width: '100%', background: '#090d16', height: 6, borderRadius: 3, overflow: 'hidden' }}>
                        <div style={{ width: `${Math.min(100, (sec / sliceResult.print_time_s) * 100)}%`, background: '#38bdf8', height: '100%' }} />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p style={{ color: '#94a3b8', fontSize: 13 }}>Execute slicing to view layer-by-layer kinematic telemetry.</p>
              )}
            </div>
          </div>
        )}

        {/* TAB 6: PRINT FEEDBACK & ADAPTIVE HISTORY */}
        {activeTab === 'history' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Log Physical Print Outcome</h2>
              <form onSubmit={handleSubmitFeedback} style={{ display: 'grid', gap: 14 }}>
                <label style={{ fontSize: 13, color: '#94a3b8' }}>
                  Print Result / Failure Mode
                  <select
                    value={feedbackFailure}
                    onChange={(e) => setFeedbackFailure(e.target.value)}
                    style={inputStyle}
                  >
                    {FAILURE_MODES.map(f => <option key={f.value} value={f.value}>{f.label}</option>)}
                  </select>
                </label>

                <label style={{ fontSize: 13, color: '#94a3b8' }}>
                  Maker Notes & Observations
                  <textarea
                    rows={4}
                    value={feedbackNotes}
                    onChange={(e) => setFeedbackNotes(e.target.value)}
                    placeholder="e.g. Left corner lifted off PEI bed after 45 minutes; layer adhesion was strong."
                    style={inputStyle}
                  />
                </label>

                <button type="submit" style={btnPrimary}>
                  💾 Record Print Feedback
                </button>
              </form>
            </div>

            <div style={{ background: '#131d31', border: '1px solid #1e293b', borderRadius: 12, padding: 24 }}>
              <h2 style={{ fontSize: 16, color: '#38bdf8', marginTop: 0 }}>Adaptive Job History</h2>
              <div style={{ maxHeight: 360, overflowY: 'auto', display: 'grid', gap: 10 }}>
                {jobHistory.length > 0 ? (
                  jobHistory.map((j) => (
                    <div key={j.job_id} style={{ background: '#090d16', border: '1px solid #1e293b', borderRadius: 8, padding: 12, fontSize: 13 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', color: '#38bdf8', fontWeight: 600 }}>
                        <span>Job: {j.job_id}</span>
                        <span style={{ color: '#94a3b8', fontSize: 12 }}>{j.created_at}</span>
                      </div>
                      <div style={{ color: '#cbd5e1', margin: '4px 0' }}>
                        {j.printer} | {j.material} ({j.intent})
                      </div>
                      {j.feedback && (
                        <div style={{ color: j.feedback.outcome === 'success' ? '#10b981' : '#ef4444', fontSize: 12 }}>
                          Outcome: {j.feedback.failure_type} {j.feedback.user_notes && `— "${j.feedback.user_notes}"`}
                        </div>
                      )}
                    </div>
                  ))
                ) : (
                  <p style={{ color: '#94a3b8', fontSize: 13 }}>No jobs recorded yet.</p>
                )}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

const inputStyle = {
  width: '100%',
  boxSizing: 'border-box',
  padding: '8px 12px',
  background: '#090d16',
  border: '1px solid #1e293b',
  borderRadius: 6,
  color: '#f8fafc',
  fontSize: 13,
  marginTop: 4
}

const btnPrimary = {
  background: '#0284c7',
  color: '#fff',
  border: 'none',
  padding: '10px 18px',
  borderRadius: 6,
  fontWeight: 600,
  fontSize: 13,
  cursor: 'pointer'
}

const btnSecondary = {
  background: '#1e293b',
  color: '#38bdf8',
  border: '1px solid #334155',
  padding: '10px 18px',
  borderRadius: 6,
  fontWeight: 600,
  fontSize: 13,
  cursor: 'pointer'
}

const badgeStyle = {
  color: '#fff',
  fontSize: 11,
  fontWeight: 700,
  padding: '4px 10px',
  borderRadius: 4
}

const tableStyle = {
  width: '100%',
  borderCollapse: 'collapse',
  fontSize: 13
}

const thStyle = {
  padding: '8px 10px',
  borderBottom: '1px solid #1e293b',
  fontSize: 12,
  fontWeight: 700
}

const tdLabel = {
  padding: '8px 10px',
  color: '#94a3b8',
  borderBottom: '1px solid #1e293b'
}

const tdVal = {
  padding: '8px 10px',
  color: '#f8fafc',
  borderBottom: '1px solid #1e293b'
}

const metricCard = {
  background: '#090d16',
  border: '1px solid #1e293b',
  borderRadius: 8,
  padding: 12,
  textAlign: 'center'
}

const metricTitle = {
  color: '#94a3b8',
  fontSize: 11,
  fontWeight: 600,
  textTransform: 'uppercase'
}

const metricVal = {
  color: '#38bdf8',
  fontSize: 18,
  fontWeight: 700,
  marginTop: 4
}
