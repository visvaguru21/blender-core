import { useState } from 'react'

const printerOptions = [
  { value: 'generic_04_nozzle', label: 'Generic FDM (0.4 mm nozzle)' },
  { value: 'prusa_mk4', label: 'Prusa MK4' }
]

const intents = [
  { value: 'functional', label: 'Functional / load-bearing' },
  { value: 'cosmetic', label: 'Cosmetic / high finish' },
  { value: 'prototype', label: 'Prototype / fast iteration' },
  { value: 'snap_fit', label: 'Snap fit' }
]

function App() {
  const [spec, setSpec] = useState({
    length_mm: 100,
    width_mm: 50,
    height_mm: 20,
    material: 'PLA',
    intent: 'functional'
  })
  const [printerProfile, setPrinterProfile] = useState('generic_04_nozzle')
  const [optimization, setOptimization] = useState(null)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  const handleChange = (event) => {
    const { name, value } = event.target
    setSpec((current) => ({
      ...current,
      [name]: ['material', 'intent'].includes(name) ? value : Number(value)
    }))
  }

  const optimizePrint = async () => {
    setError('')
    setStatus('Optimizing print settings…')
    try {
      const response = await fetch('/api/optimize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ printer_profile: printerProfile, part: spec })
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || 'Optimization failed')
      setOptimization(data)
      setStatus('Optimization complete.')
    } catch (err) {
      setOptimization(null)
      setError(err.message)
      setStatus('')
    }
  }

  const handleGenerate = async (event) => {
    event.preventDefault()
    setError('')
    setStatus('Generating CAD…')
    try {
      const response = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(spec)
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.error || 'Generation failed')
      console.log('Server response:', data)
      setStatus('CAD generation request completed.')
    } catch (err) {
      setError(err.message)
      setStatus('')
    }
  }

  const settings = optimization?.slicer_settings

  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', maxWidth: 900, margin: '0 auto', padding: 24 }}>
      <h1>Phase D – CAD Generator</h1>
      <p>Define a part, then let the print optimizer recommend maker-style FDM settings.</p>

      <form onSubmit={handleGenerate} style={{ display: 'grid', gap: 12, maxWidth: 520 }}>
        <label>
          Length (mm)
          <input name="length_mm" type="number" min="0.1" value={spec.length_mm} onChange={handleChange} />
        </label>
        <label>
          Width (mm)
          <input name="width_mm" type="number" min="0.1" value={spec.width_mm} onChange={handleChange} />
        </label>
        <label>
          Height (mm)
          <input name="height_mm" type="number" min="0.1" value={spec.height_mm} onChange={handleChange} />
        </label>
        <label>
          Material
          <select name="material" value={spec.material} onChange={handleChange}>
            <option value="PLA">PLA</option>
            <option value="ABS">ABS</option>
            <option value="PETG">PETG</option>
          </select>
        </label>
        <label>
          Print intent
          <select name="intent" value={spec.intent} onChange={handleChange}>
            {intents.map((intent) => <option key={intent.value} value={intent.value}>{intent.label}</option>)}
          </select>
        </label>
        <label>
          Printer profile
          <select value={printerProfile} onChange={(event) => setPrinterProfile(event.target.value)}>
            {printerOptions.map((printer) => <option key={printer.value} value={printer.value}>{printer.label}</option>)}
          </select>
        </label>
        <div style={{ display: 'flex', gap: 12 }}>
          <button type="button" onClick={optimizePrint}>Optimize Print</button>
          <button type="submit">Generate CAD</button>
        </div>
      </form>

      {status && <p role="status">{status}</p>}
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}

      <section style={{ marginTop: 28 }}>
        <h2>Live Spec Preview</h2>
        <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 6 }}>{JSON.stringify(spec, null, 2)}</pre>
      </section>

      {optimization && (
        <section style={{ marginTop: 28, borderTop: '1px solid #ddd', paddingTop: 20 }}>
          <h2>Print Optimization</h2>
          <p><strong>Risk score:</strong> {Math.round(optimization.risk_score * 100)}%</p>
          <h3>Recommended slicer settings</h3>
          <table style={{ borderCollapse: 'collapse', minWidth: 420 }}>
            <tbody>
              <tr><td>Layer height</td><td>{settings.layer_height_mm} mm</td></tr>
              <tr><td>Perimeters</td><td>{settings.perimeters}</td></tr>
              <tr><td>Top / bottom layers</td><td>{settings.top_layers} / {settings.bottom_layers}</td></tr>
              <tr><td>Infill</td><td>{settings.infill_percent}% {settings.infill_pattern}</td></tr>
              <tr><td>Nozzle / bed</td><td>{settings.nozzle_temp_c}°C / {settings.bed_temp_c}°C</td></tr>
              <tr><td>Fan / speed</td><td>{settings.fan_speed_percent}% / {settings.print_speed_mm_s} mm/s</td></tr>
              <tr><td>Supports</td><td>{settings.support_enabled ? settings.support_type : 'Not recommended'}</td></tr>
              <tr><td>Bed adhesion</td><td>{settings.adhesion}</td></tr>
            </tbody>
          </table>

          {optimization.warnings.length > 0 && <>
            <h3>Warnings</h3>
            <ul>{optimization.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
          </>}

          {optimization.suggestions.length > 0 && <>
            <h3>Maker suggestions</h3>
            <ul>{optimization.suggestions.map((suggestion) => <li key={suggestion}>{suggestion}</li>)}</ul>
          </>}
        </section>
      )}
    </main>
  )
}

export default App
