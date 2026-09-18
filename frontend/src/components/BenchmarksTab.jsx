import React, { useState, useEffect, useRef } from 'react'
import { apiFetch } from '../api'
import {
  Gauge,
  Play,
  RefreshCw,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Clock,
  Terminal,
  Activity,
  Zap
} from 'lucide-react'

export default function BenchmarksTab() {
  const [benchmarks, setBenchmarks] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [activeJob, setActiveJob] = useState(null)
  const [jobHistory, setJobHistory] = useState([])
  const pollingRef = useRef(null)

  useEffect(() => {
    fetchBenchmarks()
    fetchJobs()
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current)
    }
  }, [])

  const fetchBenchmarks = async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/repo/benchmarks')
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load benchmarks`)
      const data = await res.json()
      setBenchmarks(data.benchmarks || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const fetchJobs = async () => {
    try {
      const res = await fetch('/api/repo/benchmarks/jobs')
      if (res.ok) {
        const data = await res.json()
        setJobHistory(data.jobs || [])
      }
    } catch (err) {
      console.error('Failed to load benchmark jobs:', err)
    }
  }

  const startBenchmark = async (benchmarkId) => {
    setError('')
    try {
      const res = await apiFetch('/api/repo/benchmarks/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ benchmark_id: benchmarkId })
      })
      if (!res.ok) {
        const errData = await res.json()
        throw new Error(errData.error || 'Failed to dispatch benchmark')
      }
      const data = await res.json()
      setActiveJob({ job_id: data.job_id, benchmark_id: benchmarkId, status: 'QUEUED' })
      pollJob(data.job_id)
    } catch (err) {
      setError(err.message)
    }
  }

  const pollJob = (jobId) => {
    if (pollingRef.current) clearInterval(pollingRef.current)
    pollingRef.current = setInterval(async () => {
      try {
        const res = await fetch(`/api/repo/benchmarks/jobs/${jobId}`)
        if (res.ok) {
          const job = await res.json()
          setActiveJob(job)
          if (job.status === 'COMPLETED' || job.status === 'FAILED') {
            clearInterval(pollingRef.current)
            pollingRef.current = null
            fetchJobs()
          }
        }
      } catch (err) {
        console.error('Polling error:', err)
      }
    }, 400)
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
              10 Automated Regression Benchmark Scenarios
            </h2>
            <span style={{
              background: 'rgba(168, 85, 247, 0.15)',
              color: '#c084fc',
              border: '1px solid rgba(168, 85, 247, 0.3)',
              padding: '2px 8px',
              borderRadius: 6,
              fontSize: 11,
              fontWeight: 700
            }}>
              Async Background Runner
            </span>
          </div>
          <p style={{ margin: '4px 0 0', color: '#94a3b8', fontSize: 13 }}>
            Evaluates geometry generation, boolean edge cases, malformed specifications, missing toolchains, and repair fingerprints.
          </p>
        </div>

        <button
          onClick={() => startBenchmark('all')}
          disabled={activeJob?.status === 'RUNNING' || activeJob?.status === 'QUEUED'}
          style={{
            background: 'linear-gradient(135deg, #0284c7 0%, #6366f1 100%)',
            color: '#fff',
            border: 'none',
            borderRadius: 8,
            padding: '9px 18px',
            fontSize: 13,
            fontWeight: 700,
            cursor: activeJob?.status === 'RUNNING' ? 'not-allowed' : 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            boxShadow: '0 4px 12px rgba(2, 132, 199, 0.35)'
          }}
        >
          <Zap size={15} />
          <span>Run All 10 Benchmarks</span>
        </button>
      </div>

      {error && (
        <div style={{ padding: 14, background: 'rgba(239, 68, 68, 0.1)', border: '1px solid #ef4444', borderRadius: 8, color: '#fca5a5', fontSize: 13 }}>
          {error}
        </div>
      )}

      {/* Active Job Telemetry Banner */}
      {activeJob && (
        <div style={{
          background: '#090e1a',
          border: '1px solid #38bdf8',
          borderRadius: 12,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 12
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <span style={{ fontSize: 12, fontWeight: 700, color: '#38bdf8' }}>
                JOB: {activeJob.job_id}
              </span>
              <span style={{ fontSize: 12, color: '#94a3b8' }}>
                ({activeJob.benchmark_id})
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              {activeJob.status === 'RUNNING' || activeJob.status === 'QUEUED' ? (
                <span style={{
                  background: 'rgba(56, 189, 248, 0.15)',
                  color: '#38bdf8',
                  padding: '3px 9px',
                  borderRadius: 6,
                  fontSize: 11,
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6
                }}>
                  <RefreshCw size={12} className="spin" /> {activeJob.status}…
                </span>
              ) : activeJob.status === 'COMPLETED' ? (
                <span style={{
                  background: 'rgba(16, 185, 129, 0.15)',
                  color: '#34d399',
                  padding: '3px 9px',
                  borderRadius: 6,
                  fontSize: 11,
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6
                }}>
                  <CheckCircle2 size={13} /> COMPLETED ({activeJob.duration_ms} ms)
                </span>
              ) : (
                <span style={{
                  background: 'rgba(239, 68, 68, 0.15)',
                  color: '#f87171',
                  padding: '3px 9px',
                  borderRadius: 6,
                  fontSize: 11,
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6
                }}>
                  <XCircle size={13} /> FAILED
                </span>
              )}
            </div>
          </div>

          {/* Job Result Output */}
          {activeJob.result && (
            <div style={{
              background: '#020617',
              border: '1px solid #1e293b',
              borderRadius: 8,
              padding: 12,
              fontSize: 12,
              fontFamily: 'monospace',
              color: '#cbd5e1',
              maxHeight: 200,
              overflowY: 'auto'
            }}>
              <pre style={{ margin: 0 }}>{JSON.stringify(activeJob.result, null, 2)}</pre>
            </div>
          )}

          {activeJob.error && (
            <div style={{ color: '#f87171', fontSize: 12, fontFamily: 'monospace' }}>
              Error: {activeJob.error}
            </div>
          )}
        </div>
      )}

      {/* Benchmarks Grid */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
        gap: 16
      }}>
        {benchmarks.map((b) => (
          <div
            key={b.benchmark_id}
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
                <span style={{
                  fontSize: 12,
                  fontWeight: 700,
                  color: '#38bdf8',
                  fontFamily: 'monospace'
                }}>
                  {b.benchmark_id}
                </span>
              </div>

              <h4 style={{ margin: '0 0 8px', fontSize: 14, color: '#f8fafc', fontWeight: 600 }}>
                {b.scenario}
              </h4>

              <div style={{ fontSize: 12, color: '#94a3b8', lineHeight: 1.4, marginBottom: 8 }}>
                <strong style={{ color: '#cbd5e1' }}>Expected Outcome:</strong> {b.expected_outcome}
              </div>

              <div style={{ fontSize: 12, color: '#94a3b8', lineHeight: 1.4 }}>
                <strong style={{ color: '#cbd5e1' }}>Required Signal:</strong>{' '}
                <span style={{ color: '#34d399', fontFamily: 'monospace' }}>{b.required_signal}</span>
              </div>
            </div>

            <div style={{ borderTop: '1px solid #1e293b', paddingTop: 12, display: 'flex', justifyContent: 'flex-end' }}>
              <button
                data-testid={`btn-run-${b.benchmark_id}`}
                onClick={() => startBenchmark(b.benchmark_id)}
                disabled={activeJob?.status === 'RUNNING' || activeJob?.status === 'QUEUED'}
                style={{
                  background: '#1e293b',
                  color: '#38bdf8',
                  border: '1px solid #334155',
                  borderRadius: 6,
                  padding: '6px 12px',
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  transition: 'all 0.15s ease'
                }}
              >
                <Play size={12} />
                <span>Run Scenario</span>
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
