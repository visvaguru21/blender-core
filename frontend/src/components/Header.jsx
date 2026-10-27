import React, { useState } from 'react'
import {
  Compass,
  LayoutGrid,
  Activity,
  Cpu,
  Gauge,
  FolderGit2,
  Terminal,
  Printer,
  GitBranch,
  CheckCircle2,
  ExternalLink,
  Sparkles,
  Box,
  Upload
} from 'lucide-react'

export default function Header({ activeTab, setActiveTab, overview, doctorStatus }) {
  const [showAdvanced, setShowAdvanced] = useState(false)
  const tabs = [
    { id: 'home', label: 'Start here', icon: Compass },
    { id: 'modeling', label: '3D Viewer & Comments', icon: Compass },
    { id: 'build123d', label: 'Create a part', icon: Box },
    { id: 'user-model', label: 'Edit a model', icon: Upload },
    { id: 'overview', label: 'Overview & Scope', icon: Compass },
    { id: 'features', label: 'Feature Matrix', icon: LayoutGrid, count: '27' },
    { id: 'doctor', label: 'System Doctor', icon: Activity, badge: doctorStatus },
    { id: 'skills', label: 'Skills', icon: Cpu, count: overview?.skills_count },
    { id: 'lithophane', label: 'Make a lithophane', icon: Sparkles, tag: 'Experimental' },
    { id: 'benchmarks', label: 'Benchmarks', icon: Gauge, count: '10' },
    { id: 'artifacts', label: 'Artifacts', icon: FolderGit2 },
    { id: 'blender', label: 'Blender MCP', icon: Terminal },
    { id: 'optimizer', label: 'Optimizer Studio', icon: Printer, tag: 'Legacy' },
  ]

  return (
    <header style={{
      background: 'linear-gradient(180deg, #0f172a 0%, #0b1120 100%)',
      borderBottom: '1px solid #1e293b',
      position: 'sticky',
      top: 0,
      zIndex: 50
    }}>
      {/* Top Bar: Title & Global Metrics */}
      <div style={{
        maxWidth: 1400,
        margin: '0 auto',
        padding: '14px 24px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 12
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <div style={{
            width: 36,
            height: 36,
            borderRadius: 10,
            background: 'linear-gradient(135deg, #0284c7 0%, #6366f1 100%)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 4px 12px rgba(2, 132, 199, 0.35)'
          }}>
            <Terminal size={20} color="#fff" />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <h1 style={{
                margin: 0,
                fontSize: 18,
                fontWeight: 800,
                letterSpacing: '-0.4px',
                color: '#f8fafc'
              }}>
                blender-core
              </h1>
              <span style={{
                background: 'rgba(56, 189, 248, 0.15)',
                color: '#38bdf8',
                border: '1px solid rgba(56, 189, 248, 0.3)',
                fontSize: 10,
                fontWeight: 700,
                padding: '2px 7px',
                borderRadius: 5,
                textTransform: 'uppercase',
                letterSpacing: '0.5px'
              }}>
                Local workspace
              </span>
              <span style={{
                background: 'rgba(16, 185, 129, 0.15)',
                color: '#34d399',
                border: '1px solid rgba(16, 185, 129, 0.3)',
                fontSize: 11,
                fontWeight: 600,
                padding: '2px 8px',
                borderRadius: 9999,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5
              }}>
                <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#10b981' }}></span>
                Blender & CAD
              </span>
            </div>
            <p style={{ margin: '2px 0 0', color: '#94a3b8', fontSize: 12 }}>
              Create a part, edit a model, or turn a photo into relief.
            </p>
          </div>
        </div>

        {/* Global Stats Pills */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          {showAdvanced && overview?.git_revision && (
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              background: '#1e293b',
              border: '1px solid #334155',
              padding: '4px 10px',
              borderRadius: 8,
              fontSize: 12,
              color: '#cbd5e1'
            }}>
              <GitBranch size={13} color="#94a3b8" />
              <span>{overview.git_branch}</span>
              <span style={{ color: '#64748b' }}>@</span>
              <span style={{ fontFamily: 'monospace', color: '#38bdf8' }}>{overview.git_revision}</span>
            </div>
          )}

          {showAdvanced && <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            background: '#1e293b',
            border: '1px solid #334155',
            padding: '4px 10px',
            borderRadius: 8,
            fontSize: 12,
            color: '#cbd5e1'
          }}>
            <CheckCircle2 size={13} color="#10b981" />
            <span style={{ fontWeight: 600, color: '#f8fafc' }}>
              {overview?.test_collection_count ?? '—'}
            </span>
            <span style={{ color: '#94a3b8' }}>tests collected</span>
          </div>}
        </div>
      </div>

      {/* Tabs Navigation Bar */}
      <nav style={{
        maxWidth: 1400,
        margin: '0 auto',
        padding: '0 24px',
        display: 'flex',
        gap: 6,
        overflowX: 'auto'
      }}>
        {tabs.filter(tab => showAdvanced || ['home', 'build123d', 'user-model', 'lithophane', activeTab].includes(tab.id)).map((tab) => {
          const Icon = tab.icon
          const isActive = activeTab === tab.id
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              aria-current={isActive ? 'page' : undefined}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 7,
                padding: '10px 14px',
                border: 'none',
                borderBottom: isActive ? '2px solid #38bdf8' : '2px solid transparent',
                background: isActive ? 'rgba(56, 189, 248, 0.08)' : 'transparent',
                color: isActive ? '#38bdf8' : '#94a3b8',
                fontWeight: isActive ? 600 : 500,
                fontSize: 13,
                cursor: 'pointer',
                whiteSpace: 'nowrap',
                transition: 'all 0.15s ease',
                borderRadius: '6px 6px 0 0'
              }}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
              {tab.count && (
                <span style={{
                  background: isActive ? 'rgba(56, 189, 248, 0.2)' : '#1e293b',
                  color: isActive ? '#38bdf8' : '#64748b',
                  fontSize: 11,
                  padding: '1px 6px',
                  borderRadius: 10,
                  fontWeight: 600
                }}>
                  {tab.count}
                </span>
              )}
              {tab.tag && (
                <span style={{
                  background: 'rgba(234, 179, 8, 0.15)',
                  color: '#eab308',
                  fontSize: 10,
                  padding: '1px 5px',
                  borderRadius: 4,
                  fontWeight: 700
                }}>
                  {tab.tag}
                </span>
              )}
            </button>
          )
        })}
        <button aria-expanded={showAdvanced} onClick={() => setShowAdvanced(value => !value)} style={{color:'#cbd5e1',background:'transparent',border:'1px solid #334155',borderRadius:6,padding:'8px 12px'}}>Advanced diagnostics & legacy tools</button>
      </nav>
    </header>
  )
}
