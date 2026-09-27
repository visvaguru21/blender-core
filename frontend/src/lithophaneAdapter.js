export const JOYVISION_ADAPTER_ID = 'philips_joyvision_27_32_v1'
export const ADAPTER_PITCHES = [0.35, 0.25]

// Enabling the fitted adapter deliberately selects its supported panel envelope.
// Disabling it leaves the user's current panel settings editable.
export function selectLampAdapter(settings, lampAdapterId) {
  if (!lampAdapterId) return { ...settings, lampAdapterId: null, activePreset: null }
  if (lampAdapterId !== JOYVISION_ADAPTER_ID) throw new Error('Unknown lamp adapter')
  const maximum = Number(settings.maxThick)
  const maxThick = Number.isFinite(maximum) && maximum >= 0.5 && maximum <= 3 ? maximum : 3
  const minimum = Number(settings.minThick)
  const minThick = Number.isFinite(minimum) && minimum >= 0.4 && minimum < maxThick
    ? minimum : Math.min(0.8, maxThick - 0.1)
  return {
    ...settings, lampAdapterId, activePreset: null,
    shape: 'curved_arc', widthMm: 90, heightMm: 120, arcAngleDeg: 120,
    mountType: 'frame_border', borderWidth: 3, minThick, maxThick,
    pitchMm: ADAPTER_PITCHES.includes(Number(settings.pitchMm)) ? Number(settings.pitchMm) : 0.25,
  }
}

export function buildLithophaneSpec(settings) {
  const {
    activePreset, shape, widthMm, heightMm, arcAngleDeg, minThick, maxThick,
    layerHeight, pitchMm, filamentId, gamma, aspectMode, enableDeconv,
    enableDither, mountType, borderWidth, lampAdapterId,
  } = settings
  const outerWidth = Number(widthMm) + (mountType === 'frame_border' ? 2 * Number(borderWidth) : 0)
  const radius = shape === 'curved_arc' ? outerWidth / (Number(arcAngleDeg) * Math.PI / 180) : 60
  return {
    spec_version: 2, algorithm_version: 'lithophane-v2',
    preset_id: activePreset || null, preset_version: activePreset ? 1 : null,
    shape, width_mm: Number(widthMm), height_mm: Number(heightMm),
    radius_mm: Number(radius || 60), arc_angle_deg: Number(arcAngleDeg),
    min_thickness_mm: Number(minThick), max_thickness_mm: Number(maxThick),
    layer_height_mm: Number(layerHeight), pitch_mm: Number(pitchMm),
    filament_id: filamentId, optical_gamma: Number(gamma), aspect_mode: aspectMode,
    enable_deconvolution: enableDeconv, enable_dithering: enableDither,
    color_mode: 'monochrome', mount_type: mountType,
    border_width_mm: mountType === 'frame_border' ? Number(borderWidth) : 0,
    frame_thickness_mm: Math.max(Number(maxThick), 3),
    lamp_adapter_id: lampAdapterId || null,
    buttress: { enabled: false }, add_mouse_ears: false,
  }
}
