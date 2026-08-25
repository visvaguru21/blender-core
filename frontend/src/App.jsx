import { useState } from 'react'

function App() {
  const [spec, setSpec] = useState({
    length_mm: 100,
    width_mm: 50,
    height_mm: 20,
    material: 'PLA'
  })

  const handleChange = (e) => {
    const { name, value } = e.target
    setSpec(s => ({ ...s, [name]: name === 'material' ? value : Number(value) }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    try {
      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(spec)
      })
      const data = await res.json()
      alert('Generated! Check console or extend UI to show STL link')
      console.log('Server response:', data)
    } catch (err) {
      console.error(err)
      alert('Generation failed (backend may not be running)')
    }
  }

  return (
    <div style={{ fontFamily: 'system-ui', padding: 24 }}>
      <h1>Phase D – CAD Generator</h1>
      <form onSubmit={handleSubmit} style={{ marginBottom: 24 }}>
        <div style={{ marginBottom: 8 }}>
          <label>Length (mm): </label>
          <input name="length_mm" type="number" value={spec.length_mm} onChange={handleChange} />
        </div>
        <div style={{ marginBottom: 8 }}>
          <label>Width (mm): </label>
          <input name="width_mm" type="number" value={spec.width_mm} onChange={handleChange} />
        </div>
        <div style={{ marginBottom: 8 }}>
          <label>Height (mm): </label>
          <input name="height_mm" type="number" value={spec.height_mm} onChange={handleChange} />
        </div>
        <div style={{ marginBottom: 8 }}>
          <label>Material: </label>
          <select name="material" value={spec.material} onChange={handleChange}>
            <option>PLA</option>
            <option>ABS</option>
            <option>PETG</option>
          </select>
        </div>
        <button type="submit">Generate CAD</button>
      </form>

      <h2>Live Spec Preview</h2>
      <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 6 }}>
        {JSON.stringify(spec, null, 2)}
      </pre>
    </div>
  )
}

export default App
