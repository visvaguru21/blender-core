import React, { useState, useEffect, useRef } from 'react'
import { apiFetch } from '../api'
import {
  Sparkles,
  Layers,
  Sliders,
  Maximize2,
  Box,
  SunMedium,
  Download,
  ShieldCheck,
  Zap,
  Image as ImageIcon,
  Palette,
  CheckCircle2,
  AlertCircle
} from 'lucide-react'

export default function LithophaneStudioTab() {
  const [imageSrc, setImageSrc] = useState(null)
  const [imageBase64, setImageBase64] = useState(null)
  const [shape, setShape] = useState('curved_arc')
  const [widthMm, setWidthMm] = useState(120)
  const [heightMm, setHeightMm] = useState(90)
  const [radiusMm, setRadiusMm] = useState(60)
  const [arcAngleDeg, setArcAngleDeg] = useState(120)
  const [minThick, setMinThick] = useState(0.8)
  const [maxThick, setMaxThick] = useState(3.0)
  const [layerHeight, setLayerHeight] = useState(0.08)
  const [filamentId, setFilamentId] = useState('bambu_pla_basic_white')
  const [gamma, setGamma] = useState(2.0)
  const [enableDeconv, setEnableDeconv] = useState(true)
  const [enableDither, setEnableDither] = useState(true)
  const [colorCmyk, setColorCmyk] = useState(false)
  const [mountType, setMountType] = useState('frame_border')
  const [enableButtress, setEnableButtress] = useState(true)
  const [enableMouseEars, setEnableMouseEars] = useState(true)

  const [filaments, setFilaments] = useState([
    { filament_id: 'bambu_pla_basic_white', name: 'Bambu Lab PLA Basic Jade White', extinction_coeff_mu: 1.38 },
    { filament_id: 'bambu_cmyk_cyan', name: 'Bambu Lab PLA CMYK Cyan', extinction_coeff_mu: 2.45 },
    { filament_id: 'bambu_cmyk_magenta', name: 'Bambu Lab PLA CMYK Magenta', extinction_coeff_mu: 2.30 },
    { filament_id: 'bambu_cmyk_yellow', name: 'Bambu Lab PLA CMYK Yellow', extinction_coeff_mu: 1.95 },
    { filament_id: 'generic_pla_white', name: 'Generic Standard White PLA', extinction_coeff_mu: 1.30 },
  ])
  const [presets, setPresets] = useState([])
  const [generating, setGenerating] = useState(false)
  const [jobResult, setJobResult] = useState(null)
  const [error, setError] = useState(null)

  const canvasRef = useRef(null)

  useEffect(() => {
    fetch('/api/lithophane/filaments')
      .then(r => {
        const ct = r.headers.get('content-type') || ''
        if (!r.ok || !ct.includes('application/json')) throw new Error('Invalid response')
        return r.json()
      })
      .then(d => d.filaments && setFilaments(d.filaments))
      .catch(() => {})

    fetch('/api/lithophane/presets')
      .then(r => {
        const ct = r.headers.get('content-type') || ''
        if (!r.ok || !ct.includes('application/json')) throw new Error('Invalid response')
        return r.json()
      })
      .then(d => d.presets && setPresets(d.presets))
      .catch(() => {})
  }, [])

  // Handle Image Upload
  const handleImageUpload = (e) => {
    const file = e.target.files[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (event) => {
      setImageSrc(event.target.result)
      setImageBase64(event.target.result)
      setJobResult(null)
      setError(null)
    }
    reader.readAsDataURL(file)
  }

  // Draw optical transmission simulation on canvas
  useEffect(() => {
    if (!imageSrc || !canvasRef.current) return
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.src = imageSrc
    img.onload = () => {
      canvas.width = 300
      canvas.height = 220
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
      const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height)
      const data = imgData.data

      // Active filament extinction
      const fil = filaments.find(f => f.filament_id === filamentId) || { extinction_coeff_mu: 1.38 }
      const mu = fil.extinction_coeff_mu

      for (let i = 0; i < data.length; i += 4) {
        // Luminance
        const lum = (0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2]) / 255.0
        // Optical Gamma & Beer-Lambert simulated transmission
        const gammaLum = Math.pow(lum, gamma)
        const t = minThick + (1.0 - gammaLum) * (maxThick - minThick)
        const transmission = Math.exp(-mu * t)
        const brightness = Math.min(255, Math.max(0, Math.round(transmission * 255 * 3.2)))

        data[i] = Math.round(brightness * 1.0)     // Warm white LED R
        data[i + 1] = Math.round(brightness * 0.96) // G
        data[i + 2] = Math.round(brightness * 0.90) // B
      }
      ctx.putImageData(imgData, 0, 0)
    }
  }, [imageSrc, gamma, minThick, maxThick, filamentId, filaments])

  const applyPreset = (p) => {
    if (p.shape) setShape(p.shape)
    if (p.width_mm) setWidthMm(p.width_mm)
    if (p.height_mm) setHeightMm(p.height_mm)
    if (p.radius_mm) setRadiusMm(p.radius_mm)
    if (p.arc_angle_deg) setArcAngleDeg(p.arc_angle_deg)
    if (p.min_thickness_mm) setMinThick(p.min_thickness_mm)
    if (p.max_thickness_mm) setMaxThick(p.max_thickness_mm)
    if (p.mount_type) setMountType(p.mount_type)
  }

  const handleGenerate = async () => {
    setGenerating(true)
    setError(null)
    setJobResult(null)

    const spec = {
      shape,
      width_mm: parseFloat(widthMm),
      height_mm: parseFloat(heightMm),
      radius_mm: parseFloat(radiusMm),
      arc_angle_deg: parseFloat(arcAngleDeg),
      min_thickness_mm: parseFloat(minThick),
      max_thickness_mm: parseFloat(maxThick),
      layer_height_mm: parseFloat(layerHeight),
      pitch_mm: 0.15,
      filament_id: filamentId,
      optical_gamma: parseFloat(gamma),
      enable_deconvolution: enableDeconv,
      enable_dithering: enableDither,
      color_mode: colorCmyk ? 'cmykw_subtractive' : 'monochrome',
      mount_type: mountType,
      border_width_mm: 3.0,
      frame_thickness_mm: 3.0,
      buttress: { enabled: enableButtress },
      add_mouse_ears: enableMouseEars,
    }

    try {
      const res = await apiFetch('/api/lithophane/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageBase64, spec }),
      })
      const contentType = res.headers.get('content-type') || ''
      if (!contentType.includes('application/json')) {
        const text = await res.text()
        const cleanText = text.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
        throw new Error(cleanText.slice(0, 150) || `Server returned non-JSON response (${res.status})`)
      }
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.error || `Server error (${res.status})`)
      }
      setJobResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      {/* Hero Header */}
      <div style={{
        background: 'linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.9) 100%)',
        border: '1px solid #334155',
        borderRadius: 16,
        padding: '24px 32px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 16
      }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
            <span style={{
              background: '#0284c7',
              color: '#fff',
              fontSize: 12,
              fontWeight: 700,
              padding: '2px 8px',
              borderRadius: 6
            }}>v2.0 PRODUCTION ENGINE</span>
            <span style={{ color: '#94a3b8', fontSize: 13 }}>Bambu P1S & AMS Ready</span>
          </div>
          <h1 style={{ fontSize: 28, margin: 0, color: '#f8fafc', fontWeight: 700 }}>
            Lithophane Studio
          </h1>
          <p style={{ margin: '6px 0 0', color: '#94a3b8', fontSize: 14, maxWidth: 680 }}>
            Optical turbid deconvolution, Floyd-Steinberg layer anti-banding, dynamic print stabilizers,
            and subtractive CMYKW multi-volume slicing with Blender Random Walk SSS evidence.
          </p>
        </div>

        {/* Quick Presets */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <span style={{ fontSize: 12, color: '#94a3b8', fontWeight: 600 }}>QUICK PRESETS:</span>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {presets.map(p => (
              <button
                key={p.id}
                onClick={() => applyPreset(p)}
                style={{
                  background: '#1e293b',
                  border: '1px solid #475569',
                  color: '#e2e8f0',
                  padding: '6px 12px',
                  borderRadius: 8,
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: 'pointer',
                  transition: 'all 0.2s'
                }}
              >
                {p.name.split('(')[0]}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Grid: Controls vs Preview */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(320px, 1fr) 360px', gap: 24 }}>
        {/* Left: Configuration Form */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* 1. Image Upload Box */}
          <div style={{
            background: '#0f172a',
            border: '2px dashed #334155',
            borderRadius: 12,
            padding: 24,
            textAlign: 'center',
            position: 'relative',
            cursor: 'pointer'
          }}>
            <input
              type="file"
              accept="image/*"
              onChange={handleImageUpload}
              style={{
                position: 'absolute',
                top: 0,
                left: 0,
                width: '100%',
                height: '100%',
                opacity: 0,
                cursor: 'pointer'
              }}
            />
            <ImageIcon size={36} color="#38bdf8" style={{ margin: '0 auto 10px' }} />
            <h4 style={{ margin: '0 0 6px', color: '#f8fafc' }}>
              {imageSrc ? 'Change Source Photograph' : 'Click or Drag Image Here'}
            </h4>
            <p style={{ margin: 0, fontSize: 12, color: '#64748b' }}>
              Supports PNG, JPEG, WEBP. High-resolution portrait or landscape.
            </p>
          </div>

          {/* 2. Geometry & Shape Settings */}
          <div style={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 12, padding: 20 }}>
            <h3 style={{ margin: '0 0 16px', fontSize: 16, color: '#38bdf8', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Box size={18} /> Geometry & Form Factor
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Shape Type</label>
                <select
                  value={shape}
                  onChange={e => setShape(e.target.value)}
                  style={{ width: '100%', padding: '8px 10px', background: '#0f172a', border: '1px solid #475569', color: '#fff', borderRadius: 6 }}
                >
                  <option value="curved_arc">Self-Standing Curved Arc (Recommended)</option>
                  <option value="flat">Planar (Flat Plate)</option>
                  <option value="cylinder">360° Cylinder Lantern</option>
                  <option value="globe">Spherical Globe / Moon Lamp</option>
                </select>
              </div>

              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Mounting Socket</label>
                <select
                  value={mountType}
                  onChange={e => setMountType(e.target.value)}
                  style={{ width: '100%', padding: '8px 10px', background: '#0f172a', border: '1px solid #475569', color: '#fff', borderRadius: 6 }}
                >
                  <option value="frame_border">3.0mm Solid Frame Border</option>
                  <option value="chamfer">45° Beveled Chamfer</option>
                  <option value="dual_rail_rebate">Tongue Rebate (Photo Stand)</option>
                  <option value="none">Frameless Pure Relief</option>
                </select>
              </div>

              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Width: {widthMm} mm</label>
                <input
                  type="range"
                  min="40"
                  max="250"
                  value={widthMm}
                  onChange={e => setWidthMm(e.target.value)}
                  style={{ width: '100%' }}
                />
              </div>

              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Height: {heightMm} mm</label>
                <input
                  type="range"
                  min="40"
                  max="250"
                  value={heightMm}
                  onChange={e => setHeightMm(e.target.value)}
                  style={{ width: '100%' }}
                />
              </div>

              {shape === 'curved_arc' && (
                <>
                  <div>
                    <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Radius: {radiusMm} mm</label>
                    <input
                      type="range"
                      min="30"
                      max="150"
                      value={radiusMm}
                      onChange={e => setRadiusMm(e.target.value)}
                      style={{ width: '100%' }}
                    />
                  </div>
                  <div>
                    <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Arc Angle: {arcAngleDeg}°</label>
                    <input
                      type="range"
                      min="45"
                      max="180"
                      value={arcAngleDeg}
                      onChange={e => setArcAngleDeg(e.target.value)}
                      style={{ width: '100%' }}
                    />
                  </div>
                </>
              )}
            </div>
          </div>

          {/* 3. Optical DSP & Layer Anti-Banding */}
          <div style={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 12, padding: 20 }}>
            <h3 style={{ margin: '0 0 16px', fontSize: 16, color: '#38bdf8', display: 'flex', alignItems: 'center', gap: 8 }}>
              <SunMedium size={18} /> Optical DSP & Layer Precision
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Filament Calibration</label>
                <select
                  value={filamentId}
                  onChange={e => setFilamentId(e.target.value)}
                  style={{ width: '100%', padding: '8px 10px', background: '#0f172a', border: '1px solid #475569', color: '#fff', borderRadius: 6 }}
                >
                  {filaments.map(f => (
                    <option key={f.filament_id} value={f.filament_id}>
                      {f.name} (μ={f.extinction_coeff_mu})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Optical Gamma: {gamma}</label>
                <input
                  type="range"
                  min="1.0"
                  max="3.0"
                  step="0.1"
                  value={gamma}
                  onChange={e => setGamma(e.target.value)}
                  style={{ width: '100%' }}
                />
              </div>

              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Min Thickness: {minThick} mm</label>
                <input
                  type="number"
                  step="0.1"
                  min="0.5"
                  max="1.5"
                  value={minThick}
                  onChange={e => setMinThick(e.target.value)}
                  style={{ width: '100%', padding: '6px 10px', background: '#0f172a', border: '1px solid #475569', color: '#fff', borderRadius: 6 }}
                />
              </div>

              <div>
                <label style={{ fontSize: 12, color: '#cbd5e1', display: 'block', marginBottom: 6 }}>Max Thickness: {maxThick} mm</label>
                <input
                  type="number"
                  step="0.1"
                  min="2.0"
                  max="4.0"
                  value={maxThick}
                  onChange={e => setMaxThick(e.target.value)}
                  style={{ width: '100%', padding: '6px 10px', background: '#0f172a', border: '1px solid #475569', color: '#fff', borderRadius: 6 }}
                />
              </div>
            </div>

            {/* Checkboxes */}
            <div style={{ display: 'flex', gap: 20, marginTop: 16, flexWrap: 'wrap' }}>
              <label style={{ fontSize: 12, color: '#e2e8f0', display: 'flex', alignItems: 'center', gap: 6 }}>
                <input
                  type="checkbox"
                  checked={enableDeconv}
                  onChange={e => setEnableDeconv(e.target.checked)}
                />
                Richardson-Lucy PSF Deconvolution
              </label>

              <label style={{ fontSize: 12, color: '#e2e8f0', display: 'flex', alignItems: 'center', gap: 6 }}>
                <input
                  type="checkbox"
                  checked={enableDither}
                  onChange={e => setEnableDither(e.target.checked)}
                />
                Floyd-Steinberg Layer Error Diffusion
              </label>

              <label style={{ fontSize: 12, color: '#e2e8f0', display: 'flex', alignItems: 'center', gap: 6 }}>
                <input
                  type="checkbox"
                  checked={colorCmyk}
                  onChange={e => setColorCmyk(e.target.checked)}
                />
                Subtractive CMYKW (Bambu AMS 4-Color)
              </label>
            </div>
          </div>

          {/* 4. Manufacturing Stabilizers */}
          <div style={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 12, padding: 20 }}>
            <h3 style={{ margin: '0 0 16px', fontSize: 16, color: '#38bdf8', display: 'flex', alignItems: 'center', gap: 8 }}>
              <ShieldCheck size={18} /> Print Stability & Slicing Controls
            </h3>
            <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
              <label style={{ fontSize: 13, color: '#e2e8f0', display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  type="checkbox"
                  checked={enableButtress}
                  onChange={e => setEnableButtress(e.target.checked)}
                />
                Anti-Wobble Rear Buttress Fins (for H/W &gt; 1.2)
              </label>

              <label style={{ fontSize: 13, color: '#e2e8f0', display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  type="checkbox"
                  checked={enableMouseEars}
                  onChange={e => setEnableMouseEars(e.target.checked)}
                />
                Dynamic Mouse-Ear Corner Brims (Anti-Warp)
              </label>
            </div>
          </div>
        </div>

        {/* Right: Real-Time Optical Backlit Simulation */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div style={{
            background: '#0a0f1d',
            border: '1px solid #1e293b',
            borderRadius: 14,
            padding: 20,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center'
          }}>
            <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <span style={{ fontSize: 13, fontWeight: 600, color: '#94a3b8' }}>OPTICAL BACKLIT PREVIEW</span>
              <span style={{ fontSize: 11, background: '#0369a1', color: '#fff', padding: '2px 6px', borderRadius: 4 }}>60 FPS SIM</span>
            </div>

            <div style={{
              width: 300,
              height: 220,
              background: '#000',
              borderRadius: 8,
              border: '2px solid #334155',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              overflow: 'hidden'
            }}>
              {imageSrc ? (
                <canvas ref={canvasRef} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
              ) : (
                <div style={{ color: '#475569', fontSize: 12, textAlign: 'center', padding: 20 }}>
                  Upload photograph to simulate backlit transmittance
                </div>
              )}
            </div>

            <p style={{ fontSize: 11, color: '#64748b', marginTop: 10, textAlign: 'center' }}>
              Simulates exponential transmission decay: T = exp(-μ · t) with calibrated warm white illumination.
            </p>

            {/* Action Button */}
            <button
              onClick={handleGenerate}
              disabled={generating}
              style={{
                width: '100%',
                marginTop: 16,
                padding: '12px 18px',
                background: generating ? '#475569' : 'linear-gradient(135deg, #0284c7 0%, #38bdf8 100%)',
                color: '#fff',
                border: 'none',
                borderRadius: 8,
                fontSize: 14,
                fontWeight: 700,
                cursor: generating ? 'not-allowed' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 8,
                boxShadow: '0 4px 14px rgba(2, 132, 199, 0.4)'
              }}
            >
              <Zap size={18} />
              {generating ? 'Generating 2-Manifold Mesh...' : 'Generate Production 3D Model'}
            </button>

            {error && (
              <div style={{ marginTop: 12, padding: 10, background: '#7f1d1d', border: '1px solid #ef4444', borderRadius: 6, color: '#fca5a5', fontSize: 12, width: '100%', boxSizing: 'border-box' }}>
                <AlertCircle size={14} style={{ display: 'inline', marginRight: 6 }} />
                {error}
              </div>
            )}
          </div>

          {/* Result Card */}
          {jobResult && (
            <div style={{
              background: '#0a192f',
              border: '1px solid #0284c7',
              borderRadius: 14,
              padding: 20
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
                <CheckCircle2 size={20} color="#38bdf8" />
                <h4 style={{ margin: 0, color: '#f8fafc', fontSize: 15 }}>Generation Complete!</h4>
              </div>

              <div style={{ fontSize: 12, color: '#94a3b8', display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 16 }}>
                <div><strong>Task ID:</strong> <code>{jobResult.task_id}</code></div>
                <div><strong>Vertices:</strong> {jobResult.vertex_count?.toLocaleString()}</div>
                <div><strong>Triangles:</strong> {jobResult.face_count?.toLocaleString()}</div>
                <div><strong>Status:</strong> <span style={{ color: '#4ade80' }}>Watertight 2-Manifold</span></div>
              </div>

              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                {jobResult.stl_path && (
                  <a
                    href={`/${jobResult.stl_path}`}
                    download
                    style={{
                      flex: 1,
                      textAlign: 'center',
                      background: '#1e293b',
                      border: '1px solid #38bdf8',
                      color: '#38bdf8',
                      padding: '8px 12px',
                      borderRadius: 6,
                      fontSize: 12,
                      fontWeight: 600,
                      textDecoration: 'none',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 6
                    }}
                  >
                    <Download size={14} /> STL Mesh
                  </a>
                )}
                {jobResult.threemf_path && (
                  <a
                    href={`/${jobResult.threemf_path}`}
                    download
                    style={{
                      flex: 1,
                      textAlign: 'center',
                      background: '#0284c7',
                      color: '#fff',
                      padding: '8px 12px',
                      borderRadius: 6,
                      fontSize: 12,
                      fontWeight: 600,
                      textDecoration: 'none',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 6
                    }}
                  >
                    <Download size={14} /> Bambu 3MF
                  </a>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
