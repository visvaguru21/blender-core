import React from 'react'
import {
  Layers,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  FileCode2,
  Terminal,
  Activity,
  ArrowRight,
  Info,
  Box,
  Cpu
} from 'lucide-react'

export default function OverviewTab({ overview, setActiveTab }) {
  const stages = [
    { name: '1. DEFINE', desc: 'Requirements, dimensions, and functional constraints.', role: 'Requirements' },
    { name: '2. SPEC', desc: 'PartSpec JSON generation & schema validation (G1 Gate).', role: 'Specification' },
    { name: '3. PLAN', desc: 'Capability selection, toolchains, and boundary checks.', role: 'Orchestration' },
    { name: '4. BUILD', desc: 'Blender MCP scene mutations, scripts, or geometry nodes.', role: 'Execution' },
    { name: '5. VERIFY', desc: 'Independent G2 (Dim) & G3 (Topology) evaluation.', role: 'Verification' },
    { name: '6. REVIEW', desc: 'G4 ManufacturingEvaluator fit & slicer audit.', role: 'Manufacturing' },
    { name: '7. SHIP', desc: 'Direct-evidence releases with SHA-256 artifact manifest.', role: 'Release' },
  ]

  const gates = overview?.gates || [
    { id: 'G1', name: 'PartSpec Schema Validation', evaluator: 'blender_core.spec.validate_spec', type: 'schema_gate', description: 'Validates parametric part specifications against jsonschema and clearances.' },
    { id: 'G2', name: 'Dimensional Tolerance', evaluator: 'evaluators.DimensionalEvaluator', type: 'evaluator_class', description: 'Measures bounding box and feature clearances against required tolerance.' },
    { id: 'G3', name: 'Watertight Topology', evaluator: 'evaluators.TopologyEvaluator', type: 'evaluator_class', description: 'Validates mesh watertightness, manifold integrity, and surface validity.' },
    { id: 'G4', name: 'Manufacturing Readiness', evaluator: 'evaluators.ManufacturingEvaluator', type: 'evaluator_class', description: 'Audits build volume fit and slicer readiness.' }
  ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      {/* Hero Card with Scope Definition */}
      <div style={{
        background: 'linear-gradient(135deg, rgba(15, 23, 42, 0.9) 0%, rgba(30, 41, 59, 0.5) 100%)',
        border: '1px solid #1e293b',
        borderRadius: 16,
        padding: 24,
        position: 'relative',
        overflow: 'hidden'
      }}>
        <div style={{
          position: 'absolute',
          top: -40,
          right: -40,
          width: 220,
          height: 220,
          borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(56, 189, 248, 0.12) 0%, transparent 70%)',
          pointerEvents: 'none'
        }} />

        <div style={{ maxWidth: 900 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
            <span style={{
              background: '#0284c7',
              color: '#fff',
              fontSize: 11,
              fontWeight: 800,
              padding: '3px 9px',
              borderRadius: 6
            }}>
              ACTIVE SCOPE
            </span>
            <span style={{ color: '#38bdf8', fontWeight: 600, fontSize: 13, fontFamily: 'monospace' }}>
              request → Blender MCP → active Blender scene → evaluated geometry → snapshot/export
            </span>
          </div>

          <h2 style={{ margin: '0 0 10px', fontSize: 24, fontWeight: 800, color: '#f8fafc', letterSpacing: '-0.5px' }}>
            Blender-First Scene Automation & Verification Architecture
          </h2>

          <p style={{ margin: '0 0 16px', color: '#94a3b8', fontSize: 14, lineHeight: 1.6 }}>
            Blender is the single authoritative geometry engine. Changes to models and scenes are executed through
            tool contracts via Blender MCP, verified with independent evaluators, and preserved in immutable task manifests.
          </p>

          <div style={{
            background: 'rgba(2, 6, 23, 0.6)',
            border: '1px solid rgba(51, 65, 85, 0.5)',
            borderRadius: 10,
            padding: '12px 16px',
            display: 'flex',
            alignItems: 'flex-start',
            gap: 12
          }}>
            <Info size={18} color="#38bdf8" style={{ marginTop: 2, flexShrink: 0 }} />
            <div style={{ fontSize: 13, color: '#cbd5e1', lineHeight: 1.5 }}>
              <strong style={{ color: '#38bdf8' }}>Scope Integrity & Documented Exception (docs/SCOPE.md):</strong>{' '}
              {overview?.scope_exception || 'scripts/web_ui.py and the frontend/ application are authorized development tooling to host the developer architecture dashboard, live system doctor, benchmark runner, and repository capability explorer. The legacy FDM optimizer is retained as an embedded studio tab for historical reference.'}
            </div>
          </div>
        </div>
      </div>

      {/* Metrics Row */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
        gap: 16
      }}>
        <div style={{
          background: '#0f172a',
          border: '1px solid #1e293b',
          borderRadius: 12,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 6
        }}>
          <span style={{ color: '#94a3b8', fontSize: 12, fontWeight: 600 }}>LIVE TESTS COLLECTED</span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
            <span style={{ fontSize: 28, fontWeight: 800, color: '#10b981' }}>
              {overview?.test_collection_count ?? 'Unavailable'}
            </span>
            <span style={{ fontSize: 12, color: '#64748b' }}>via pytest --collect-only -q</span>
          </div>
          <span style={{ color: '#94a3b8', fontSize: 11 }}>
            {overview?.test_collection_status === 'AVAILABLE' ? 'Computed dynamically' : 'Collection unavailable; no fallback count shown'}
          </span>
        </div>

        <div style={{
          background: '#0f172a',
          border: '1px solid #1e293b',
          borderRadius: 12,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 6
        }}>
          <span style={{ color: '#94a3b8', fontSize: 12, fontWeight: 600 }}>REGISTERED SKILLS</span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
            <span style={{ fontSize: 28, fontWeight: 800, color: '#38bdf8' }}>
              {overview?.skills_count ?? '—'}
            </span>
            <span style={{ fontSize: 12, color: '#64748b' }}>in .agents/skills/</span>
          </div>
          <span style={{ color: '#94a3b8', fontSize: 11 }}>Derived from the capability registry</span>
        </div>

        <div style={{
          background: '#0f172a',
          border: '1px solid #1e293b',
          borderRadius: 12,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 6
        }}>
          <span style={{ color: '#94a3b8', fontSize: 12, fontWeight: 600 }}>AUTOMATED BENCHMARKS</span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
            <span style={{ fontSize: 28, fontWeight: 800, color: '#a855f7' }}>
              {overview?.benchmarks_count ?? 10}
            </span>
            <span style={{ fontSize: 12, color: '#64748b' }}>executable scenarios</span>
          </div>
          <span style={{ color: '#94a3b8', fontSize: 11 }}>Async worker dispatch & evaluation</span>
        </div>

        <div style={{
          background: '#0f172a',
          border: '1px solid #1e293b',
          borderRadius: 12,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 6
        }}>
          <span style={{ color: '#94a3b8', fontSize: 12, fontWeight: 600 }}>CORE TOOLCHAINS</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 4 }}>
            <span style={{ background: 'rgba(249, 115, 22, 0.15)', color: '#fb923c', padding: '2px 8px', borderRadius: 6, fontSize: 11, fontWeight: 700 }}>Blender 5.2</span>
            <span style={{ background: 'rgba(16, 185, 129, 0.15)', color: '#34d399', padding: '2px 8px', borderRadius: 6, fontSize: 11, fontWeight: 700 }}>Bambu P1S</span>
          </div>
          <span style={{ color: '#94a3b8', fontSize: 11, marginTop: 4 }}>Smart Remesh (Instant Meshes) active</span>
        </div>
      </div>

      {/* 7-Stage Lifecycle Visualizer */}
      <div style={{
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: 16,
        padding: 24
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#f8fafc' }}>
              6-Stage CAD Lifecycle & Release Gates
            </h3>
            <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
              Every part transitions through verified lifecycle states with immutable evidence requirement gates.
            </p>
          </div>
          <button
            onClick={() => setActiveTab('features')}
            style={{
              background: 'transparent',
              border: '1px solid #334155',
              color: '#38bdf8',
              borderRadius: 6,
              padding: '6px 12px',
              fontSize: 12,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 6
            }}
          >
            <span>View Feature Matrix</span>
            <ArrowRight size={14} />
          </button>
        </div>

        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
          gap: 12
        }}>
          {stages.map((stage, idx) => (
            <div key={stage.name} style={{
              background: '#1e293b',
              border: '1px solid #334155',
              borderRadius: 10,
              padding: 14,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between'
            }}>
              <div>
                <span style={{
                  fontSize: 10,
                  fontWeight: 800,
                  color: '#38bdf8',
                  background: 'rgba(56, 189, 248, 0.1)',
                  padding: '2px 6px',
                  borderRadius: 4
                }}>
                  {stage.role}
                </span>
                <h4 style={{ margin: '8px 0 4px', fontSize: 13, fontWeight: 700, color: '#f8fafc' }}>
                  {stage.name}
                </h4>
                <p style={{ margin: 0, fontSize: 12, color: '#94a3b8', lineHeight: 1.4 }}>
                  {stage.desc}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Release Gates Breakdown */}
      <div style={{
        background: '#0f172a',
        border: '1px solid #1e293b',
        borderRadius: 16,
        padding: 24
      }}>
        <h3 style={{ margin: '0 0 4px', fontSize: 16, fontWeight: 700, color: '#f8fafc' }}>
          Independent Verification Gate Architecture
        </h3>
        <p style={{ margin: '0 0 16px', color: '#94a3b8', fontSize: 13 }}>
          Evaluators audit actual task artifacts. G1 is schema-validation; G2, G3, and G4 are independent evaluator classes in <code style={{ color: '#38bdf8' }}>evaluators.py</code>.
        </p>

        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
          gap: 16
        }}>
          {gates.map((g) => (
            <div key={g.id} style={{
              background: '#131d31',
              border: '1px solid #22324f',
              borderRadius: 10,
              padding: 16
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <span style={{
                  background: g.id === 'G1' ? '#0284c7' : (g.id === 'G2' ? '#10b981' : (g.id === 'G3' ? '#8b5cf6' : '#f59e0b')),
                  color: '#fff',
                  fontSize: 12,
                  fontWeight: 800,
                  padding: '2px 8px',
                  borderRadius: 6
                }}>
                  {g.id}
                </span>
                <span style={{
                  fontSize: 11,
                  color: '#94a3b8',
                  fontFamily: 'monospace',
                  background: '#1e293b',
                  padding: '2px 6px',
                  borderRadius: 4
                }}>
                  {g.type}
                </span>
              </div>
              <h4 style={{ margin: '0 0 6px', fontSize: 14, color: '#f8fafc' }}>{g.name}</h4>
              <p style={{ margin: '0 0 10px', fontSize: 12, color: '#94a3b8', lineHeight: 1.4 }}>{g.description}</p>
              <div style={{ fontSize: 11, color: '#64748b', fontFamily: 'monospace' }}>
                Evaluator: <span style={{ color: '#38bdf8' }}>{g.evaluator}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
