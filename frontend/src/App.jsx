import React, { useState, useEffect } from 'react'
import ModelingStudio from './components/ModelingStudio'
import Build123dStudio from './components/Build123dStudio'
import UserModelStudio from './components/UserModelStudio'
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
  const [activeTab, setActiveTab] = useState('modeling')
  const [overview, setOverview] = useState(null)
  const [doctorStatus, setDoctorStatus] = useState('UNKNOWN')
  const [apiToken, setApiToken] = useState(
    () => window.localStorage.getItem('blender_core_token') || ''
  )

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

  const updateApiToken = (value) => {
    setApiToken(value)
    if (value) {
      window.localStorage.setItem('blender_core_token', value)
    } else {
      window.localStorage.removeItem('blender_core_token')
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
        {activeTab === 'modeling' && <ModelingStudio />}
        {activeTab === 'build123d' && <Build123dStudio />}
        {activeTab === 'user-model' && <UserModelStudio />}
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
          <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              API token
              <input
                type="password"
                value={apiToken}
                onChange={(event) => updateApiToken(event.target.value)}
                placeholder="Paste startup token"
                aria-label="Dashboard mutation API token"
                style={{ width: 180, padding: '5px 8px', margin: 0 }}
              />
            </label>
            <span>Authoritative Scope: <span style={{ color: '#38bdf8' }}>Blender MCP</span></span>
            <span>CLI: <code style={{ color: '#cbd5e1' }}>scripts/cad.py</code></span>
            <span>Environment: <code style={{ color: '#cbd5e1' }}>scripts/doctor.py</code></span>
          </div>
        </div>
      </footer>
    </div>
  )
}
