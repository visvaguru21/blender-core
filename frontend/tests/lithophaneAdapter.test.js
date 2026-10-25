import test from 'node:test'
import assert from 'node:assert/strict'
import { buildLithophaneSpec, JOYVISION_ADAPTER_ID, selectLampAdapter } from '../src/lithophaneAdapter.js'

const ordinary = {
  activePreset: 'portrait_classic_90x120', shape: 'flat', widthMm: 90, heightMm: 120,
  arcAngleDeg: 90, minThick: 0.8, maxThick: 3, layerHeight: 0.08, pitchMm: 0.25,
  filamentId: 'generic_lithophane_pla_white', gamma: 2, aspectMode: 'preserve',
  enableDeconv: false, enableDither: false, mountType: 'frame_border', borderWidth: 3,
}

test('ordinary generation keeps the existing default request with no adapter', () => {
  assert.deepEqual(buildLithophaneSpec(ordinary), {
    spec_version: 2, algorithm_version: 'lithophane-v2',
    preset_id: 'portrait_classic_90x120', preset_version: 1,
    shape: 'flat', width_mm: 90, height_mm: 120, radius_mm: 60, arc_angle_deg: 90,
    min_thickness_mm: 0.8, max_thickness_mm: 3, layer_height_mm: 0.08, pitch_mm: 0.25,
    adaptive_max_thickness_error_mm: null,
    filament_id: 'generic_lithophane_pla_white', optical_gamma: 2, aspect_mode: 'preserve',
    photo_treatment: 'neutral', exposure_ev: 0, black_point: 0, white_point: 1, tone_gamma: 1,
    calibration_profile: null,
    rotation_deg: 0, mirror_horizontal: false,
    enable_deconvolution: false, enable_dithering: false, color_mode: 'monochrome',
    mount_type: 'frame_border', border_width_mm: 3, frame_thickness_mm: 3,
    lamp_adapter_id: null, buttress: { enabled: false }, add_mouse_ears: false,
    printer_volume_mm: null, brim_width_mm: 0, nozzle_diameter_mm: 0.4,
  })
})

test('photo rotation and mirror are recorded in the generation spec', () => {
  const spec = buildLithophaneSpec({ ...ordinary, rotationDeg: 270, mirrorHorizontal: true })
  assert.equal(spec.rotation_deg, 270)
  assert.equal(spec.mirror_horizontal, true)
})

test('advanced geometry and bounded adaptive sampling stay explicit in the spec', () => {
  const circular = buildLithophaneSpec({ ...ordinary, shape: 'circular_flat', widthMm: 80,
    heightMm: 80, mountType: 'none', adaptiveMaxThicknessError: 0.02 })
  assert.equal(circular.radius_mm, 40)
  assert.equal(circular.adaptive_max_thickness_error_mm, 0.02)
  const cylinder = buildLithophaneSpec({ ...ordinary, shape: 'cylinder', radiusMm: 20 })
  assert.equal(cylinder.radius_mm, 20)
})

test('enabling adapter selects its supported envelope and retains photo processing choices', () => {
  const source = {
    ...ordinary, widthMm: 190, heightMm: 210, mountType: 'none', borderWidth: 10,
    pitchMm: 0.1, maxThick: 6, aspectMode: 'crop', gamma: 1.4, enableDither: true,
  }
  const settings = selectLampAdapter(source, JOYVISION_ADAPTER_ID)
  const spec = buildLithophaneSpec(settings)
  assert.equal(spec.lamp_adapter_id, JOYVISION_ADAPTER_ID)
  assert.equal(spec.shape, 'curved_arc')
  assert.equal(spec.width_mm, 90)
  assert.equal(spec.height_mm, 120)
  assert.equal(spec.arc_angle_deg, 120)
  assert.equal(spec.mount_type, 'frame_border')
  assert.equal(spec.border_width_mm, 3)
  assert.equal(spec.frame_thickness_mm, 3)
  assert.equal(spec.pitch_mm, 0.25)
  assert.equal(spec.max_thickness_mm, 3)
  assert.equal(spec.preset_id, null)
  assert.equal(spec.aspect_mode, 'crop')
  assert.equal(spec.optical_gamma, 1.4)
  assert.equal(spec.enable_dithering, true)
  assert.ok(Math.abs(spec.radius_mm - 96 / (2 * Math.PI / 3)) < 1e-10)
  assert.equal(source.shape, 'flat', 'selection must not mutate the prior settings')
})

test('enabling adapter preserves supported detail and repairs incompatible thickness inputs', () => {
  for (const pitchMm of [0.25, '0.35']) {
    const spec = buildLithophaneSpec(selectLampAdapter({ ...ordinary, pitchMm, minThick: 1.2, maxThick: 2.8 }, JOYVISION_ADAPTER_ID))
    assert.equal(spec.pitch_mm, Number(pitchMm))
    assert.equal(spec.min_thickness_mm, 1.2)
    assert.equal(spec.max_thickness_mm, 2.8)
  }
  for (const [minThick, maxThick] of [[3, 6], ['', ''], [1, 0.5], [0.1, 2], [NaN, Infinity]]) {
    const spec = buildLithophaneSpec(selectLampAdapter({ ...ordinary, minThick, maxThick }, JOYVISION_ADAPTER_ID))
    assert.ok(spec.min_thickness_mm >= 0.4)
    assert.ok(spec.max_thickness_mm <= 3)
    assert.ok(spec.min_thickness_mm < spec.max_thickness_mm)
  }
})

test('disabling adapter clears identity and allows ordinary curved and unframed settings', () => {
  const adapted = selectLampAdapter(ordinary, JOYVISION_ADAPTER_ID)
  const panel = selectLampAdapter(adapted, '')
  assert.equal(panel.lampAdapterId, null)
  assert.equal(panel.shape, 'curved_arc', 'disabling must not reset the chosen panel')
  const spec = buildLithophaneSpec({ ...panel, widthMm: 110, arcAngleDeg: 90, mountType: 'none', maxThick: 5, pitchMm: 0.1 })
  assert.equal(spec.lamp_adapter_id, null)
  assert.equal(spec.width_mm, 110)
  assert.equal(spec.arc_angle_deg, 90)
  assert.equal(spec.border_width_mm, 0)
  assert.equal(spec.frame_thickness_mm, 5)
  assert.equal(spec.pitch_mm, 0.1)
  assert.equal(spec.radius_mm, 110 / (Math.PI / 2))
})

test('adapter preset identity is sent separately from the reusable adapter profile', () => {
  const spec = buildLithophaneSpec({ ...selectLampAdapter(ordinary, JOYVISION_ADAPTER_ID), activePreset: 'joyvision_arc_90x120' })
  assert.equal(spec.preset_id, 'joyvision_arc_90x120')
  assert.equal(spec.preset_version, 1)
  assert.equal(spec.lamp_adapter_id, JOYVISION_ADAPTER_ID)
  assert.equal(buildLithophaneSpec({ ...ordinary, lampAdapterId: null }).lamp_adapter_id, null)
})
