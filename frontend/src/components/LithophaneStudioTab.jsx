import React, { useEffect, useMemo, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, Download, Image as ImageIcon, ShieldCheck, SunMedium, Zap } from 'lucide-react'
import { apiFetch } from '../api'
import { buildLithophaneSpec, JOYVISION_ADAPTER_ID, selectLampAdapter } from '../lithophaneAdapter'
import { clearLithophaneDraft, loadLithophaneDraft, saveLithophaneDraft } from '../lithophaneStorage'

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
  const [radiusMm, setRadiusMm] = useState(60)
  const [experimentalShapes, setExperimentalShapes] = useState(false)
  const [adaptiveMaxThicknessError, setAdaptiveMaxThicknessError] = useState('')
  const [minThick, setMinThick] = useState(0.8)
  const [maxThick, setMaxThick] = useState(3)
  const [layerHeight, setLayerHeight] = useState(0.08)
  const [pitchMm, setPitchMm] = useState(0.25)
  const [borderWidth, setBorderWidth] = useState(3)
  const [filamentId, setFilamentId] = useState('generic_lithophane_pla_white')
  const [gamma, setGamma] = useState(2)
  const [photoTreatment, setPhotoTreatment] = useState('neutral')
  const [exposureEv, setExposureEv] = useState(0)
  const [blackPoint, setBlackPoint] = useState(0)
  const [whitePoint, setWhitePoint] = useState(1)
  const [toneGamma, setToneGamma] = useState(1)
  const [aspectMode, setAspectMode] = useState('preserve')
  const [rotationDeg, setRotationDeg] = useState(0)
  const [mirrorHorizontal, setMirrorHorizontal] = useState(false)
  const [enableDeconv, setEnableDeconv] = useState(false)
  const [enableDither, setEnableDither] = useState(false)
  const [verifyBlender, setVerifyBlender] = useState(false)
  const [calibrationProfile, setCalibrationProfile] = useState(null)
  const [calThickness, setCalThickness] = useState('0.6,0.909,1.218,1.527,1.836,2.145,2.455,2.764,3.073,3.382,3.691,4.0')
  const [calReadings, setCalReadings] = useState('')
  const [calDark, setCalDark] = useState('0')
  const [calOpen, setCalOpen] = useState('')
  const [calPrinter, setCalPrinter] = useState('')
  const [calMaterial, setCalMaterial] = useState('White PLA')
  const [calLight, setCalLight] = useState('')
  const [calDiffuser, setCalDiffuser] = useState('')
  const [calNozzle, setCalNozzle] = useState('0.4')
  const [calExtrusion, setCalExtrusion] = useState('0.45')
  const [calFlow, setCalFlow] = useState('1.0')
  const [calOrientation, setCalOrientation] = useState('upright')
  const [calCrossSection, setCalCrossSection] = useState('solid')
  const [printerX, setPrinterX] = useState('')
  const [printerY, setPrinterY] = useState('')
  const [printerZ, setPrinterZ] = useState('')
  const [brimWidth, setBrimWidth] = useState('0')
  const [nozzleDiameter, setNozzleDiameter] = useState('0.4')
  const [mountType, setMountType] = useState('frame_border')
  const [lampAdapterId, setLampAdapterId] = useState(null)
  const [activePreset, setActivePreset] = useState('portrait_classic_90x120')
  const [token, setToken] = useState(() => window.localStorage.getItem('blender_core_token') || '')
  const [filaments, setFilaments] = useState([])
  const [presets, setPresets] = useState([])
  const [catalogError, setCatalogError] = useState(null)
  const [generating, setGenerating] = useState(false)
  const [jobStage, setJobStage] = useState(null)
  const [jobResult, setJobResult] = useState(null)
  const [batchRows, setBatchRows] = useState([])
  const [batchRunning, setBatchRunning] = useState(false)
  const [slicers, setSlicers] = useState([])
  const [selectedSlicer, setSelectedSlicer] = useState('')
  const [slicerProfiles, setSlicerProfiles] = useState({})
  const [slicerAudit, setSlicerAudit] = useState(null)
  const [slicerAuditing, setSlicerAuditing] = useState(false)
  const [standThickness, setStandThickness] = useState('')
  const [standClearance, setStandClearance] = useState('0.5')
  const [standDepth, setStandDepth] = useState('45')
  const [ledDistance, setLedDistance] = useState('')
  const [diffuserDescription, setDiffuserDescription] = useState('')
  const [lowVoltageSupply, setLowVoltageSupply] = useState('')
  const [lightboxPlan, setLightboxPlan] = useState(null)
  const [colorStudy, setColorStudy] = useState(null)
  const [finalPreviewUrl, setFinalPreviewUrl] = useState(null)
  const [grayPreviewUrl, setGrayPreviewUrl] = useState(null)
  const [heatmapUrl, setHeatmapUrl] = useState(null)
  const [reliefUrl, setReliefUrl] = useState(null)
  const [previewMode, setPreviewMode] = useState('backlit')
  const [error, setError] = useState(null)
  const [projectNotice, setProjectNotice] = useState(null)
  const [recoveryDraft, setRecoveryDraft] = useState(null)
  const [draftReady, setDraftReady] = useState(false)
  const canvasRef = useRef(null)
  const requestIdRef = useRef(0)
  const activeJobIdRef = useRef(null)
  const batchFilesRef = useRef([])
  const batchCancelRef = useRef(false)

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
  const advancedShape = !['flat', 'curved_arc'].includes(shape)
  const resourceEstimate = useMemo(() => {
    const width = Number(widthMm), height = Number(heightMm), pitch = Number(pitchMm)
    const border = mountType === 'frame_border' ? Number(borderWidth) : 0
    if (![width, height, pitch, border].every(Number.isFinite) || width <= 0 || height <= 0 || pitch <= 0 || border < 0) return null
    const cols = Math.ceil(width / pitch) + 1 + 2 * Math.ceil(border / pitch)
    const rows = Math.ceil(height / pitch) + 1 + 2 * Math.ceil(border / pitch)
    const points = cols * rows
    const triangles = 4 * (cols - 1) * (rows - 1) + 4 * (cols + rows - 2)
    return { points, triangles, stlMb: (84 + 50 * triangles) / 1_000_000 }
  }, [widthMm, heightMm, pitchMm, borderWidth, mountType])
  const sourceEstimate = useMemo(() => {
    if (!imageInfo || !resourceEstimate) return null
    const turned = rotationDeg === 90 || rotationDeg === 270
    const sourceWidth = turned ? imageInfo.height : imageInfo.width
    const sourceHeight = turned ? imageInfo.width : imageInfo.height
    const scales = [Number(widthMm) / sourceWidth, Number(heightMm) / sourceHeight]
    const scale = aspectMode === 'crop' ? Math.max(...scales) : Math.min(...scales)
    if (!Number.isFinite(scale) || scale <= 0) return null
    return { pixelsPerMm: 1 / scale, upsampleRatio: scale / Number(pitchMm) }
  }, [imageInfo, resourceEstimate, rotationDeg, widthMm, heightMm, aspectMode, pitchMm])

  // A response belongs only to the photograph and settings that produced it.
  useEffect(() => {
    requestIdRef.current += 1
    setGenerating(false)
    setJobStage(null)
    setJobResult(null)
    setColorStudy(null)
    setSlicerAudit(null)
    setFinalPreviewUrl(null)
    setGrayPreviewUrl(null)
    setHeatmapUrl(null)
    setReliefUrl(null)
    setError(null)
  }, [imageBase64, shape, widthMm, heightMm, arcAngleDeg, radiusMm, adaptiveMaxThicknessError, experimentalShapes, minThick, maxThick,
    layerHeight, pitchMm, borderWidth, filamentId, gamma, photoTreatment, exposureEv, blackPoint, whitePoint, toneGamma,
    aspectMode, rotationDeg, mirrorHorizontal,
    enableDeconv, enableDither, verifyBlender, mountType, lampAdapterId, activePreset, calibrationProfile,
    printerX, printerY, printerZ, brimWidth, nozzleDiameter])

  useEffect(() => () => { requestIdRef.current += 1 }, [])

  useEffect(() => {
    const jobId = window.localStorage.getItem('lithophane_active_job')
    if (!jobId) return undefined
    let mounted = true
    const requestId = requestIdRef.current
    activeJobIdRef.current = jobId
    setGenerating(true)
    const recover = async () => {
      try {
        while (mounted && requestId === requestIdRef.current) {
          const response = await apiFetch(`/api/lithophane/jobs/${jobId}`)
          const state = await response.json()
          if (!response.ok) throw new Error(state.error || 'Previous job status is unavailable')
          if (!mounted || requestId !== requestIdRef.current) break
          setJobStage(state.stage)
          if (state.status === 'COMPLETED') {
            setJobResult(state.result)
            break
          }
          if (!['QUEUED', 'RUNNING', 'CANCELING'].includes(state.status)) {
            setError(state.error || `Previous job ${state.status.toLowerCase()}`)
            break
          }
          await new Promise(resolve => setTimeout(resolve, 1000))
        }
      } catch (err) {
        if (mounted && requestId === requestIdRef.current) setError(err.message)
      } finally {
        if (mounted && requestId === requestIdRef.current) {
          setGenerating(false)
          activeJobIdRef.current = null
          window.localStorage.removeItem('lithophane_active_job')
        }
      }
    }
    recover()
    return () => { mounted = false }
  }, [])

  useEffect(() => {
    loadLithophaneDraft()
      .then(draft => { if (draft) setRecoveryDraft(draft); else setDraftReady(true) })
      .catch(() => setDraftReady(true))
  }, [])

  useEffect(() => {
    if (!draftReady || !imageBase64) return undefined
    const timer = setTimeout(() => {
      saveLithophaneDraft({ image: imageBase64, spec: currentSpec(), savedAt: new Date().toISOString() })
        .catch(() => setProjectNotice('Automatic local recovery is unavailable; download a project backup.'))
    }, 1000)
    return () => clearTimeout(timer)
  }, [draftReady, imageBase64, shape, widthMm, heightMm, arcAngleDeg, radiusMm, adaptiveMaxThicknessError, minThick, maxThick,
    layerHeight, pitchMm, borderWidth, filamentId, gamma, photoTreatment, exposureEv, blackPoint, whitePoint, toneGamma,
    aspectMode, rotationDeg, mirrorHorizontal,
    enableDeconv, enableDither, mountType, lampAdapterId, activePreset, calibrationProfile,
    printerX, printerY, printerZ, brimWidth, nozzleDiameter])

  useEffect(() => {
    const kinds = ['backlit_thickness_preview', 'normalized_grayscale', 'thickness_heatmap', 'neutral_relief_shading']
    const artifacts = kinds.map(kind => jobResult?.artifacts?.find(item => item.kind === kind))
    if (artifacts.some(item => !item)) {
      setFinalPreviewUrl(null)
      setGrayPreviewUrl(null)
      setHeatmapUrl(null)
      setReliefUrl(null)
      return undefined
    }
    const controller = new AbortController()
    const objectUrls = []
    Promise.all(artifacts.map(async artifact => {
      const response = await apiFetch(`/${artifact.path}`, { signal: controller.signal })
      if (!response.ok) throw new Error(`Preview download failed (HTTP ${response.status})`)
      return response.blob()
    }))
      .then(blobs => {
        if (!controller.signal.aborted) {
          blobs.forEach(blob => objectUrls.push(URL.createObjectURL(blob)))
          setFinalPreviewUrl(objectUrls[0])
          setGrayPreviewUrl(objectUrls[1])
          setHeatmapUrl(objectUrls[2])
          setReliefUrl(objectUrls[3])
        }
      })
      .catch(err => { if (!controller.signal.aborted) setError(err.message) })
    return () => {
      controller.abort()
      objectUrls.forEach(url => URL.revokeObjectURL(url))
    }
  }, [jobResult])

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

  useEffect(() => {
    fetch('/api/lithophane/slicers')
      .then(response => response.ok ? response.json() : { slicers: [] })
      .then(data => {
        const installed = (data.slicers || []).filter(slicer => slicer.available)
        setSlicers(installed)
        setSelectedSlicer(installed[0]?.id || '')
      })
      .catch(() => setSlicers([]))
  }, [])

  const handleImageUpload = event => {
    const file = event.target.files?.[0]
    if (!file) return
    if (file.size > 24 * 1024 * 1024) {
      setError('Choose a photograph smaller than 24 MiB.')
      return
    }
    setRecoveryDraft(null)
    setDraftReady(true)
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
      const quarterTurn = rotationDeg === 90 || rotationDeg === 270
      const orientedWidth = quarterTurn ? image.naturalHeight : image.naturalWidth
      const orientedHeight = quarterTurn ? image.naturalWidth : image.naturalHeight
      const sr = orientedWidth / orientedHeight
      const tr = canvas.width / canvas.height
      const fillWidth = (aspectMode === 'crop') === (sr < tr)
      const dw = fillWidth ? canvas.width : canvas.height * sr
      const dh = fillWidth ? canvas.width / sr : canvas.height
      const scale = dw / orientedWidth
      ctx.save()
      ctx.translate(canvas.width / 2, canvas.height / 2)
      ctx.scale(mirrorHorizontal ? -1 : 1, 1)
      ctx.rotate(rotationDeg * Math.PI / 180)
      ctx.drawImage(image, -image.naturalWidth * scale / 2, -image.naturalHeight * scale / 2, image.naturalWidth * scale, image.naturalHeight * scale)
      ctx.restore()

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
        const exposed = Math.max(0, Math.min(1, lum * Math.pow(2, Number(exposureEv))))
        const adjusted = Math.pow(Math.max(0, Math.min(1, (exposed - Number(blackPoint)) / (Number(whitePoint) - Number(blackPoint)))), Number(toneGamma))
        const target = transmissionMin + Math.pow(adjusted, Number(gamma)) * (transmissionMax - transmissionMin)
        const thickness = -Math.log(target) / mu
        const transmission = Math.exp(-mu * thickness)
        const brightness = Math.round(255 * (transmission - transmissionMin) / (transmissionMax - transmissionMin))
        data[i] = brightness
        data[i + 1] = brightness
        data[i + 2] = brightness
      }
      ctx.putImageData(pixels, 0, 0)
    }
  }, [imageSrc, aspectMode, rotationDeg, mirrorHorizontal, gamma, photoTreatment, exposureEv, blackPoint, whitePoint, toneGamma, minThick, maxThick, selectedFilament, finalPreviewUrl])

  const applyPreset = preset => {
    if (!preset?.spec) return
    const s = preset.spec
    setShape(s.shape)
    setWidthMm(s.width_mm)
    setHeightMm(s.height_mm)
    setArcAngleDeg(s.arc_angle_deg)
    setRadiusMm(s.radius_mm ?? 60)
    setAdaptiveMaxThicknessError(s.adaptive_max_thickness_error_mm ?? '')
    setExperimentalShapes(!['flat', 'curved_arc'].includes(s.shape))
    setMinThick(s.min_thickness_mm)
    setMaxThick(s.max_thickness_mm)
    setLayerHeight(s.layer_height_mm)
    setPitchMm(s.pitch_mm)
    setFilamentId(s.filament_id)
    setGamma(s.optical_gamma)
    setPhotoTreatment(s.photo_treatment ?? 'neutral')
    setExposureEv(s.exposure_ev ?? 0)
    setBlackPoint(s.black_point ?? 0)
    setWhitePoint(s.white_point ?? 1)
    setToneGamma(s.tone_gamma ?? 1)
    setAspectMode(s.aspect_mode)
    setRotationDeg(s.rotation_deg ?? 0)
    setMirrorHorizontal(Boolean(s.mirror_horizontal))
    setEnableDeconv(Boolean(s.enable_deconvolution))
    setEnableDither(Boolean(s.enable_dithering))
    setCalibrationProfile(s.calibration_profile || null)
    setMountType(s.mount_type)
    setBorderWidth(s.border_width_mm)
    setLampAdapterId(s.lamp_adapter_id || null)
    setPrinterX(s.printer_volume_mm?.x ?? '')
    setPrinterY(s.printer_volume_mm?.y ?? '')
    setPrinterZ(s.printer_volume_mm?.z ?? '')
    setBrimWidth(s.brim_width_mm ?? 0)
    setNozzleDiameter(s.nozzle_diameter_mm ?? 0.4)
    setActivePreset(preset.id)
    setJobResult(null)
    setError(null)
  }

  const choosePhotoTreatment = treatment => {
    if (treatment === 'custom') {
      setPhotoTreatment('custom')
      return
    }
    const recipes = {
      neutral: [0, 0, 1, 1],
      portrait: [0, 0, 1, 0.9],
      landscape: [0, 0.02, 0.98, 1.05],
      low_light: [0.5, 0, 1, 0.9],
      line_art: [0, 0.1, 0.9, 1],
    }
    const [exposure, black, white, curve] = recipes[treatment]
    setPhotoTreatment(treatment)
    setExposureEv(exposure)
    setBlackPoint(black)
    setWhitePoint(white)
    setToneGamma(curve)
    setActivePreset(null)
  }

  const changeLampAdapter = adapterId => {
    const s = selectLampAdapter({
      shape, widthMm, heightMm, arcAngleDeg, minThick, maxThick, pitchMm,
      mountType, borderWidth,
    }, adapterId)
    setLampAdapterId(s.lampAdapterId)
    if (s.lampAdapterId) setVerifyBlender(true)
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

  const downloadArtifact = async artifactPath => {
    try {
      const response = await apiFetch(`/${artifactPath}`)
      if (!response.ok) throw new Error(response.status === 401 ? 'Save the dashboard token before downloading.' : `Download failed (HTTP ${response.status}).`)
      const objectUrl = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = objectUrl
      anchor.download = artifactPath.split('/').pop()
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (err) {
      setError(err.message)
    }
  }

  const downloadJson = (value, filename) => {
    const objectUrl = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }))
    const anchor = document.createElement('a')
    anchor.href = objectUrl
    anchor.download = filename
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
  }

  const openInSlicer = async () => {
    if (!jobResult?.task_id || !selectedSlicer) return
    try {
      const response = await apiFetch(`/api/lithophane/jobs/${jobResult.task_id}/open-in-slicer`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slicer_id: selectedSlicer }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.error || 'Slicer handoff failed')
      setProjectNotice('Model opened in the installed slicer. Inspect scale, layers, and brim there before printing.')
    } catch (err) {
      setError(err.message)
    }
  }

  const loadSlicerProfile = (kind, event) => {
    const file = event.target.files?.[0]
    if (!file) return
    if (file.size > 1024 * 1024) {
      setError('Each full slicer profile must be below 1 MiB.')
      return
    }
    file.text().then(text => {
      const profile = JSON.parse(text)
      if (!profile || Array.isArray(profile) || typeof profile !== 'object') throw new Error('Profile must be a JSON object')
      setSlicerProfiles(current => ({ ...current, [kind]: profile }))
    }).catch(err => setError(`${kind} profile: ${err.message}`))
  }

  const runSlicerAudit = async () => {
    if (!jobResult?.task_id) return
    const requestId = requestIdRef.current
    setSlicerAuditing(true)
    setError(null)
    try {
      const response = await apiFetch(`/api/lithophane/jobs/${jobResult.task_id}/verify-bambu-slice`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profiles: slicerProfiles }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.error || 'Local slicer run failed')
      if (requestId === requestIdRef.current) setSlicerAudit(body)
    } catch (err) {
      if (requestId === requestIdRef.current) setError(err.message)
    } finally {
      setSlicerAuditing(false)
    }
  }

  const downloadStand = async () => {
    try {
      if (!standThickness) throw new Error('Enter the measured panel thickness before making a stand.')
      const response = await apiFetch('/api/lithophane/stand', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ panel_width_mm: Number(outerWidth), measured_thickness_mm: Number(standThickness),
          total_clearance_mm: Number(standClearance), depth_mm: Number(standDepth) }),
      })
      if (!response.ok) {
        const body = await response.json()
        throw new Error(body.error || 'Stand could not be generated')
      }
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = 'lithophane-stand-unverified-fit.stl'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setProjectNotice('Stand STL downloaded. Print a slot coupon and check stability with the real panel.')
    } catch (err) {
      setError(err.message)
    }
  }

  const createLightboxPlan = async () => {
    try {
      const response = await apiFetch('/api/lithophane/lightbox-plan', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ led_to_panel_mm: Number(ledDistance), diffuser: diffuserDescription,
          low_voltage_supply: lowVoltageSupply }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.error || 'Lightbox plan could not be created')
      setLightboxPlan(body)
    } catch (err) {
      setError(err.message)
    }
  }

  const runColorStudy = async () => {
    if (!imageBase64) return
    const requestId = requestIdRef.current
    try {
      const response = await apiFetch('/api/lithophane/color-study', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageBase64, spec: currentSpec() }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.error || 'Color study failed')
      if (requestId === requestIdRef.current) setColorStudy(body)
    } catch (err) {
      if (requestId === requestIdRef.current) setError(err.message)
    }
  }

  const currentSpec = () => buildLithophaneSpec({
    activePreset, shape, widthMm, heightMm, arcAngleDeg, radiusMm, adaptiveMaxThicknessError, minThick, maxThick,
    layerHeight, pitchMm, filamentId, gamma, aspectMode, enableDeconv,
    enableDither, mountType, borderWidth, lampAdapterId, rotationDeg, mirrorHorizontal, calibrationProfile,
    photoTreatment, exposureEv, blackPoint, whitePoint, toneGamma,
    printerVolume: printerX || printerY || printerZ ? { x: Number(printerX), y: Number(printerY), z: Number(printerZ) } : null,
    brimWidth, nozzleDiameter,
  })

  const handleSaveProject = async () => {
    if (!imageBase64) {
      setError('Choose a photograph before saving an editable project.')
      return
    }
    try {
      const response = await apiFetch('/api/lithophane/projects/export', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageBase64, spec: currentSpec(), include_source: true }),
      })
      if (!response.ok) {
        const body = await response.json()
        throw new Error(body.error || 'Project save failed')
      }
      const url = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = 'lithophane-project.litho'
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setProjectNotice('Editable project saved with your photograph and settings.')
    } catch (err) {
      setError(err.message)
    }
  }

  const handleOpenProject = async event => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    try {
      const encoded = await new Promise((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(reader.result)
        reader.onerror = () => reject(new Error('Project file could not be read'))
        reader.readAsDataURL(file)
      })
      const response = await apiFetch('/api/lithophane/projects/import', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ archive: encoded }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || 'Project open failed')
      const s = data.spec
      setShape(s.shape)
      setWidthMm(s.width_mm)
      setHeightMm(s.height_mm)
      setArcAngleDeg(s.arc_angle_deg)
      setRadiusMm(s.radius_mm ?? 60)
      setAdaptiveMaxThicknessError(s.adaptive_max_thickness_error_mm ?? '')
      setExperimentalShapes(!['flat', 'curved_arc'].includes(s.shape))
      setMinThick(s.min_thickness_mm)
      setMaxThick(s.max_thickness_mm)
      setLayerHeight(s.layer_height_mm)
      setPitchMm(s.pitch_mm)
      setFilamentId(s.filament_id)
      setGamma(s.optical_gamma)
      setPhotoTreatment(s.photo_treatment ?? 'neutral')
      setExposureEv(s.exposure_ev ?? 0)
      setBlackPoint(s.black_point ?? 0)
      setWhitePoint(s.white_point ?? 1)
      setToneGamma(s.tone_gamma ?? 1)
      setAspectMode(s.aspect_mode)
      setRotationDeg(s.rotation_deg ?? 0)
      setMirrorHorizontal(Boolean(s.mirror_horizontal))
      setEnableDeconv(Boolean(s.enable_deconvolution))
      setEnableDither(Boolean(s.enable_dithering))
      setCalibrationProfile(s.calibration_profile || null)
      setMountType(s.mount_type)
      setBorderWidth(s.border_width_mm)
      setLampAdapterId(s.lamp_adapter_id || null)
      setPrinterX(s.printer_volume_mm?.x ?? '')
      setPrinterY(s.printer_volume_mm?.y ?? '')
      setPrinterZ(s.printer_volume_mm?.z ?? '')
      setBrimWidth(s.brim_width_mm ?? 0)
      setNozzleDiameter(s.nozzle_diameter_mm ?? 0.4)
      setActivePreset(null)
      const source = data.image || data.normalized_preview
      setImageSrc(source)
      setImageBase64(data.image || null)
      const probe = new Image()
      probe.onload = () => setImageInfo({ name: file.name, width: probe.naturalWidth, height: probe.naturalHeight })
      probe.src = source
      setProjectNotice(data.source_included ? 'Editable project opened.' : 'This backup omits the source photograph; add it to generate a new model.')
      setRecoveryDraft(null)
      setDraftReady(true)
      setError(null)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleRestoreDraft = () => {
    if (!recoveryDraft) return
    const s = recoveryDraft.spec
    setShape(s.shape)
    setWidthMm(s.width_mm)
    setHeightMm(s.height_mm)
    setArcAngleDeg(s.arc_angle_deg)
    setRadiusMm(s.radius_mm ?? 60)
    setAdaptiveMaxThicknessError(s.adaptive_max_thickness_error_mm ?? '')
    setExperimentalShapes(!['flat', 'curved_arc'].includes(s.shape))
    setMinThick(s.min_thickness_mm)
    setMaxThick(s.max_thickness_mm)
    setLayerHeight(s.layer_height_mm)
    setPitchMm(s.pitch_mm)
    setFilamentId(s.filament_id)
    setGamma(s.optical_gamma)
    setPhotoTreatment(s.photo_treatment ?? 'neutral')
    setExposureEv(s.exposure_ev ?? 0)
    setBlackPoint(s.black_point ?? 0)
    setWhitePoint(s.white_point ?? 1)
    setToneGamma(s.tone_gamma ?? 1)
    setAspectMode(s.aspect_mode)
    setRotationDeg(s.rotation_deg ?? 0)
    setMirrorHorizontal(Boolean(s.mirror_horizontal))
    setEnableDeconv(Boolean(s.enable_deconvolution))
    setEnableDither(Boolean(s.enable_dithering))
    setCalibrationProfile(s.calibration_profile || null)
    setMountType(s.mount_type)
    setBorderWidth(s.border_width_mm)
    setLampAdapterId(s.lamp_adapter_id || null)
    setPrinterX(s.printer_volume_mm?.x ?? '')
    setPrinterY(s.printer_volume_mm?.y ?? '')
    setPrinterZ(s.printer_volume_mm?.z ?? '')
    setBrimWidth(s.brim_width_mm ?? 0)
    setNozzleDiameter(s.nozzle_diameter_mm ?? 0.4)
    setActivePreset(null)
    setImageSrc(recoveryDraft.image)
    setImageBase64(recoveryDraft.image)
    const probe = new Image()
    probe.onload = () => setImageInfo({ name: 'Recovered photograph', width: probe.naturalWidth, height: probe.naturalHeight })
    probe.src = recoveryDraft.image
    setRecoveryDraft(null)
    setDraftReady(true)
    setProjectNotice('Last local draft restored. Download a project backup for durable storage.')
  }

  const handleDiscardDraft = async () => {
    await clearLithophaneDraft().catch(() => {})
    setRecoveryDraft(null)
    setDraftReady(true)
  }

  const downloadCalibrationCoupon = async kind => {
    try {
      const url = kind === 'transmission' ? '/api/lithophane/calibration/coupon' : '/api/lithophane/calibration/tone-coupon'
      const response = await apiFetch(url, kind === 'tone' ? {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ spec: currentSpec() }),
      } : {})
      if (!response.ok) {
        const body = await response.json()
        throw new Error(body.error || 'Coupon download failed')
      }
      const objectUrl = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = objectUrl
      anchor.download = kind === 'transmission' ? 'transmission-coupon.stl' : 'tone-verification-coupon.stl'
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    } catch (err) {
      setError(err.message)
    }
  }

  const fitCalibration = async () => {
    try {
      const thickness = calThickness.split(',').map(value => Number(value.trim()))
      const readings = calReadings.split(';').map(group => group.split(',').map(value => Number(value.trim())))
      const response = await apiFetch('/api/lithophane/calibration/solve', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          measured_thickness_mm: thickness,
          light_readings: readings,
          dark_reference: Number(calDark), open_reference: Number(calOpen),
          process: {
            material: calMaterial, printer: calPrinter,
            nozzle_mm: Number(calNozzle), extrusion_width_mm: Number(calExtrusion),
            layer_height_mm: Number(layerHeight), orientation: calOrientation,
            solid_cross_section: calCrossSection, flow_multiplier: Number(calFlow),
            light: calLight, diffuser: calDiffuser,
          },
        }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(body.error || 'Calibration could not be fitted')
      setCalibrationProfile(body.profile)
      setProjectNotice('Measured transmission curve applied. Print the tone coupon before relying on it for a full panel.')
      setError(null)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleGenerate = async () => {
    if (!imageBase64) {
      setError('Upload a photograph before generating a model.')
      return
    }
    const requestId = ++requestIdRef.current
    setGenerating(true)
    setJobStage('queued')
    setError(null)
    setJobResult(null)
    try {
      const spec = currentSpec()
      const response = await apiFetch('/api/lithophane/jobs', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageBase64, spec, verify_in_blender: (verifyBlender || hasLampAdapter) && !advancedShape,
          allow_experimental_shapes: experimentalShapes }),
      })
      const contentType = response.headers.get('content-type') || ''
      if (!contentType.includes('application/json')) throw new Error(`Backend returned an invalid response (HTTP ${response.status})`)
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || `Generation failed (HTTP ${response.status})`)
      activeJobIdRef.current = data.job_id
      window.localStorage.setItem('lithophane_active_job', data.job_id)
      if (requestId !== requestIdRef.current) {
        await apiFetch(`/api/lithophane/jobs/${data.job_id}/cancel`, { method: 'POST', body: '{}' })
        return
      }
      let current = data
      while (current.status === 'QUEUED' || current.status === 'RUNNING') {
        await new Promise(resolve => setTimeout(resolve, 600))
        if (requestId !== requestIdRef.current) {
          await apiFetch(`/api/lithophane/jobs/${data.job_id}/cancel`, { method: 'POST', body: '{}' })
          return
        }
        const statusResponse = await apiFetch(`/api/lithophane/jobs/${data.job_id}`)
        current = await statusResponse.json()
        if (!statusResponse.ok) throw new Error(current.error || `Job status failed (HTTP ${statusResponse.status})`)
        setJobStage(current.stage)
      }
      if (current.status !== 'COMPLETED' || !current.result) throw new Error(current.error || `Generation ${current.status.toLowerCase()}`)
      if (requestId === requestIdRef.current) setJobResult(current.result)
    } catch (err) {
      if (requestId === requestIdRef.current) {
        setError(err instanceof TypeError ? 'Could not reach the backend. Start scripts/web_ui.py and retry.' : err.message)
      }
    } finally {
      if (requestId === requestIdRef.current) {
        setGenerating(false)
        setJobStage(null)
        activeJobIdRef.current = null
        window.localStorage.removeItem('lithophane_active_job')
      }
    }
  }

  const handleCancel = async () => {
    requestIdRef.current += 1
    const jobId = activeJobIdRef.current
    setJobStage('canceling')
    if (jobId) {
      try {
        await apiFetch(`/api/lithophane/jobs/${jobId}/cancel`, { method: 'POST', body: '{}' })
      } catch (err) {
        setError(`Cancellation could not be confirmed: ${err.message}`)
      }
    }
    activeJobIdRef.current = null
    window.localStorage.removeItem('lithophane_active_job')
    setGenerating(false)
    setJobStage(null)
  }

  const handleBatchChoose = event => {
    const files = Array.from(event.target.files || [])
    batchFilesRef.current = files.length <= 10 && files.every(file => file.size <= 24 * 1024 * 1024 && ['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) ? files : []
    setBatchRows(batchFilesRef.current.map(file => ({ name: file.name, status: 'queued' })))
    if (!batchFilesRef.current.length && files.length) setError('Choose at most 10 PNG, JPEG, or WebP photos, each below 24 MiB.')
  }

  const handleBatchGenerate = async () => {
    if (!batchFilesRef.current.length || batchRunning) return
    const files = [...batchFilesRef.current]
    const spec = currentSpec()
    batchCancelRef.current = false
    setBatchRunning(true)
    setError(null)
    const update = (index, patch) => setBatchRows(rows => rows.map((row, at) => at === index ? { ...row, ...patch } : row))
    try {
      for (let index = 0; index < files.length && !batchCancelRef.current; index++) {
        const file = files[index]
        try {
        update(index, { status: 'reading' })
        const image = await new Promise((resolve, reject) => {
          const reader = new FileReader()
          reader.onload = () => resolve(reader.result)
          reader.onerror = () => reject(new Error(`Cannot read ${file.name}`))
          reader.readAsDataURL(file)
        })
        const response = await apiFetch('/api/lithophane/jobs', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ image, spec, verify_in_blender: (verifyBlender || hasLampAdapter) && !advancedShape,
            allow_experimental_shapes: experimentalShapes }),
        })
        let job = await response.json()
        if (!response.ok) throw new Error(job.error || `Cannot start ${file.name}`)
        activeJobIdRef.current = job.job_id
        window.localStorage.setItem('lithophane_active_job', job.job_id)
        update(index, { status: 'running', jobId: job.job_id })
        while (['QUEUED', 'RUNNING', 'CANCELING'].includes(job.status) && !batchCancelRef.current) {
          await new Promise(resolve => setTimeout(resolve, 800))
          const statusResponse = await apiFetch(`/api/lithophane/jobs/${job.job_id}`)
          job = await statusResponse.json()
          if (!statusResponse.ok) throw new Error(job.error || `Cannot read ${file.name} job status`)
          update(index, { status: job.stage })
        }
        if (batchCancelRef.current) {
          await apiFetch(`/api/lithophane/jobs/${job.job_id}/cancel`, { method: 'POST', body: '{}' })
          update(index, { status: 'canceled' })
          break
        }
        update(index, { status: job.status.toLowerCase(), result: job.result, error: job.error })
        activeJobIdRef.current = null
        window.localStorage.removeItem('lithophane_active_job')
        } catch (err) {
          update(index, { status: 'failed', error: err.message })
          activeJobIdRef.current = null
          window.localStorage.removeItem('lithophane_active_job')
        }
      }
    } catch (err) {
      setError(err.message)
    } finally {
      activeJobIdRef.current = null
      window.localStorage.removeItem('lithophane_active_job')
      setBatchRunning(false)
    }
  }

  const handleBatchCancel = async () => {
    batchCancelRef.current = true
    if (activeJobIdRef.current) {
      await apiFetch(`/api/lithophane/jobs/${activeJobIdRef.current}/cancel`, { method: 'POST', body: '{}' }).catch(() => {})
    }
  }

  const handleDeleteLocalData = async () => {
    if (!window.confirm('Delete the current photograph, recovery draft, and jobs shown in this editor? Download anything you need first.')) return
    try {
      const jobIds = new Set([jobResult?.task_id, ...batchRows.map(row => row.jobId)].filter(Boolean))
      if (activeJobIdRef.current) {
        await apiFetch(`/api/lithophane/jobs/${activeJobIdRef.current}/cancel`, { method: 'POST', body: '{}' })
        jobIds.add(activeJobIdRef.current)
      }
      for (const jobId of jobIds) {
        const response = await apiFetch(`/api/lithophane/jobs/${jobId}/delete`, { method: 'POST', body: '{}' })
        if (!response.ok && response.status !== 404) throw new Error('Generated files could not be deleted')
      }
      await clearLithophaneDraft()
      setImageSrc(null)
      setImageBase64(null)
      setImageInfo(null)
      setJobResult(null)
      setBatchRows([])
      batchFilesRef.current = []
      setRecoveryDraft(null)
      setProjectNotice('Local project data deleted. Downloaded backups are unaffected.')
      setError(null)
    } catch (err) {
      setError(err.message)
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

    {recoveryDraft && <div style={{ ...card, borderColor: '#fbbf24', color: '#f8fafc' }}>
      A local draft from {new Date(recoveryDraft.savedAt).toLocaleString()} is available.
      <button onClick={handleRestoreDraft} style={{ marginLeft: 12 }}>Restore draft</button>
      <button onClick={handleDiscardDraft} style={{ marginLeft: 8 }}>Discard draft</button>
    </div>}

    <section style={{ ...card, display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
      <button onClick={handleSaveProject} style={{ ...field, width: 'auto', cursor: 'pointer' }}>Save editable project</button>
      <label style={{ color: '#cbd5e1', cursor: 'pointer' }}>Open project <input type="file" accept=".litho,application/zip" onChange={handleOpenProject} style={{ display: 'block', marginTop: 4 }} /></label>
      <span style={{ color: '#94a3b8', fontSize: 12 }}>Projects stay on this computer unless you move the downloaded file.</span>
      {projectNotice && <span role="status" style={{ color: '#4ade80', fontSize: 12 }}>{projectNotice}</span>}
    </section>

    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 20 }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <section style={{ ...card, borderStyle: 'dashed', textAlign: 'center', position: 'relative' }}>
          <ImageIcon size={34} color="#38bdf8" />
          <div style={{ color: '#f8fafc', fontWeight: 650, marginTop: 8 }}>{imageInfo ? imageInfo.name : 'Choose a photograph'}</div>
          <div style={{ color: '#64748b', fontSize: 12, marginTop: 4 }}>
            {imageInfo ? `${imageInfo.width} × ${imageInfo.height} px` : 'PNG, JPEG, or WEBP; the backend validates the actual format.'}
          </div>
          <label style={{ ...label, display: 'block', marginTop: 12 }}>Photograph file
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={handleImageUpload} style={{ ...field, marginTop: 5 }} />
          </label>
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
          {hasLampAdapter && <div style={{ marginTop: 10 }}>
            <p style={{ color: '#94a3b8', fontSize: 12, lineHeight: 1.5, marginBottom: 8 }}>
              Uses the fitted 27 / 32 mm collar (3 mm height) with a 120° curve and 3 mm frame.
              The panel, base, and collar are fused into one piece.
            </p>
            <label style={label}>Adapter panel orientation</label>
            <select value={`${widthMm}x${heightMm}`} onChange={e => {
              if (e.target.value === '120x80') { setWidthMm(120); setHeightMm(80); }
              else { setWidthMm(90); setHeightMm(120); }
              setActivePreset(null);
            }} style={field}>
              <option value="90x120">Portrait — 90 × 120 mm</option>
              <option value="120x80">Landscape — 120 × 80 mm (fits 3:2 photos, no empty margin)</option>
            </select>
          </div>}
          <label style={{ ...label, display: 'block', marginTop: 12 }}>Photo fit</label>
          <select value={aspectMode} onChange={e => { setAspectMode(e.target.value); setActivePreset(null) }} style={field}>
            <option value="preserve">Preserve entire photo (pad if needed)</option>
            <option value="crop">Fill panel (center crop)</option>
          </select>
          <label style={{ ...label, display: 'block', marginTop: 12 }}>Rotate photo clockwise
            <select value={rotationDeg} onChange={e => { setRotationDeg(Number(e.target.value)); setActivePreset(null) }} style={field}>
              <option value={0}>0°</option><option value={90}>90°</option><option value={180}>180°</option><option value={270}>270°</option>
            </select>
          </label>
          <label style={{ ...label, display: 'block', marginTop: 12 }}><input type="checkbox" checked={mirrorHorizontal} onChange={e => { setMirrorHorizontal(e.target.checked); setActivePreset(null) }} /> Mirror photo left to right as viewed from relief side</label>
          <label style={{ ...label, display: 'block', marginTop: 12 }}>Photo treatment
            <select value={photoTreatment} onChange={e => choosePhotoTreatment(e.target.value)} style={field}>
              <option value="neutral">Neutral</option><option value="portrait">Portrait starting point</option>
              <option value="landscape">Landscape starting point</option><option value="low_light">Low-light starting point</option>
              <option value="line_art">Line art starting point</option><option value="custom">Custom</option>
            </select>
          </label>
          <details style={{ color: '#cbd5e1', marginTop: 10 }}><summary>Adjust photo tones</summary>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginTop: 10 }}>
              <label style={label}>Exposure (EV)<input type="number" min="-3" max="3" step="0.1" value={exposureEv} onChange={e => { setExposureEv(e.target.value); setPhotoTreatment('custom'); setActivePreset(null) }} style={field} /></label>
              <label style={label}>Midtone power<input type="number" min="0.25" max="4" step="0.05" value={toneGamma} onChange={e => { setToneGamma(e.target.value); setPhotoTreatment('custom'); setActivePreset(null) }} style={field} /></label>
              <label style={label}>Black point<input type="number" min="0" max="0.99" step="0.01" value={blackPoint} onChange={e => { setBlackPoint(e.target.value); setPhotoTreatment('custom'); setActivePreset(null) }} style={field} /></label>
              <label style={label}>White point<input type="number" min="0.01" max="1" step="0.01" value={whitePoint} onChange={e => { setWhitePoint(e.target.value); setPhotoTreatment('custom'); setActivePreset(null) }} style={field} /></label>
            </div>
            <p style={{ color: '#94a3b8', fontSize: 11 }}>Increasing midtone power darkens midtones. Settings are reapplied from the original photograph.</p>
          </details>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>2. Size and form</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <label style={label}>Form<select disabled={hasLampAdapter} value={shape} onChange={e => { const next = e.target.value; setShape(next); if (next === 'circular_flat') setHeightMm(widthMm); if (next === 'cylinder' || next === 'globe') { const radius = Number(widthMm) / (2 * Math.PI); setRadiusMm(radius); if (next === 'globe') setHeightMm(0.9 * Math.PI * radius) } if (!['flat', 'curved_arc'].includes(next)) { setMountType('none'); setBorderWidth(0) } setActivePreset(null) }} style={field}><option value="flat">Flat panel</option><option value="curved_arc">Curved arc</option>{experimentalShapes && <><option value="circular_flat">Circular flat panel — experimental</option><option value="cylinder">Full cylinder — experimental</option><option value="globe">Globe shell — experimental</option></>}</select></label>
            <label style={label}>Frame<select disabled={hasLampAdapter || !['flat', 'curved_arc'].includes(shape)} value={mountType} onChange={e => { setMountType(e.target.value); setActivePreset(null) }} style={field}><option value="frame_border">External frame</option><option value="none">No frame</option></select></label>
            <label style={label}>Image width (mm)<input disabled={hasLampAdapter || shape === 'cylinder' || shape === 'globe'} type="number" min="10" max="250" value={widthMm} onChange={e => { setWidthMm(e.target.value); if (shape === 'circular_flat') setHeightMm(e.target.value); setActivePreset(null) }} style={field} /></label>
            <label style={label}>Image height (mm)<input disabled={hasLampAdapter || shape === 'circular_flat' || shape === 'globe'} type="number" min="10" max="250" value={heightMm} onChange={e => { setHeightMm(e.target.value); setActivePreset(null) }} style={field} /></label>
            {mountType === 'frame_border' && <label style={label}>External frame (mm)<input disabled={hasLampAdapter} type="number" min=".5" max="20" step=".5" value={borderWidth} onChange={e => { setBorderWidth(e.target.value); setActivePreset(null) }} style={field} /></label>}
            {shape === 'curved_arc' && <label style={label}>Bend angle<input disabled={hasLampAdapter} type="number" min="10" max="180" step="5" value={arcAngleDeg} onChange={e => { setArcAngleDeg(e.target.value); setActivePreset(null) }} style={field} /></label>}
            {(shape === 'cylinder' || shape === 'globe') && <label style={label}>Inner radius (mm)<input type="number" min="10" max="39" value={radiusMm} onChange={e => { const radius = Number(e.target.value); setRadiusMm(e.target.value); setWidthMm(2 * Math.PI * radius); if (shape === 'globe') setHeightMm(0.9 * Math.PI * radius); setActivePreset(null) }} style={field} /></label>}
          </div>
          <label style={{ ...label, display: 'block', marginTop: 10 }}><input type="checkbox" checked={experimentalShapes} onChange={e => { setExperimentalShapes(e.target.checked); if (!e.target.checked && !['flat', 'curved_arc'].includes(shape)) setShape('flat') }} /> Enable experimental shapes with blocked print-release gates</label>
          <div style={{ marginTop: 12, color: '#94a3b8', fontSize: 12 }}>Total panel: {outerWidth.toFixed(1)} × {outerHeight.toFixed(1)} mm{derivedRadius && ` · derived inner radius ${derivedRadius.toFixed(1)} mm`}</div>
          {resourceEstimate && <div style={{ marginTop: 6, color: resourceEstimate.points > 4_000_000 ? '#f87171' : '#94a3b8', fontSize: 12 }}>
            Estimated {advancedShape ? 'rectangular sampling ceiling' : hasLampAdapter ? 'panel mesh before collar' : 'mesh'}: {resourceEstimate.triangles.toLocaleString()} triangles · binary STL about {resourceEstimate.stlMb.toFixed(1)} MB{hasLampAdapter ? ' before collar' : advancedShape ? ' for a rectangular grid; actual shape mesh may differ' : ''}.
            {resourceEstimate.points > 4_000_000 && ' This exceeds the generation limit; increase sampling pitch or reduce panel size.'}
          </div>}
          {sourceEstimate && <div style={{ marginTop: 6, color: sourceEstimate.upsampleRatio > 1.5 ? '#fbbf24' : '#94a3b8', fontSize: 12 }}>
            Photo detail after fit: about {sourceEstimate.pixelsPerMm.toFixed(1)} source pixels/mm.
            {sourceEstimate.upsampleRatio > 1.5 && ' Mesh sampling exceeds source detail; consider a smaller panel or a higher-resolution photo.'}
          </div>}
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>3. Material and relief</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <label style={label}>Candidate material<select value={filamentId} onChange={e => { setFilamentId(e.target.value); setCalibrationProfile(null); setActivePreset(null) }} style={field}>{filaments.map(f => <option key={f.filament_id} value={f.filament_id}>{f.name}</option>)}</select></label>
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
              <label>Adaptive thickness error limit (mm), optional<input type="number" min="0.005" max="0.1" step="0.005" value={adaptiveMaxThicknessError} onChange={e => { setAdaptiveMaxThicknessError(e.target.value); setActivePreset(null) }} placeholder="Off" style={field} /></label>
              <label>Planned slicer layer height<select value={layerHeight} onChange={e => { setLayerHeight(Number(e.target.value)); setCalibrationProfile(null); setActivePreset(null) }} style={field}><option value={0.08}>0.08 mm</option><option value={0.12}>0.12 mm</option><option value={0.16}>0.16 mm</option></select></label>
              <label><input type="checkbox" checked={enableDeconv} onChange={e => { setEnableDeconv(e.target.checked); setActivePreset(null) }} /> Experimental deconvolution</label>
              <label><input type="checkbox" checked={enableDither} onChange={e => { setEnableDither(e.target.checked); setActivePreset(null) }} /> Experimental thickness quantization</label>
              <label><input type="checkbox" checked={!advancedShape && (verifyBlender || hasLampAdapter)} disabled={hasLampAdapter || advancedShape} onChange={e => setVerifyBlender(e.target.checked)} /> Also check in installed Blender (required for lamp adapter; unavailable for experimental shapes)</label>
              <span style={{ color: '#94a3b8' }}>Both are off by default because they are process-dependent.</span>
            </div>
          </details>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>4. Optional material calibration</h3>
          <p style={{ color: '#94a3b8', fontSize: 12 }}>Print the transmission coupon using the same filament and settings as the panel. Measure each patch from left to right with fixed light and exposure. Unmeasured values cannot calibrate a profile.</p>
          <button onClick={() => downloadCalibrationCoupon('transmission')} style={{ ...field, cursor: 'pointer' }}>Download 12-patch transmission coupon</button>
          <div style={{ color: '#94a3b8', fontSize: 11, marginTop: 6 }}>Nominal patch thicknesses: 0.6 to 4.0 mm in 12 equal steps. Replace the values below with caliper measurements before fitting.</div>
          <details style={{ marginTop: 12, color: '#cbd5e1' }}><summary>Enter measured light readings</summary>
            <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
              <label style={label}>Measured thicknesses in mm, left to right<input value={calThickness} onChange={e => setCalThickness(e.target.value)} style={field} /></label>
              <label style={label}>Light readings, one patch per semicolon; repeat readings separated by commas<textarea value={calReadings} onChange={e => setCalReadings(e.target.value)} rows={3} placeholder="81,82; 75,74; …" style={field} /></label>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                <label style={label}>Dark reference<input type="number" value={calDark} onChange={e => setCalDark(e.target.value)} style={field} /></label>
                <label style={label}>Open-light reference<input type="number" value={calOpen} onChange={e => setCalOpen(e.target.value)} style={field} /></label>
                <label style={label}>Material and color<input value={calMaterial} onChange={e => setCalMaterial(e.target.value)} style={field} /></label>
                <label style={label}>Printer model<input value={calPrinter} onChange={e => setCalPrinter(e.target.value)} style={field} /></label>
                <label style={label}>Nozzle (mm)<input type="number" value={calNozzle} onChange={e => { setCalNozzle(e.target.value); setNozzleDiameter(e.target.value) }} style={field} /></label>
                <label style={label}>Extrusion width (mm)<input type="number" value={calExtrusion} onChange={e => setCalExtrusion(e.target.value)} style={field} /></label>
                <label style={label}>Flow multiplier<input type="number" value={calFlow} onChange={e => setCalFlow(e.target.value)} style={field} /></label>
                <label style={label}>Orientation<select value={calOrientation} onChange={e => setCalOrientation(e.target.value)} style={field}><option value="upright">Upright</option><option value="flat">Flat</option></select></label>
                <label style={label}>Image cross-section<select value={calCrossSection} onChange={e => setCalCrossSection(e.target.value)} style={field}><option value="solid">Solid</option><option value="other">Other (record in print notes)</option></select></label>
                <label style={label}>Backlight description<input value={calLight} onChange={e => setCalLight(e.target.value)} style={field} /></label>
                <label style={label}>Diffuser<input value={calDiffuser} onChange={e => setCalDiffuser(e.target.value)} style={field} /></label>
              </div>
              <button onClick={fitCalibration} style={{ ...field, cursor: 'pointer' }}>Fit measured transmission curve</button>
            </div>
          </details>
          <div style={{ marginTop: 10, color: calibrationProfile ? '#4ade80' : '#fbbf24', fontSize: 12 }}>
            {calibrationProfile ? 'User-calibrated curve applied for this recorded process.' : 'Generic optical estimate is active.'}
          </div>
          {calibrationProfile && <button onClick={() => setCalibrationProfile(null)} style={{ ...field, marginTop: 8, cursor: 'pointer' }}>Return to generic estimate</button>}
          <button onClick={() => downloadCalibrationCoupon('tone')} style={{ ...field, marginTop: 8, cursor: 'pointer' }}>Download tone verification coupon</button>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>5. Print handoff</h3>
          <p style={{ color: '#94a3b8', fontSize: 12 }}>Enter your usable build volume to check the model and planned brim. Leaving it blank keeps the fit status unknown.</p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
            <label style={label}>Bed X (mm)<input type="number" value={printerX} onChange={e => setPrinterX(e.target.value)} style={field} /></label>
            <label style={label}>Bed Y (mm)<input type="number" value={printerY} onChange={e => setPrinterY(e.target.value)} style={field} /></label>
            <label style={label}>Height Z (mm)<input type="number" value={printerZ} onChange={e => setPrinterZ(e.target.value)} style={field} /></label>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <label style={label}>Planned brim width (mm)<input type="number" min="0" max="30" value={brimWidth} onChange={e => setBrimWidth(e.target.value)} style={field} /></label>
            <label style={label}>Nozzle diameter (mm)<input type="number" min="0.2" max="1.2" value={nozzleDiameter} onChange={e => { setNozzleDiameter(e.target.value); setCalNozzle(e.target.value); setCalibrationProfile(null) }} style={field} /></label>
          </div>
          <p style={{ color: '#94a3b8', fontSize: 12 }}>Start with the photo upright and a solid image-bearing cross-section. Inspect scale, thin regions, every image layer, brim, and bed exclusions in your slicer before printing.</p>
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>6. Batch queue</h3>
          <p style={{ color: '#94a3b8', fontSize: 12 }}>Apply the current settings to up to ten photographs. Jobs run one at a time to bound memory use.</p>
          <label style={label}>Photographs<input type="file" multiple accept="image/png,image/jpeg,image/webp" onChange={handleBatchChoose} style={field} /></label>
          <button onClick={handleBatchGenerate} disabled={!batchRows.length || batchRunning} style={{ ...field, marginTop: 8 }}>Generate batch</button>
          {batchRunning && <button onClick={handleBatchCancel} style={{ ...field, marginTop: 8 }}>Cancel batch</button>}
          {batchRows.map((row, index) => <div key={`${row.name}-${index}`} style={{ color: '#cbd5e1', fontSize: 12, marginTop: 8 }}>
            {row.name}: {row.status}{row.error ? ` — ${row.error}` : ''}
            {row.result?.stl_path && <button onClick={() => downloadArtifact(row.result.stl_path)} style={{ marginLeft: 8 }}>Download STL</button>}
          </div>)}
        </section>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>7. Stand and backlight</h3>
          <p style={{ color: '#94a3b8', fontSize: 12 }}>The separate stand uses your measured panel thickness. Fit and tipping must be checked on a physical print.</p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
            <label style={label}>Measured thickness (mm)<input type="number" value={standThickness} onChange={e => setStandThickness(e.target.value)} style={field} /></label>
            <label style={label}>Total slot clearance (mm)<input type="number" value={standClearance} onChange={e => setStandClearance(e.target.value)} style={field} /></label>
            <label style={label}>Base depth (mm)<input type="number" value={standDepth} onChange={e => setStandDepth(e.target.value)} style={field} /></label>
          </div>
          <button onClick={downloadStand} style={{ ...field, marginTop: 8 }}>Download separate stand STL</button>
          <details style={{ color: '#cbd5e1', marginTop: 12 }}><summary>Plan a diffuse LED lightbox</summary>
            <div style={{ display: 'grid', gap: 8, marginTop: 10 }}>
              <label style={label}>LED to panel distance (mm)<input type="number" value={ledDistance} onChange={e => setLedDistance(e.target.value)} style={field} /></label>
              <label style={label}>Diffuser description<input value={diffuserDescription} onChange={e => setDiffuserDescription(e.target.value)} style={field} /></label>
              <label style={label}>Low-voltage supply description<input value={lowVoltageSupply} onChange={e => setLowVoltageSupply(e.target.value)} style={field} /></label>
              <button onClick={createLightboxPlan} style={field}>Show verification checklist</button>
              {lightboxPlan && <><ul style={{ fontSize: 12 }}>{lightboxPlan.checks.map(item => <li key={item}>{item}</li>)}</ul><button onClick={() => downloadJson(lightboxPlan, 'lithophane-lightbox-plan-unverified.json')} style={field}>Save checklist as JSON</button></>}
            </div>
          </details>
        </section>

        <details style={{ ...card, color: '#cbd5e1' }}>
          <summary style={{ color: '#38bdf8', cursor: 'pointer', fontWeight: 650 }}>Diagnostic five-channel color study</summary>
          <p style={{ color: '#94a3b8', fontSize: 12 }}>Inspect white, cyan, magenta, yellow, and black candidate fields. This is a diagnostic only; no printable multi-material body or calibrated color export is produced.</p>
          <button onClick={runColorStudy} disabled={!imageBase64} style={field}>Analyze color channels</button>
          {colorStudy && <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(90px, 1fr))', gap: 8, marginTop: 12 }}>
            {Object.entries(colorStudy.channels).map(([name, channel]) => <div key={name} style={{ color: '#cbd5e1', fontSize: 11 }}>{name}<img src={channel.preview} alt={`${name} candidate thickness`} style={{ width: '100%', display: 'block' }} />{channel.max_thickness_mm.toFixed(2)} mm max</div>)}
          </div>}
        </details>

        <section style={card}>
          <h3 style={{ color: '#38bdf8', marginTop: 0 }}>Backend connection</h3>
          <div style={{ display: 'flex', gap: 8 }}><input type="password" value={token} onChange={e => setToken(e.target.value)} placeholder="Dashboard token" style={field} /><button onClick={saveToken} style={{ ...field, width: 100, background: '#1d4ed8' }}>Save</button></div>
          <div style={{ color: '#64748b', fontSize: 11, marginTop: 6 }}>Stored only in this browser’s local storage.</div>
        </section>
      </div>

      <aside style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <section style={{ ...card, background: '#0a0f1d' }}>
          <div style={{ display: 'flex', gap: 8, color: '#cbd5e1', fontWeight: 650, marginBottom: 12 }}><SunMedium size={18} /> Illustrative backlight estimate</div>
          {jobResult && <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginBottom: 10 }}>
            {['original', 'grayscale', 'thickness', 'relief', 'backlit'].map(mode => <button key={mode} onClick={() => setPreviewMode(mode)} aria-pressed={previewMode === mode} style={{ background: previewMode === mode ? '#0284c7' : '#334155', color: '#fff', border: 0, borderRadius: 5, padding: '5px 8px', cursor: 'pointer' }}>{mode}</button>)}
          </div>}
          <div style={{ aspectRatio: '4 / 3', background: '#000', border: '1px solid #475569', borderRadius: 8, overflow: 'hidden' }}>
            {jobResult && (previewMode === 'original' ? imageSrc : previewMode === 'grayscale' ? grayPreviewUrl : previewMode === 'thickness' ? heatmapUrl : previewMode === 'relief' ? reliefUrl : finalPreviewUrl) ?
              <img src={previewMode === 'original' ? imageSrc : previewMode === 'grayscale' ? grayPreviewUrl : previewMode === 'thickness' ? heatmapUrl : previewMode === 'relief' ? reliefUrl : finalPreviewUrl} alt={`${previewMode} lithophane view`} style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }} /> :
              imageSrc ? <canvas ref={canvasRef} role="img" aria-label="Approximate preview before generation" style={{ width: '100%', height: '100%', display: 'block' }} /> :
              <div style={{ color: '#64748b', display: 'grid', placeItems: 'center', height: '100%', minHeight: 260 }}>Upload a photograph to preview it.</div>}
          </div>
          {jobResult && previewMode === 'thickness' && <div style={{ color: '#cbd5e1', fontSize: 11, marginTop: 6 }}>Blue = {jobResult.spec?.min_thickness_mm} mm (thin) · Red = {jobResult.spec?.max_thickness_mm} mm (thick)</div>}
          {jobResult && previewMode === 'relief' && <div style={{ color: '#cbd5e1', fontSize: 11, marginTop: 6 }}>Neutral directional shading of the thickness field; surface view only.</div>}
          <p style={{ color: '#64748b', fontSize: 11, lineHeight: 1.5 }}>{finalPreviewUrl ? 'Generated from the exact export thickness field at fixed exposure.' : 'Before generation, this is a browser-side estimate.'} {calibrationProfile ? 'The curve uses your recorded light readings and still needs a tone verification print.' : 'Material transmission is uncalibrated.'} This does not guarantee a finished print.</p>
          <button onClick={handleGenerate} disabled={generating || !imageBase64 || resourceEstimate?.points > 4_000_000} style={{ width: '100%', padding: 13, border: 0, borderRadius: 8, color: '#fff', background: generating || !imageBase64 || resourceEstimate?.points > 4_000_000 ? '#475569' : '#0284c7', fontWeight: 700 }}>
            <Zap size={17} style={{ verticalAlign: 'middle', marginRight: 7 }} />{generating ? `Working: ${jobStage || 'starting'}` : 'Generate checked model'}
          </button>
          {generating && <button onClick={handleCancel} style={{ ...field, marginTop: 8, cursor: 'pointer' }}>Cancel generation</button>}
          {error && <div role="alert" style={{ marginTop: 12, padding: 11, background: '#7f1d1d', border: '1px solid #ef4444', borderRadius: 6, color: '#fecaca', fontSize: 12 }}><AlertCircle size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />{error}</div>}
        </section>

        {jobResult && <section style={{ ...card, borderColor: '#0284c7' }}>
          <div style={{ display: 'flex', gap: 8, color: '#f8fafc', fontWeight: 700 }}><CheckCircle2 color="#4ade80" /> Model generated</div>
          <div style={{ color: '#94a3b8', fontSize: 12, margin: '10px 0' }}>Job {jobResult.task_id} · {jobResult.face_count?.toLocaleString()} triangles</div>
          {jobResult.adaptive_sampling && <div style={{ color: '#cbd5e1', fontSize: 12, marginBottom: 8 }}>Adaptive grid: {jobResult.adaptive_sampling.adaptive_points?.toLocaleString()} of {jobResult.adaptive_sampling.uniform_points?.toLocaleString()} points; reconstructed thickness error ≤ {jobResult.adaptive_sampling.maximum_reconstructed_thickness_error_mm?.toFixed(4)} mm.</div>}
          {jobResult.experimental_shape && <div style={{ color: '#fbbf24', fontSize: 12, marginBottom: 8 }}>Experimental shape: release gate blocked pending seam, opening, slicer, and physical validation.</div>}
          {jobResult.lamp_adapter && <div style={{ color: '#cbd5e1', fontSize: 12, marginBottom: 12 }}>{jobResult.lamp_adapter.name || 'Philips JoyVision collar adapter'} · physical assembly fit remains unverified.</div>}
          {jobResult.gates?.collar_preservation && <div style={{ marginBottom: 12 }}><Gate name="Collar geometry" value={jobResult.gates.collar_preservation} /></div>}
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}><Gate name="Topology" value={jobResult.gates?.topology_and_dimensions} /><Gate name="Self-intersection" value={jobResult.gates?.self_intersection} /><Gate name="STL" value={jobResult.gates?.stl_reload} /><Gate name="Blender" value={jobResult.gates?.blender_evaluated_export} /><Gate name="Slicer" value={jobResult.gates?.slicer_import} /><Gate name="Physical" value={jobResult.gates?.physical_optics} /></div>
          <div style={{ color: '#cbd5e1', fontSize: 12, marginBottom: 10 }}>Printer envelope: {jobResult.qa?.print_fit?.status || 'BLOCKED'} — {jobResult.qa?.print_fit?.reason || jobResult.qa?.print_fit?.note}</div>
          <div style={{ color: '#cbd5e1', fontSize: 12, lineHeight: 1.6, marginBottom: 14 }}><ShieldCheck size={14} style={{ verticalAlign: 'middle' }} /> Published STL: {jobResult.qa?.published_stl?.watertight ? 'watertight' : 'not verified'}, {jobResult.qa?.published_stl?.component_count} component, SHA-256 {jobResult.qa?.published_stl?.sha256?.slice(0, 12)}…</div>
          <div style={{ display: 'flex', gap: 8 }}><button onClick={() => downloadArtifact(jobResult.stl_path)} style={{ ...field, color: '#38bdf8', cursor: 'pointer' }}><Download size={14} /> Checked STL</button><button onClick={() => downloadArtifact(jobResult.threemf_path)} style={{ ...field, color: '#fbbf24', cursor: 'pointer' }}><Download size={14} /> Geometry 3MF</button></div>
          {slicers.length > 0 && <div style={{ display: 'flex', gap: 8, marginTop: 10 }}><select value={selectedSlicer} onChange={e => setSelectedSlicer(e.target.value)} style={field}>{slicers.map(slicer => <option key={slicer.id} value={slicer.id}>{slicer.name}</option>)}</select><button onClick={openInSlicer} style={{ ...field, cursor: 'pointer' }}>Open in slicer</button></div>}
          {slicers.some(slicer => slicer.id === 'bambu_studio') && <details style={{ color: '#cbd5e1', marginTop: 10 }}><summary>Advanced local Bambu Studio slice audit</summary>
            <p style={{ color: '#94a3b8', fontSize: 12 }}>Choose full machine, process, and filament JSON profiles exported from your slicer. The local CLI output and toolpath presence are recorded; inspect solid image layers yourself.</p>
            {['machine', 'process', 'filament'].map(kind => <label key={kind} style={{ ...label, display: 'block', marginTop: 8 }}>{kind} profile {slicerProfiles[kind] ? 'loaded' : 'required'}<input type="file" accept=".json,application/json" onChange={e => loadSlicerProfile(kind, e)} style={field} /></label>)}
            <button disabled={slicerAuditing || !['machine', 'process', 'filament'].every(kind => slicerProfiles[kind])} onClick={runSlicerAudit} style={{ ...field, marginTop: 8 }}>{slicerAuditing ? 'Slicing locally…' : 'Run local slice audit'}</button>
            {slicerAudit && <div style={{ fontSize: 12, marginTop: 8 }}>CLI slice: {slicerAudit.cli_slice_gate}; embedded toolpaths: {slicerAudit.embedded_toolpaths?.length || 0}; solid-layer inspection: {slicerAudit.section_and_solid_fill_gate}. <button onClick={() => downloadArtifact(slicerAudit.report_artifact_path)}>Download audit</button></div>}
          </details>}
          {jobResult.artifacts?.filter(artifact => ['resolved_spec', 'lamp_adapter_audit', 'print_recipe'].includes(artifact.kind)).map(artifact => <button key={artifact.kind} onClick={() => downloadArtifact(artifact.path)} style={{ display: 'inline-block', color: '#94a3b8', background: 'none', border: 0, cursor: 'pointer', fontSize: 12, marginTop: 12, marginRight: 16 }}><Download size={12} /> {artifact.kind === 'resolved_spec' ? 'Reusable settings (JSON)' : artifact.kind === 'print_recipe' ? 'Print handoff recipe' : 'Collar geometry report'}</button>)}
          <div style={{ color: '#fbbf24', fontSize: 11, marginTop: 10 }}>The 3MF has not been slicer-verified; inspect the slice before printing.</div>
          <button onClick={handleDeleteLocalData} style={{ ...field, marginTop: 12, cursor: 'pointer', color: '#fca5a5' }}>Delete current photo and displayed jobs</button>
        </section>}

        <section style={{ ...card, color: '#94a3b8', fontSize: 12, lineHeight: 1.55 }}><strong style={{ color: '#e2e8f0' }}>Release gates:</strong> experimental circles, cylinders, globes, adaptive meshes, stands, and color fields require their own geometry, slicer, fit, and physical checks. Other fitted sockets, modeled fins/ears, and printable CMYKW remain unavailable.</section>
      </aside>
    </div>
  </div>
}
