import React, { useState, useEffect } from 'react'
import {
  Search,
  Filter,
  CheckCircle2,
  Clock,
  Archive,
  ExternalLink,
  ChevronDown,
  ChevronRight,
  Shield,
  Layers,
  Wrench
} from 'lucide-react'

export default function FeatureMatrixTab() {
  const [features, setFeatures] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [scopeFilter, setScopeFilter] = useState('ALL')
  const [categoryFilter, setCategoryFilter] = useState('ALL')
  const [expandedId, setExpandedId] = useState(null)

  useEffect(() => {
    fetchFeatures()
  }, [])

  const fetchFeatures = async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/repo/features')
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load feature catalog`)
      const data = await res.json()
      setFeatures(data.features || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const categories = ['ALL', ...new Set(features.map(f => f.category))]

  const filteredFeatures = features.filter((f) => {
    const matchesSearch =
      search === '' ||
      f.name.toLowerCase().includes(search.toLowerCase()) ||
      f.description.toLowerCase().includes(search.toLowerCase()) ||
      f.code_path.toLowerCase().includes(search.toLowerCase())

    const matchesStatus = statusFilter === 'ALL' || f.status === statusFilter
    const matchesScope = scopeFilter === 'ALL' || f.scope === scopeFilter
    const matchesCategory = categoryFilter === 'ALL' || f.category === categoryFilter

    return matchesSearch && matchesStatus && matchesScope && matchesCategory
  })

  const getStatusBadge = (status) => {
    switch (status) {
      case 'IMPLEMENTED':
        return (
          <span style={{
            background: 'rgba(16, 185, 129, 0.15)',
            color: '#34d399',
            border: '1px solid rgba(16, 185, 129, 0.3)',
            padding: '3px 8px',
            borderRadius: 6,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4
          }}>
            <CheckCircle2 size={12} />
            IMPLEMENTED
          </span>
        )
      case 'WORK_IN_PROGRESS':
        return (
          <span style={{
            background: 'rgba(234, 179, 8, 0.15)',
            color: '#fbbf24',
            border: '1px solid rgba(234, 179, 8, 0.3)',
            padding: '3px 8px',
            borderRadius: 6,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4
          }}>
            <Clock size={12} />
            WORK IN PROGRESS
          </span>
        )
      case 'REFERENCE_ONLY':
        return (
          <span style={{
            background: 'rgba(168, 85, 247, 0.15)',
            color: '#c084fc',
            border: '1px solid rgba(168, 85, 247, 0.3)',
            padding: '3px 8px',
            borderRadius: 6,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4
          }}>
            <Archive size={12} />
            REFERENCE ONLY
          </span>
        )
      default:
        return (
          <span style={{
            background: 'rgba(148, 163, 184, 0.15)',
            color: '#cbd5e1',
            padding: '3px 8px',
            borderRadius: 6,
            fontSize: 11
          }}>
            {status}
          </span>
        )
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Control Bar: Search & Filters */}
      <div style={{
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: 14,
        padding: 16,
        display: 'flex',
        flexDirection: 'column',
        gap: 14
      }}>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          {/* Search Input */}
          <div style={{
            position: 'relative',
            flex: '1 1 280px'
          }}>
            <Search size={16} color="#64748b" style={{ position: 'absolute', left: 12, top: 11 }} />
            <input
              type="text"
              placeholder="Search features by name, description, code path..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{
                width: '100%',
                padding: '9px 12px 9px 36px',
                background: '#1e293b',
                border: '1px solid #334155',
                borderRadius: 8,
                color: '#f8fafc',
                fontSize: 13
              }}
            />
          </div>

          {/* Status Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ fontSize: 12, color: '#94a3b8' }}>Status:</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              style={{
                background: '#1e293b',
                color: '#f8fafc',
                border: '1px solid #334155',
                borderRadius: 8,
                padding: '8px 12px',
                fontSize: 13
              }}
            >
              <option value="ALL">All Statuses</option>
              <option value="IMPLEMENTED">Implemented (Active)</option>
              <option value="WORK_IN_PROGRESS">Work in Progress (Experimental)</option>
              <option value="REFERENCE_ONLY">Reference / Retained</option>
            </select>
          </div>

          {/* Scope Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ fontSize: 12, color: '#94a3b8' }}>Scope:</span>
            <select
              value={scopeFilter}
              onChange={(e) => setScopeFilter(e.target.value)}
              style={{
                background: '#1e293b',
                color: '#f8fafc',
                border: '1px solid #334155',
                borderRadius: 8,
                padding: '8px 12px',
                fontSize: 13
              }}
            >
              <option value="ALL">All Scopes</option>
              <option value="IN_SCOPE">In Scope (Blender-first)</option>
              <option value="OUT_OF_SCOPE">Out of Scope (Historical)</option>
            </select>
          </div>

          {/* Category Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ fontSize: 12, color: '#94a3b8' }}>Category:</span>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              style={{
                background: '#1e293b',
                color: '#f8fafc',
                border: '1px solid #334155',
                borderRadius: 8,
                padding: '8px 12px',
                fontSize: 13
              }}
            >
              {categories.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Filter Summary Bar */}
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontSize: 12,
          color: '#94a3b8',
          borderTop: '1px solid #1e293b',
          paddingTop: 10
        }}>
          <div>
            Showing <strong style={{ color: '#f8fafc' }}>{filteredFeatures.length}</strong> of{' '}
            <strong style={{ color: '#f8fafc' }}>{features.length}</strong> cataloged capabilities
          </div>
          <div style={{ display: 'flex', gap: 14 }}>
            <span>🟢 Implemented: {features.filter(f => f.status === 'IMPLEMENTED').length}</span>
            <span>🟡 WIP: {features.filter(f => f.status === 'WORK_IN_PROGRESS').length}</span>
            <span>🟣 Reference: {features.filter(f => f.status === 'REFERENCE_ONLY').length}</span>
          </div>
        </div>
      </div>

      {loading ? (
        <div style={{ padding: 40, textAlign: 'center', color: '#94a3b8' }}>
          Loading live capability registry...
        </div>
      ) : error ? (
        <div style={{ padding: 24, background: 'rgba(239, 68, 68, 0.1)', border: '1px solid #ef4444', borderRadius: 10, color: '#fca5a5' }}>
          {error}
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {filteredFeatures.map((item) => {
            const isExpanded = expandedId === item.id
            return (
              <div
                key={item.id}
                style={{
                  background: '#0f172a',
                  border: isExpanded ? '1px solid #38bdf8' : '1px solid #1e293b',
                  borderRadius: 12,
                  transition: 'border-color 0.15s ease',
                  overflow: 'hidden'
                }}
              >
                {/* Header Row */}
                <div
                  onClick={() => setExpandedId(isExpanded ? null : item.id)}
                  style={{
                    padding: '14px 18px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    cursor: 'pointer',
                    userSelect: 'none',
                    gap: 16
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12, flex: 1 }}>
                    <button style={{
                      background: 'transparent',
                      border: 'none',
                      color: '#64748b',
                      padding: 0,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center'
                    }}>
                      {isExpanded ? <ChevronDown size={18} color="#38bdf8" /> : <ChevronRight size={18} />}
                    </button>

                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <span style={{ fontWeight: 700, fontSize: 14, color: '#f8fafc' }}>
                          {item.name}
                        </span>
                        <span style={{
                          fontSize: 10,
                          fontWeight: 600,
                          color: '#94a3b8',
                          background: '#1e293b',
                          padding: '2px 7px',
                          borderRadius: 4
                        }}>
                          {item.category}
                        </span>
                      </div>
                      <p style={{ margin: '3px 0 0', color: '#94a3b8', fontSize: 12 }}>
                        {item.description}
                      </p>
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <span style={{
                      fontSize: 11,
                      fontWeight: 600,
                      color: item.scope === 'IN_SCOPE' ? '#38bdf8' : '#64748b',
                      background: item.scope === 'IN_SCOPE' ? 'rgba(56, 189, 248, 0.1)' : '#1e293b',
                      padding: '3px 8px',
                      borderRadius: 6
                    }}>
                      {item.scope}
                    </span>
                    {getStatusBadge(item.status)}
                  </div>
                </div>

                {/* Expanded Details Drawer */}
                {isExpanded && (
                  <div style={{
                    background: '#090e1a',
                    borderTop: '1px solid #1e293b',
                    padding: '16px 20px',
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
                    gap: 16,
                    fontSize: 12
                  }}>
                    <div>
                      <span style={{ color: '#64748b', fontWeight: 600 }}>SOURCE CODE / CONTRACT</span>
                      <div style={{ marginTop: 4, fontFamily: 'monospace', color: '#38bdf8' }}>
                        {item.code_path}
                      </div>
                      {item.test_path && (
                        <div style={{ marginTop: 8 }}>
                          <span style={{ color: '#64748b', fontWeight: 600 }}>TEST VERIFICATION</span>
                          <div style={{ marginTop: 2, fontFamily: 'monospace', color: '#34d399' }}>
                            {item.test_path}
                          </div>
                        </div>
                      )}
                    </div>

                    <div>
                      <span style={{ color: '#64748b', fontWeight: 600 }}>LIFECYCLE ROLES</span>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
                        {item.lifecycle_roles?.map((r) => (
                          <span key={r} style={{
                            background: '#1e293b',
                            color: '#cbd5e1',
                            padding: '2px 7px',
                            borderRadius: 4,
                            fontSize: 11
                          }}>
                            {r}
                          </span>
                        )) || <span style={{ color: '#64748b' }}>None</span>}
                      </div>
                      {item.risk_level && (
                        <div style={{ marginTop: 8 }}>
                          <span style={{ color: '#64748b', fontWeight: 600 }}>RISK LEVEL</span>
                          <div style={{ color: item.risk_level === 'high' ? '#f87171' : (item.risk_level === 'medium' ? '#fbbf24' : '#34d399'), marginTop: 2, fontWeight: 600 }}>
                            {item.risk_level.toUpperCase()}
                          </div>
                        </div>
                      )}
                    </div>

                    <div>
                      <span style={{ color: '#64748b', fontWeight: 600 }}>RECOVERY STRATEGIES</span>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
                        {item.recovery_strategies?.map((s) => (
                          <span key={s} style={{
                            background: 'rgba(56, 189, 248, 0.1)',
                            color: '#7dd3fc',
                            padding: '2px 7px',
                            borderRadius: 4,
                            fontSize: 11
                          }}>
                            {s}
                          </span>
                        )) || <span style={{ color: '#64748b' }}>Standard retry</span>}
                      </div>
                      {item.required_tools && item.required_tools.length > 0 && (
                        <div style={{ marginTop: 8 }}>
                          <span style={{ color: '#64748b', fontWeight: 600 }}>REQUIRED TOOLCHAINS</span>
                          <div style={{ color: '#cbd5e1', marginTop: 2 }}>
                            {item.required_tools.join(', ')}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
