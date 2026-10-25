import React, { useState, useEffect } from 'react'
import { apiFetch } from '../api'
import {
  FolderGit2,
  FileCheck,
  CheckCircle2,
  XCircle,
  Clock,
  ExternalLink,
  ShieldAlert,
  Search
} from 'lucide-react'

export default function ArtifactsTab() {
  const [artifacts, setArtifacts] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [selectedTask, setSelectedTask] = useState(null)

  useEffect(() => {
    fetchArtifacts()
  }, [])

  const fetchArtifacts = async () => {
    setLoading(true)
    try {
      const res = await apiFetch('/api/repo/artifacts')
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load artifacts`)
      const data = await res.json()
      setArtifacts(data.artifacts || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const filtered = artifacts.filter((a) =>
    search === '' || a.task_id.toLowerCase().includes(search.toLowerCase())
  )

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
          <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: '#f8fafc' }}>
            Task Manifests & Artifact Evidence Explorer
          </h2>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Inspect revisioned task runs in <code style={{ color: '#38bdf8' }}>artifacts/</code>, state.json, and gate evaluations.
          </p>
        </div>

        <div style={{ position: 'relative' }}>
          <Search size={14} color="#64748b" style={{ position: 'absolute', left: 10, top: 9 }} />
          <input
            type="text"
            placeholder="Search task ID..."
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

      {loading ? (
        <div style={{ padding: 40, textAlign: 'center', color: '#94a3b8' }}>
          Scanning artifacts workspace...
        </div>
      ) : error ? (
        <div style={{ padding: 16, background: 'rgba(239, 68, 68, 0.1)', border: '1px solid #ef4444', borderRadius: 10, color: '#fca5a5' }}>
          {error}
        </div>
      ) : filtered.length === 0 ? (
        <div style={{ padding: 40, textAlign: 'center', color: '#64748b', background: '#0f172a', borderRadius: 12, border: '1px solid #1e293b' }}>
          No task artifacts found matching search.
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
          {filtered.map((task) => (
            <div
              key={task.task_id}
              onClick={() => setSelectedTask(task)}
              style={{
                background: '#0f172a',
                border: selectedTask?.task_id === task.task_id ? '1px solid #38bdf8' : '1px solid #1e293b',
                borderRadius: 12,
                padding: 16,
                cursor: 'pointer',
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
                transition: 'border-color 0.15s ease'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 700, fontSize: 13, color: '#f8fafc', fontFamily: 'monospace' }}>
                  {task.task_id}
                </span>
                <span style={{
                  background: task.status === 'SHIP' ? 'rgba(16, 185, 129, 0.15)' : 'rgba(56, 189, 248, 0.15)',
                  color: task.status === 'SHIP' ? '#34d399' : '#38bdf8',
                  padding: '2px 7px',
                  borderRadius: 4,
                  fontSize: 10,
                  fontWeight: 700
                }}>
                  {task.status}
                </span>
              </div>

              <div style={{ fontSize: 12, color: '#94a3b8' }}>
                Path: <span style={{ color: '#cbd5e1', fontFamily: 'monospace' }}>{task.path}</span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11, color: '#64748b', borderTop: '1px solid #1e293b', paddingTop: 8 }}>
                <span>{task.file_count} files</span>
                <span>{new Date(task.updated_at).toLocaleDateString()}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
