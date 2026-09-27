import React, { useEffect, useMemo, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, Download, Image as ImageIcon, ShieldCheck, SunMedium, Zap } from 'lucide-react'
import { apiFetch } from '../api'
import { buildLithophaneSpec, JOYVISION_ADAPTER_ID, selectLampAdapter } from '../lithophaneAdapter'

const field = {
  width: '100%', padding: '8px 10px', boxSizing: 'border-box',
  color: '#fff', background: '#0f172a', border: '1px solid #475569', borderRadius: 6,
}
const card = { background: '#111c30', border: '1px solid #334155', borderRadius: 12, padding: 20 }
const label = { color: '#cbd5e1', fontSize: 12 }

function Gate({ name, value }) {
  const color = value === 'PASS' ? '#4ade80' : value === 'FAIL' ? '#f87171' : '#fbbf24'
  return <span style={{ color, border: `1px solid ${color}`, borderRadius: 999, padding: '3px 8px', fontSize: 11 }}>{name}: {value || 'UNAVAILABLE'}</span>
}

export default function LithophaneStudioTab() {
  const [imageSrc, setImageSrc] = useState(null)
  const [imageBase64, setImageBase64] = useState(null)
  const [imageInfo, setImageInfo] = useState(null)
  const [shape, setShape] = useState('flat')
  const [widthMm, setWidthMm] = useState(90)
  const [heightMm, setHeightMm] = useState(120)
  const [arcAngleDeg, setArcAngleDeg] = useState(90)
  const [minThick, setMinThick] = useState(0.8)
  const [maxThick, setMaxThick] = useState(3)
  const [layerHeight, setLayerHeight] = useState(0.08)
  const [pitchMm, setPitchMm] = useState(0.25)
  const [borderWidth, setBorderWidth] = useState(3)
  const [filamentId, setFilamentId] = useState('generic_lithophane_pla_white')
  const [gamma, setGamma] = useState(2)
  const [aspectMode, setAspectMode] = useState('preserve')
  const [enableDeconv, setEnableDeconv] = useState(false)
  const [enableDither, setEnableDither] = useState(false)
  const [mountType, setMountType] = useState('frame_border')
  const [lampAdapterId, setLampAdapterId] = useState(null)
  const [activePreset, setActivePreset] = useState('portrait_classic_90x120')
  const [token, setToken] = useState(() => window.localStorage.getItem('blender_core_token') || '')
  const [filaments, setFilaments] = useState([])
  const [presets, setPresets] = useState([])
  const [catalogError, setCatalogError] = useState(null)
  const [generating, setGenerating] = useState(false)
  const [jobResult, setJobResult] = useState(null)
  const [error, setError] = useState(null)
  const canvasRef = useRef(null)
  const requestIdRef = useRef(0)

  const availablePresets = useMemo(
    () => presets.filter(p => p.kind === 'photo_panel' && p.availability === 'available'),
    [presets],
  )
  const selectedFilament = useMemo(
    () => filaments.find(f => f.filament_id === filamentId),
    [filaments, filamentId],
  )
  const outerWidth = Number(widthMm) + (mountType === 'frame_border' ? 2 * Number(borderWidth) : 0)
  const outerHeight = Number(heightMm) + (mountType === 'frame_border' ? 2 * Number(borderWidth) : 0)
  const derivedRadius = shape === 'curved_arc' ? outerWidth / (Number(arcAngleDeg) * Math.PI / 180) : null
  const hasLampAdapter = Boolean(lampAdapterId)

  // A response belongs only to the photograph and settings that produced it.
  useEffect(() => {
    requestIdRef.current += 1
    setGenerating(false)
    setJobResult(null)
    setError(null)
  }, [imageBase64, shape, widthMm, heightMm, arcAngleDeg, minThick, maxThick,
    layerHeight, pitchMm, borderWidth, filamentId, gamma, aspectMode,
    enableDeconv, enableDither, mountType, lampAdapterId, activePreset])

  useEffect(() => () => { requestIdRef.current += 1 }, [])

  useEffect(() => {
    Promise.all([fetch('/api/lithophane/filaments'), fetch('/api/lithophane/presets')])
      .then(async ([f, p]) => {
        if (!f.ok || !p.ok) throw new Error('Lithophane catalog is unavailable')
        const [fd, pd] = await Promise.all([f.json(), p.json()])
        setFilaments(fd.filaments || [])
        setPresets(pd.presets || [])
      })
      .catch(err => setCatalogError(`${err.message}. Start the backend and reload this tab.`))
  }, [])

  const handleImageUpload = event => {
    const file = event.target.files?.[0]
    if (!file) return
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      setError('Choose a PNG, JPEG, or WEBP photograph.')
      return
    }
    const reader = new FileReader()
    reader.onload = loadEvent => {
      const src = loadEvent.target.result
      const probe = new Image()
      probe.onload = () => setImageInfo({ name: file.name, width: probe.naturalWidth, height: probe.naturalHeight })
      probe.src = src
      setImageSrc(src)
      setImageBase64(src)
      setJobResult(null)
      setError(null)
    }
    reader.onerror = () => setError('The selected photograph could not be read.')
    reader.readAsDataURL(file)
  }

  useEffect(() => {
    if (!imageSrc || !canvasRef.current) return
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const image = new Image()
    image.src = imageSrc
    image.onload = () => {
      canvas.width = 360
      canvas.height = 270
      ctx.fillStyle = '#fff'
      ctx.fillRect(0, 0, canvas.width, canvas.height)
      const sr = image.naturalWidth / image.naturalHeight
      const tr = canvas.width / canvas.height
      const fillWidth = (aspectMode === 'crop') === (sr < tr)
      const dw = fillWidth ? canvas.width : canvas.height * sr
      const dh = fillWidth ? canvas.width / sr : canvas.height
      ctx.drawImage(image, (canvas.width - dw) / 2, (canvas.height - dh) / 2, dw, dh)

      const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height)
      const data = pixels.data
      const mu = Number(selectedFilament?.extinction_coeff_mu || 1.30)
      const tMin = Number(minThick)
      const tMax = Number(maxThick)
      const transmissionMin = Math.exp(-mu * tMax)
      const transmissionMax = Math.exp(-mu * tMin)
      const linear = value => {
        const encoded = value / 255
        return encoded <= 0.04045 ? encoded / 12.92 : Math.pow((encoded + 0.055) / 1.055, 2.4)
      }
      for (let i = 0; i < data.length; i += 4) {
        const lum = 0.2126 * linear(data[i]) + 0.7152 * linear(data[i + 1]) + 0.0722 * linear(data[i + 2])
        const target = transmissionMin + Math.pow(lum, Number(gamma)) * (transmissionMax - transmissionMin)
        const thickness = -Math.log(target) / mu
        const transmission = Math.exp(-mu * thickness)
        const brightness = Math.round(255 * (transmission - transmissionMin) / (transmissionMax - transmissionMin))
        data[i] = brightness
        data[i + 1] = brightness
        data[i + 2] = brightness
      }
      ctx.putImageData(pixels, 0, 0)
    }
  }, [imageSrc, aspectMode, gamma, minThick, maxThick, selectedFilament])

  const applyPreset = preset => {
    if (!preset?.spec) return
    const s = preset.spec
    setShape(s.shape)
    setWidthMm(s.width_mm)
    setHeightMm(s.height_mm)
    setArcAngleDeg(s.arc_angle_deg)
    setMinThick(s.min_thickness_mm)
    setMaxThick(s.max_thickness_mm)
    setLayerHeight(s.layer_height_mm)
    setPitchMm(s.pitch_mm)
    setFilamentId(s.filament_id)
    setGamma(s.optical_gamma)
    setAspectMode(s.aspect_mode)
    setEnableDeconv(Boolean(s.enable_deconvolution))
    setEnableDither(Boolean(s.enable_dithering))
    setMountType(s.mount_type)
    setBorderWidth(s.border_width_mm)
    setLampAdapterId(s.lamp_adapter_id || null)
    setActivePreset(preset.id)
    setJobResult(null)
    setError(null)
  }

  const changeLampAdapter = adapterId => {
    const s = selectLampAdapter({
      shape, widthMm, heightMm, arcAngleDeg, minThick, maxThick, pitchMm,
      mountType, borderWidth,
    }, adapterId)
    setLampAdapterId(s.lampAdapterId)
    setShape(s.shape)
    setWidthMm(s.widthMm)
    setHeightMm(s.heightMm)
    setArcAngleDeg(s.arcAngleDeg)
    setMinThick(s.minThick)
    setMaxThick(s.maxThick)
    setPitchMm(s.pitchMm)
    setMountType(s.mountType)
    setBorderWidth(s.borderWidth)
    setActivePreset(null)
  }

  const saveToken = () => {
    if (token.trim()) window.localStorage.setItem('blender_core_token', token.trim())
    else window.localStorage.removeItem('blender_core_token')
    setError(null)
  }

  const handleGenerate = async () => {
    if (!imageBase64) {
      setError('Upload a photograph before generating a model.')
      return
    }
    const requestId = ++requestIdRef.current
    setGenerating(true)
    setError(null)
    setJobResult(null)
    const spec = buildLithophaneSpec({
      activePreset, shape, widthMm, heightMm, arcAngleDeg, minThick, maxThick,
      layerHeight, pitchMm, filamentId, gamma, aspectMode, enableDeconv,
      enableDither, mountType, borderWidth, lampAdapterId,
    })
    try {
      const response = await apiFetch('/api/lithophane/generate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageBase64, spec }),
      })
      const contentType = response.headers.get('content-type') || ''
      if (!contentType.includes('application/json')) throw new Error(`Backend returned an invalid response (HTTP ${response.status})`)
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || `Generation failed (HTTP ${response.status})`)
      if (requestId === requestIdRef.current) setJobResult(data)
    } catch (err) {
      if (requestId === requestIdRef.current) {
        setError(err instanceof TypeError ? 'Could not reach the backend. Start scripts/web_ui.py and retry.' : err.message)
      }
    } finally {
      if (requestId === requestIdRef.current) setGenerating(false)
    }
  }

  return <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
    <header style={{ ...card, background: 'linear-gradient(135deg, #17233a, #0b1220)' }}>
      <div style={{ color: '#38bdf8', fontSize: 12, fontWeight: 700 }}>QUALITY-GATED MONOCHROME WORKFLOW</div>
      <h1 style={{ color: '#f8fafc', margin: '7px 0 6px', fontSize: 28 }}>Lithophane Studio</h1>
      <p style={{ color: '#94a3b8', margin: 0, maxWidth: 820, lineHeight: 1.5 }}>
        Preserve or confirm the photo crop, choose the visible image size, then generate a checked STL.
        Blender, slicer, optical calibration, and physical-print evidence are reported separately.
      </p>
    </header>

    {catalogError && <div style={{ ...card, borderColor: '#f59e0b', color: '#fbbf24' }}>{catalogError}</div>}

    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 20 }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <section style={{ ...card, borderStyle: 'dashed', textAlign: 'center', position: 'relative' }}>
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={handleImageUpload} style={{ position: 'absolute', inset: 0, opacity: 0, cursor: 'pointer' }} />
          <ImageIcon size={34} color="#38bdf8" />
          <div style={{ color: '#f8fafc', fontWeight: 650, marginTop: 8 }}>{imageInfo ? imageInfo.name : 'Choose a photograph'}</div>
          <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>
            {imageInfo ? `${imageInfo.width} × ${imageInfo.height} px` : 'PNG, JPEG, or WEBP; the backend validates the actual format.'}
          </div>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>1. Preset and fit</h3>
          <label style={label}>Verified panel preset</label>
          <select value={activePreset || ''} onChange={e => applyPreset(availablePresets.find(p => p.id === e.target.value))} style={field}>
            {!activePreset && <option value="">Custom settings</option>}
            {availablePresets.map(p => <option key={p.id} value={p.id}>{p.name} — {p.description}</option>)}
          </select>
          <label style={{ ...label, display: 'block', marginTop: 12 }} htmlFor="lithophane-lamp-adapter">Lamp adapter</label>
          <select id="lithophane-lamp-adapter" value={lampAdapterId || ''} onChange={e => changeLampAdapter(e.target.value)} style={field}>
            <option value="">None — panel only</option>
            <option value={JOYVISION_ADAPTER_ID}>Philips JoyVision — 27 / 32 mm collar</option>
          </select>
          {hasLampAdapter && <p style={{ color: '#94a3b8', fontSize: 12, lineHeight: 1.5, marginBottom: 0 }}>
            Uses the previously fitted 27 / 32 mm collar with a 3 mm collar height. This profile fixes the image at 90 × 120 mm, a 120° curve, and a 3 mm frame.
            The panel, base, and collar are one piece, so changing the photo requires reprinting the base. The new assembly still needs a physical print and lamp-fit check.
          </p>}
          <label style={{ ...label, display: 'block', marginTop: 12 }}>Photo fit</label>
          <select value={aspectMode} onChange={e => { setAspectMode(e.target.value); setActivePreset(null) }} style={field}>
            <option value="preserve">Preserve entire photo (pad if needed)</option>
            <option value="crop">Fill panel (center crop)</option>
          </select>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>2. Size and form</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <label style={label}>Form<select disabled={hasLampAdapter} value={shape} onChange={e => { setShape(e.target.value); setActivePreset(null) }} style={field}><option value="flat">Flat panel</option><option value="curved_arc">Curved arc</option></select></label>
            <label style={label}>Frame<select disabled={hasLampAdapter} value={mountType} onChange={e => { setMountType(e.target.value); setActivePreset(null) }} style={field}><option value="frame_border">External frame</option><option value="none">No frame</option></select></label>
            <label style={label}>Image width (mm)<input disabled={hasLampAdapter} type="number" min="10" max="250" value={widthMm} onChange={e => { setWidthMm(e.target.value); setActivePreset(null) }} style={field} /></label>
            <label style={label}>Image height (mm)<input disabled={hasLampAdapter} type="number" min="10" max="250" value={heightMm} onChange={e => { setHeightMm(e.target.value); setActivePreset(null) }} style={field} /></label>
            {mountType === 'frame_border' && <label style={label}>External frame (mm)<input disabled={hasLampAdapter} type="number" min=".5" max="20" step=".5" value={borderWidth} onChange={e => { setBorderWidth(e.target.value); setActivePreset(null) }} style={field} /></label>}
            {shape === 'curved_arc' && <label style={label}>Bend angle<input disabled={hasLampAdapter} type="number" min="10" max="180" step="5" value={arcAngleDeg} onChange={e => { setArcAngleDeg(e.target.value); setActivePreset(null) }} style={field} /></label>}
          </div>
          <div style={{ marginTop: 12, color: '#94a3b8', fontSize: 12 }}>Total panel: {outerWidth.toFixed(1)} × {outerHeight.toFixed(1)} mm{derivedRadius && ` · derived inner radius ${derivedRadius.toFixed(1)} mm`}</div>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>3. Material and relief</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <label style={label}>Candidate material<select value={filamentId} onChange={e => { setFilamentId(e.target.value); setActivePreset(null) }} style={field}>{filaments.map(f => <option key={f.filament_id} value={f.filament_id}>{f.name}</option>)}</select></label>
            <label style={label}>Tone gamma<input type="number" min=".1" max="5" step=".1" value={gamma} onChange={e => { setGamma(e.target.value); setActivePreset(null) }} style={field} /></label>
            <label style={label}>Minimum thickness<input type="number" min=".4" max="2" step=".1" value={minThick} onChange={e => { setMinThick(e.target.value); setActivePreset(null) }} style={field} /></label>
            <label style={label}>Maximum thickness<input type="number" min=".5" max={hasLampAdapter ? 3 : 6} step=".1" value={maxThick} onChange={e => { setMaxThick(e.target.value); setActivePreset(null) }} style={field} /></label>
          </div>
          <div style={{ color: '#fbbf24', fontSize: 12, marginTop: 12 }}>
            {selectedFilament?.provenance || 'Material coefficients are estimates until a printed wedge is measured for your spool and light.'}
          </div>
          <details style={{ marginTop: 14, color: '#cbd5e1' }}><summary>Advanced processing</summary>
            <div style={{ display: 'grid', gap: 10, marginTop: 12, fontSize: 12 }}>
              <label>Sampling<select value={pitchMm} onChange={e => { setPitchMm(Number(e.target.value)); setActivePreset(null) }} style={field}><option value={0.35}>Draft — 0.35 mm</option><option value={0.25}>Standard — 0.25 mm (recommended)</option>{!hasLampAdapter && <><option value={0.15}>Fine — 0.15 mm (slow)</option><option value={0.1}>Very fine — 0.10 mm (slowest)</option></>}</select></label>
              <label>Planned slicer layer height<select value={layerHeight} onChange={e => { setLayerHeight(Number(e.target.value)); setActivePreset(null) }} style={field}><option value={0.08}>0.08 mm</option><option value={0.12}>0.12 mm</option><option value={0.16}>0.16 mm</option></select></label>
              <label><input type="checkbox" checked={enableDeconv} onChange={e => { setEnableDeconv(e.target.checked); setActivePreset(null) }} /> Experimental deconvolution</label>
              <label><input type="checkbox" checked={enableDither} onChange={e => { setEnableDither(e.target.checked); setActivePreset(null) }} /> Experimental thickness quantization</label>
              <span style={{ color: '#94a3b8' }}>Both are off by default because they are process-dependent.</span>
            </div>
          </details>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>Backend connection</h3>
          <div style={{ display: 'flex', gap: 8 }}><input type="password" value={token} onChange={e => setToken(e.target.value)} placeholder="Dashboard token" style={field} /><button onClick={saveToken} style={{ ...field, width: 100, background: '#1d4ed8' }}>Save</button></div>
          <div style={{ color: '#64748b', fontSize: 11, marginTop: 6 }}>Stored only in this browser’s local storage.</div>
        </section>
      </div>

      <aside style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <section style={{ ...card, background: '#0a0f1d' }}>
          <div style={{ display: 'flex', gap: 8, color: '#cbd5e1', fontWeight: 650, marginBottom: 12 }}><SunMedium size={18} /> Illustrative backlight estimate</div>
          <div style={{ aspectRatio: '4 / 3', background: '#000', border: '1px solid #475569', borderRadius: 8, overflow: 'hidden' }}>
            {imageSrc ? <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} /> : <div style={{ color: '#64748b', display: 'grid', placeItems: 'center', height: '100%', minHeight: 260 }}>Upload a photograph to preview it.</div>}
          </div>
          <p style={{ color: '#64748b', fontSize: 11, lineHeight: 1.5 }}>Uses the generator’s linear-light luminance and Beer–Lambert mapping. It is not a calibrated prediction of a print or lamp.</p>
          <button onClick={handleGenerate} disabled={generating || !imageBase64} style={{ width: '100%', padding: 13, border: 0, borderRadius: 8, color: '#fff', background: generating || !imageBase64 ? '#475569' : '#0284c7', fontWeight: 700 }}>
            <Zap size={17} style={{ verticalAlign: 'middle', marginRight: 7 }} />{generating ? 'Generating and checking export…' : 'Generate checked model'}
          </button>
          {error && <div style={{ marginTop: 12, padding: 11, background: '#7f1d1d', border: '1px solid #ef4444', borderRadius: 6, color: '#fecaca', fontSize: 12 }}><AlertCircle size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />{error}</div>}
        </section>

        {jobResult && <section style={{ ...card, borderColor: '#0284c7' }}>
          <div style={{ display: 'flex', gap: 8, color: '#f8fafc', fontWeight: 700 }}><CheckCircle2 color="#4ade80" /> Model generated</div>
          <div style={{ color: '#94a3b8', fontSize: 12, margin: '10px 0' }}>Job {jobResult.task_id} · {jobResult.face_count?.toLocaleString()} triangles</div>
          {jobResult.lamp_adapter && <div style={{ color: '#cbd5e1', fontSize: 12, marginBottom: 12 }}>{jobResult.lamp_adapter.name || 'Philips JoyVision collar adapter'} · physical assembly fit remains unverified.</div>}
          {jobResult.gates?.collar_preservation && <div style={{ marginBottom: 12 }}><Gate name="Collar geometry" value={jobResult.gates.collar_preservation} /></div>}
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}><Gate name="Topology" value={jobResult.gates?.topology_and_dimensions} /><Gate name="Self-intersection" value={jobResult.gates?.self_intersection} /><Gate name="STL" value={jobResult.gates?.stl_reload} /><Gate name="Blender" value={jobResult.gates?.blender_evaluated_export} /><Gate name="Slicer" value={jobResult.gates?.slicer_import} /><Gate name="Physical" value={jobResult.gates?.physical_optics} /></div>
          <div style={{ color: '#cbd5e1', fontSize: 12, lineHeight: 1.6, marginBottom: 14 }}><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> Published STL: {jobResult.qa?.published_stl?.watertight ? 'watertight' : 'not verified'}, {jobResult.qa?.published_stl?.component_count} component, SHA-256 {jobResult.qa?.published_stl?.sha256?.slice(0, 12)}…</div>
          <div style={{ display: 'flex', gap: 8 }}><a href={`/${jobResult.stl_path}`} download style={{ ...field, textAlign: 'center', textDecoration: 'none', color: '#38bdf8' }}><Download size={14} /> Checked STL</a><a href={`/${jobResult.threemf_path}`} download style={{ ...field, textAlign: 'center', textDecoration: 'none', color: '#fbbf24' }}><Download size={14} /> Geometry 3MF</a></div>
          {jobResult.artifacts?.filter(artifact => ['resolved_spec', 'lamp_adapter_audit'].includes(artifact.kind)).map(artifact => <a key={artifact.kind} href={`/${artifact.path}`} download style={{ display: 'inline-block', color: '#94a3b8', fontSize: 12, marginTop: 12, marginRight: 16 }}><Download size={12} /> {artifact.kind === 'resolved_spec' ? 'Reusable settings (JSON)' : 'Collar geometry report'}</a>)}
          <div style={{ color: '#fbbf24', fontSize: 11, marginTop: 10 }}>The 3MF has not been slicer-verified; inspect the slice before printing.</div>
        </section>}

        <section style={{ ...card, color: '#94a3b8', fontSize: 12, lineHeight: 1.55 }}><strong style={{ color: '#e2e8f0' }}>Gated for quality:</strong> cylinders, globes, other fitted sockets, modeled fins/ears, and CMYW remain unavailable until their own geometry and slicer tests pass.</section>
      </aside>
    </div>
  </div>
}
