import React, { useState, useEffect } from 'react'
import {
  Terminal,
  FileCode2,
  Cpu,
  Search,
  CheckCircle2,
  ExternalLink,
  Code2,
  Copy,
  Check
} from 'lucide-react'

export default function BlenderToolsTab() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [copiedCmd, setCopiedCmd] = useState(null)

  useEffect(() => {
    fetchTools()
  }, [])

  const fetchTools = async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/repo/tools/blender')
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load Blender tools`)
      const json = await res.json()
      setData(json)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const copyToClipboard = (text, id) => {
    navigator.clipboard.writeText(text)
    setCopiedCmd(id)
    setTimeout(() => setCopiedCmd(null), 2000)
  }

  const cliCommands = [
    {
      id: 'doctor',
      name: 'Run Environment Doctor',
      cmd: 'python3 scripts/doctor.py',
      desc: 'Verify Blender binary, Bambu Studio CLI, Smart Remesh extension, and Python packages.'
    },
    {
      id: 'cad_new',
      name: 'Initialize CAD Lifecycle Task',
      cmd: 'python3 scripts/cad.py new my-part',
      desc: 'Creates a revisioned task directory in artifacts/my-part with initial task state.'
    },
    {
      id: 'blender_script',
      name: 'Run Headless Blender Script',
      cmd: 'blender -b -P scripts/blender/smart_remesh_ops.py -- --help',
      desc: 'Executes reviewed Blender script in headless background mode.'
    },
    {
      id: 'remesh_loopdrop',
      name: 'Execute Smart Remesh LoopDrop Pipeline',
      cmd: 'python3 scripts/remesh.py --engine loopdrop --input model.stl --output remeshed.stl',
      desc: 'Performs hard-surface quad cleanup using Blender 5.2 Smart Remesh.'
    },
    {
      id: 'benchmarks',
      name: 'Execute Regression Test Benchmarks',
      cmd: 'pytest tests/test_benchmark_execution.py -v',
      desc: 'Runs the 10 automated lifecycle benchmarks with geometry and error signal QA.'
    }
  ]

  const filteredMcp = data?.mcp_tools?.filter(t =>
    search === '' || t.tool_name.toLowerCase().includes(search.toLowerCase()) || t.description.toLowerCase().includes(search.toLowerCase())
  ) || []

  const filteredScripts = data?.blender_scripts?.filter(s =>
    search === '' || s.script_name.toLowerCase().includes(search.toLowerCase()) || s.docstring.toLowerCase().includes(search.toLowerCase())
  ) || []

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      {loading && <p role="status">Loading tool contracts…</p>}
      {error && <p role="alert">{error}</p>}
      {/* Header Banner */}
      <div style={{
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: 14,
        padding: 20,
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 16
      }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: '#f8fafc' }}>
            Blender MCP Tool Contracts & Procedural Scripts
          </h2>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Authoritative discovery: <strong style={{ color: '#38bdf8' }}>{data?.mcp_tools_count ?? 'unavailable'}</strong> MCP tool schemas & <strong style={{ color: '#34d399' }}>{data?.blender_scripts_count ?? 'unavailable'}</strong> procedural scripts in <code style={{ color: '#38bdf8' }}>scripts/blender/</code>.
          </p>
        </div>

        <div style={{ position: 'relative' }}>
          <Search size={14} color="#64748b" style={{ position: 'absolute', left: 10, top: 9 }} />
          <input
            type="text"
            placeholder="Search tools & scripts..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{
              padding: '7px 10px 7px 30px',
              background: '#1e293b',
              border: '1px solid #334155',
              borderRadius: 6,
              color: '#f8fafc',
              fontSize: 12,
              width: 220
            }}
          />
        </div>
      </div>

      {/* CLI Quick Reference */}
      <div style={{
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: 14,
        padding: 20
      }}>
        <h3 style={{ margin: '0 0 12px', fontSize: 15, fontWeight: 700, color: '#f8fafc' }}>
          Developer CLI Cheat Sheet
        </h3>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {cliCommands.map((item) => (
            <div
              key={item.id}
              style={{
                background: '#131d31',
                border: '1px solid #1e293b',
                borderRadius: 8,
                padding: '10px 14px',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 16
              }}
            >
              <div>
                <span style={{ fontSize: 13, fontWeight: 600, color: '#f8fafc' }}>{item.name}</span>
                <p style={{ margin: '2px 0 6px', fontSize: 12, color: '#94a3b8' }}>{item.desc}</p>
                <code style={{ fontSize: 12, color: '#38bdf8', background: '#090e1a', padding: '3px 8px', borderRadius: 4, display: 'inline-block' }}>
                  {item.cmd}
                </code>
              </div>
              <button
                onClick={() => copyToClipboard(item.cmd, item.id)}
                style={{
                  background: copiedCmd === item.id ? 'rgba(16, 185, 129, 0.2)' : '#1e293b',
                  color: copiedCmd === item.id ? '#34d399' : '#94a3b8',
                  border: '1px solid #334155',
                  borderRadius: 6,
                  padding: '6px 10px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                  fontSize: 11,
                  flexShrink: 0
                }}
              >
                {copiedCmd === item.id ? <Check size={12} /> : <Copy size={12} />}
                <span>{copiedCmd === item.id ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Two Column Grid: MCP Tools vs Scripts */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: 20 }}>
        {/* Left: MCP Tools */}
        <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 14, padding: 18 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Cpu size={18} color="#38bdf8" />
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 700, color: '#f8fafc' }}>
                Blender MCP Tool Contracts ({filteredMcp.length})
              </h3>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, maxHeight: 600, overflowY: 'auto', paddingRight: 4 }}>
            {filteredMcp.map((tool) => (
              <div
                key={tool.tool_name}
                style={{
                  background: '#131d31',
                  border: '1px solid #1e293b',
                  borderRadius: 8,
                  padding: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 4
                }}
              >
                <div style={{ fontWeight: 700, fontSize: 13, color: '#38bdf8', fontFamily: 'monospace' }}>
                  {tool.tool_name}
                </div>
                <div style={{ fontSize: 12, color: '#94a3b8', lineHeight: 1.4 }}>
                  {tool.description || 'Blender MCP Tool Schema'}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right: Procedural Scripts */}
        <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 14, padding: 18 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <FileCode2 size={18} color="#10b981" />
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 700, color: '#f8fafc' }}>
                scripts/blender/ Python Helpers ({filteredScripts.length})
              </h3>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, maxHeight: 600, overflowY: 'auto', paddingRight: 4 }}>
            {filteredScripts.map((script) => (
              <div
                key={script.script_name}
                style={{
                  background: '#131d31',
                  border: '1px solid #1e293b',
                  borderRadius: 8,
                  padding: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 4
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontWeight: 700, fontSize: 13, color: '#34d399', fontFamily: 'monospace' }}>
                    {script.script_name}
                  </span>
                  <span style={{ fontSize: 11, color: '#64748b' }}>
                    {Math.round(script.size_bytes / 1024 * 10) / 10} KB
                  </span>
                </div>
                {script.docstring ? (
                  <div style={{ fontSize: 12, color: '#94a3b8', lineHeight: 1.4 }}>
                    {script.docstring.slice(0, 140)}...
                  </div>
                ) : (
                  <div style={{ fontSize: 11, color: '#64748b', fontStyle: 'italic' }}>
                    Procedural Blender scene generator / automation helper.
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
