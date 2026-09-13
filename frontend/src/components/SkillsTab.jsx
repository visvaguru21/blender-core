import React, { useState, useEffect } from 'react'
import {
  Cpu,
  Shield,
  Layers,
  Wrench,
  AlertCircle,
  HelpCircle,
  Tag,
  CheckCircle2,
  Clock,
  Archive,
  Search
} from 'lucide-react'

export default function SkillsTab() {
  const [skills, setSkills] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [selectedRole, setSelectedRole] = useState('ALL')

  useEffect(() => {
    fetchSkills()
  }, [])

  const fetchSkills = async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/repo/skills')
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load skills directory`)
      const data = await res.json()
      setSkills(data.skills || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const allRoles = ['ALL', 'DEFINE', 'PLAN', 'BUILD', 'VERIFY', 'REVIEW', 'SHIP', 'DIAGNOSE', 'REPAIR', 'MEASURE']

  const filteredSkills = skills.filter((s) => {
    const matchesSearch =
      search === '' ||
      s.skill_id.toLowerCase().includes(search.toLowerCase()) ||
      (s.intents && s.intents.some(i => i.toLowerCase().includes(search.toLowerCase())))

    const matchesRole =
      selectedRole === 'ALL' ||
      (s.lifecycle_roles && s.lifecycle_roles.includes(selectedRole))

    return matchesSearch && matchesRole
  })

  const getStatusBadge = (status) => {
    switch (status) {
      case 'active':
        return (
          <span style={{
            background: 'rgba(16, 185, 129, 0.15)',
            color: '#34d399',
            border: '1px solid rgba(16, 185, 129, 0.3)',
            padding: '2px 7px',
            borderRadius: 6,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4
          }}>
            <CheckCircle2 size={11} /> Supported
          </span>
        )
      case 'experimental':
        return (
          <span style={{
            background: 'rgba(234, 179, 8, 0.15)',
            color: '#fbbf24',
            border: '1px solid rgba(234, 179, 8, 0.3)',
            padding: '2px 7px',
            borderRadius: 6,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4
          }}>
            <Clock size={11} /> Experimental
          </span>
        )
      case 'reference-only':
        return (
          <span style={{
            background: 'rgba(168, 85, 247, 0.15)',
            color: '#c084fc',
            border: '1px solid rgba(168, 85, 247, 0.3)',
            padding: '2px 7px',
            borderRadius: 6,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4
          }}>
            <Archive size={11} /> Reference Only
          </span>
        )
      default:
        return (
          <span style={{ background: '#1e293b', color: '#cbd5e1', padding: '2px 7px', borderRadius: 6, fontSize: 11 }}>
            {status}
          </span>
        )
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Header & Filter Bar */}
      <div style={{
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: 14,
        padding: 16,
        display: 'flex',
        flexDirection: 'column',
        gap: 14
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: '#f8fafc' }}>
              Specialized Agent Skills Directory
            </h2>
            <p style={{ margin: '3px 0 0', color: '#94a3b8', fontSize: 12 }}>
              Audited workflows in <code style={{ color: '#38bdf8' }}>.agents/skills/</code> and registered in <code style={{ color: '#38bdf8' }}>CapabilityRegistry</code>.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            <div style={{ position: 'relative' }}>
              <Search size={14} color="#64748b" style={{ position: 'absolute', left: 10, top: 9 }} />
              <input
                type="text"
                placeholder="Search skills by name or intent..."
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
        </div>

        {/* Roles Filter Bar */}
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center', borderTop: '1px solid #1e293b', paddingTop: 10 }}>
          <span style={{ fontSize: 11, color: '#64748b', fontWeight: 600, marginRight: 4 }}>ROLE:</span>
          {allRoles.map((role) => (
            <button
              key={role}
              onClick={() => setSelectedRole(role)}
              style={{
                background: selectedRole === role ? '#0284c7' : '#1e293b',
                color: selectedRole === role ? '#fff' : '#94a3b8',
                border: 'none',
                borderRadius: 5,
                padding: '4px 9px',
                fontSize: 11,
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              {role}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div style={{ padding: 40, textAlign: 'center', color: '#94a3b8' }}>
          Loading 13 skills from CapabilityRegistry...
        </div>
      ) : error ? (
        <div style={{ padding: 16, background: 'rgba(239, 68, 68, 0.1)', border: '1px solid #ef4444', borderRadius: 10, color: '#fca5a5' }}>
          {error}
        </div>
      ) : (
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
          gap: 16
        }}>
          {filteredSkills.map((s) => (
            <div
              key={s.skill_id}
              style={{
                background: '#0f172a',
                border: '1px solid #1e293b',
                borderRadius: 12,
                padding: 18,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                gap: 14
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10, marginBottom: 8 }}>
                  <h3 style={{ margin: 0, fontSize: 15, fontWeight: 700, color: '#f8fafc' }}>
                    {s.skill_id}
                  </h3>
                  {getStatusBadge(s.status)}
                </div>

                {/* Lifecycle Roles */}
                <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginBottom: 12 }}>
                  {s.lifecycle_roles?.map((r) => (
                    <span key={r} style={{
                      background: 'rgba(56, 189, 248, 0.1)',
                      color: '#38bdf8',
                      fontSize: 10,
                      fontWeight: 700,
                      padding: '2px 6px',
                      borderRadius: 4
                    }}>
                      {r}
                    </span>
                  ))}
                </div>

                {/* Intents */}
                <div style={{ fontSize: 12, color: '#cbd5e1', marginBottom: 10 }}>
                  <span style={{ color: '#64748b' }}>Intents:</span>{' '}
                  {s.intents?.join(', ') || 'general'}
                </div>

                {/* Risk / Cost / Latency Grid */}
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr 1fr 1fr',
                  gap: 8,
                  background: '#131d31',
                  borderRadius: 8,
                  padding: '8px 10px',
                  fontSize: 11,
                  marginBottom: 12
                }}>
                  <div>
                    <span style={{ color: '#64748b', display: 'block' }}>RISK</span>
                    <strong style={{
                      color: s.risk_level === 'high' ? '#f87171' : (s.risk_level === 'medium' ? '#fbbf24' : '#34d399')
                    }}>
                      {s.risk_level?.toUpperCase()}
                    </strong>
                  </div>
                  <div>
                    <span style={{ color: '#64748b', display: 'block' }}>COST</span>
                    <strong style={{ color: '#cbd5e1' }}>{s.estimated_cost?.toUpperCase()}</strong>
                  </div>
                  <div>
                    <span style={{ color: '#64748b', display: 'block' }}>LATENCY</span>
                    <strong style={{ color: '#cbd5e1' }}>{s.expected_latency?.toUpperCase()}</strong>
                  </div>
                </div>

                {/* Tools & Failure Categories */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 11 }}>
                  <div>
                    <span style={{ color: '#64748b' }}>Required Tools:</span>{' '}
                    <span style={{ color: '#f8fafc' }}>
                      {s.required_tools?.length > 0 ? s.required_tools.join(', ') : 'None (Host Python)'}
                    </span>
                  </div>
                  <div>
                    <span style={{ color: '#64748b' }}>Failure Modes:</span>{' '}
                    <span style={{ color: '#fbbf24' }}>
                      {s.failure_categories?.join(', ') || 'None'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Recovery Strategies Footer */}
              <div style={{ borderTop: '1px solid #1e293b', paddingTop: 10, fontSize: 11 }}>
                <span style={{ color: '#64748b', fontWeight: 600 }}>RECOVERY STRATEGIES:</span>
                <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginTop: 4 }}>
                  {s.recovery_strategies?.map((strat) => (
                    <span key={strat} style={{
                      background: '#1e293b',
                      color: '#94a3b8',
                      padding: '2px 6px',
                      borderRadius: 4
                    }}>
                      {strat}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
