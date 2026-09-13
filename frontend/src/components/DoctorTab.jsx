import React, { useState, useEffect } from 'react'
import {
  Activity,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  RefreshCw,
  FolderCheck,
  Cpu,
  Terminal,
  Network
} from 'lucide-react'

export default function DoctorTab({ onStatusUpdate }) {
  const [doctor, setDoctor] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    runDoctor()
  }, [])

  const runDoctor = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await fetch('/api/repo/doctor')
      if (!res.ok) throw new Error(`HTTP ${res.status}: Doctor check failed`)
      const data = await res.json()
      setDoctor(data)
      if (onStatusUpdate) onStatusUpdate(data.overall_status)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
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
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: '#f8fafc' }}>
              System Health & Environment Doctor
            </h2>
            {doctor && (
              <span style={{
                background: doctor.overall_status === 'OK' ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.15)',
                color: doctor.overall_status === 'OK' ? '#34d399' : '#f87171',
                border: `1px solid ${doctor.overall_status === 'OK' ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`,
                padding: '3px 9px',
                borderRadius: 9999,
                fontSize: 11,
                fontWeight: 700,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5
              }}>
                {doctor.overall_status === 'OK' ? <CheckCircle2 size={13} /> : <AlertTriangle size={13} />}
                STATUS: {doctor.overall_status}
              </span>
            )}
          </div>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Live verification of CAD binaries, Blender 5.2 extensions, Python packages, ports, and workspace storage.
          </p>
        </div>

        <button
          onClick={runDoctor}
          disabled={loading}
          style={{
            background: '#0284c7',
            color: '#fff',
            border: 'none',
            borderRadius: 8,
            padding: '8px 16px',
            fontSize: 13,
            fontWeight: 600,
            cursor: loading ? 'not-allowed' : 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            boxShadow: '0 2px 8px rgba(2, 132, 199, 0.3)'
          }}
        >
          <RefreshCw size={14} className={loading ? 'spin' : ''} />
          <span>{loading ? 'Running Diagnostics…' : 'Run Health Check'}</span>
        </button>
      </div>

      {error && (
        <div style={{ padding: 16, background: 'rgba(239, 68, 68, 0.1)', border: '1px solid #ef4444', borderRadius: 10, color: '#fca5a5', fontSize: 13 }}>
          {error}
        </div>
      )}

      {doctor && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
          {/* 1. Binaries */}
          <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 12, padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <Terminal size={18} color="#38bdf8" />
              <h3 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: '#f8fafc' }}>Core Binaries</h3>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {Object.entries(doctor.binaries || {}).map(([name, info]) => (
                <div key={name} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12, paddingBottom: 8, borderBottom: '1px solid #1e293b' }}>
                  <div>
                    <span style={{ fontWeight: 600, color: '#f8fafc', textTransform: 'capitalize' }}>{name}</span>
                    <div style={{ color: '#64748b', fontSize: 11, fontFamily: 'monospace' }}>
                      {info.path || 'Not found'}
                    </div>
                  </div>
                  {info.available ? (
                    <span style={{ color: '#34d399', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                      <CheckCircle2 size={13} /> {info.version ? info.version.slice(0, 18) : 'Ready'}
                    </span>
                  ) : (
                    <span style={{ color: '#f87171', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                      <XCircle size={13} /> Missing
                    </span>
                  )}
                </div>
              ))}

              {/* Bambu Studio */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12, paddingTop: 4 }}>
                <div>
                  <span style={{ fontWeight: 600, color: '#f8fafc' }}>Bambu Studio CLI</span>
                  <div style={{ color: '#64748b', fontSize: 11 }}>P1S 0.4 Profile</div>
                </div>
                {doctor.bambu_studio?.cli_responsive ? (
                  <span style={{ color: '#34d399', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <CheckCircle2 size={13} /> Responsive
                  </span>
                ) : (
                  <span style={{ color: '#fbbf24', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
                    <AlertTriangle size={13} /> App only
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* 2. Python Packages */}
          <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 12, padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <Cpu size={18} color="#a855f7" />
              <h3 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: '#f8fafc' }}>Python Dependencies</h3>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              {Object.entries(doctor.python_packages || {}).map(([pkg, info]) => (
                <div key={pkg} style={{
                  background: '#131d31',
                  border: '1px solid #1e293b',
                  borderRadius: 8,
                  padding: '8px 10px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  fontSize: 12
                }}>
                  <span style={{ color: '#cbd5e1', fontWeight: 500 }}>{pkg}</span>
                  {info.available ? (
                    <span style={{ color: '#34d399', fontSize: 11, fontWeight: 600 }}>
                      ✓ {info.version ? info.version.slice(0, 8) : 'ok'}
                    </span>
                  ) : (
                    <span style={{ color: '#f87171', fontSize: 11, fontWeight: 600 }}>
                      ✗ Missing
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* 3. Smart Remesh Extension */}
          <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 12, padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <Activity size={18} color="#10b981" />
              <h3 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: '#f8fafc' }}>Blender 5.2 Smart Remesh</h3>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: '#cbd5e1' }}>Extension Directory</span>
                {doctor.smart_remesh?.extension_installed ? (
                  <span style={{ color: '#34d399', fontWeight: 600 }}>✓ Installed</span>
                ) : (
                  <span style={{ color: '#fbbf24', fontWeight: 600 }}>Not found</span>
                )}
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: '#cbd5e1' }}>Instant Meshes Organic Engine</span>
                {doctor.smart_remesh?.instant_meshes_ready ? (
                  <span style={{ color: '#34d399', fontWeight: 600 }}>✓ Executable</span>
                ) : (
                  <span style={{ color: '#f87171', fontWeight: 600 }}>Not ready</span>
                )}
              </div>
              <div style={{ marginTop: 6, fontSize: 11, color: '#64748b', fontFamily: 'monospace', wordBreak: 'break-all' }}>
                Path: {doctor.smart_remesh?.extension_path || 'None'}
              </div>
            </div>
          </div>

          {/* 4. Storage & Directories */}
          <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 12, padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <FolderCheck size={18} color="#f59e0b" />
              <h3 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: '#f8fafc' }}>Storage Permissions</h3>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 12 }}>
              {Object.entries(doctor.directories || {}).map(([name, info]) => (
                <div key={name} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <span style={{ fontWeight: 600, color: '#cbd5e1' }}>{name}/</span>
                    <div style={{ color: '#64748b', fontSize: 11 }}>Workspace relative</div>
                  </div>
                  {info.writable ? (
                    <span style={{ color: '#34d399', fontWeight: 600 }}>✓ Writable</span>
                  ) : (
                    <span style={{ color: '#f87171', fontWeight: 600 }}>✗ Read only</span>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* 5. Network Ports */}
          <div style={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 12, padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <Network size={18} color="#38bdf8" />
              <h3 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: '#f8fafc' }}>Service Ports</h3>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 12 }}>
              {Object.entries(doctor.ports || {}).map(([port, info]) => (
                <div key={port} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ color: '#cbd5e1' }}>
                    Port {port} {port === '8080' ? '(Web UI)' : (port === '8765' ? '(Bridge)' : '(ParamaCraft)')}
                  </span>
                  <span style={{ color: info.in_use ? '#38bdf8' : '#34d399', fontWeight: 600 }}>
                    {info.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
