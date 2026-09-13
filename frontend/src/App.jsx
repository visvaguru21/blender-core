import React, { useState, useEffect } from 'react'
import Header from './components/Header'
import OverviewTab from './components/OverviewTab'
import FeatureMatrixTab from './components/FeatureMatrixTab'
import DoctorTab from './components/DoctorTab'
import SkillsTab from './components/SkillsTab'
import BenchmarksTab from './components/BenchmarksTab'
import ArtifactsTab from './components/ArtifactsTab'
import BlenderToolsTab from './components/BlenderToolsTab'
import OptimizerStudioTab from './components/OptimizerStudioTab'
import LithophaneStudioTab from './components/LithophaneStudioTab'

export default function App() {
  const [activeTab, setActiveTab] = useState('overview')
  const [overview, setOverview] = useState(null)
  const [doctorStatus, setDoctorStatus] = useState('OK')

  useEffect(() => {
    fetchOverview()
  }, [])

  const fetchOverview = async () => {
    try {
      const res = await fetch('/api/repo/overview')
      if (res.ok) {
        const data = await res.json()
        setOverview(data)
      }
    } catch (err) {
      console.error('Failed to load overview:', err)
    }
  }

  return (
    <div style={{ minHeight: '100vh', background: '#080c14', color: '#f8fafc', display: 'flex', flexDirection: 'column' }}>
      {/* Top Header with Navigation */}
      <Header
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        overview={overview}
        doctorStatus={doctorStatus}
      />

      {/* Main Tab Content Container */}
      <main style={{ maxWidth: 1400, width: '100%', margin: '24px auto', padding: '0 24px', flex: 1 }}>
        {activeTab === 'overview' && <OverviewTab overview={overview} setActiveTab={setActiveTab} />}
        {activeTab === 'features' && <FeatureMatrixTab />}
        {activeTab === 'doctor' && <DoctorTab onStatusUpdate={setDoctorStatus} />}
        {activeTab === 'skills' && <SkillsTab />}
        {activeTab === 'benchmarks' && <BenchmarksTab />}
        {activeTab === 'artifacts' && <ArtifactsTab />}
        {activeTab === 'blender' && <BlenderToolsTab />}
        {activeTab === 'lithophane' && <LithophaneStudioTab />}
        {activeTab === 'optimizer' && <OptimizerStudioTab />}
      </main>

      {/* Developer Footer */}
      <footer style={{
        borderTop: '1px solid #1e293b',
        background: '#0a0f1d',
        padding: '16px 24px',
        marginTop: 40,
        fontSize: 12,
        color: '#64748b'
      }}>
        <div style={{ maxWidth: 1400, margin: '0 auto', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div>
            <strong style={{ color: '#94a3b8' }}>blender-core</strong> • Autonomous 3D Modeling Automation & Verification Engine
          </div>
          <div style={{ display: 'flex', gap: 16 }}>
            <span>Authoritative Scope: <span style={{ color: '#38bdf8' }}>Blender MCP</span></span>
            <span>CLI: <code style={{ color: '#cbd5e1' }}>scripts/cad.py</code></span>
            <span>Environment: <code style={{ color: '#cbd5e1' }}>scripts/doctor.py</code></span>
          </div>
        </div>
      </footer>
    </div>
  )
}
