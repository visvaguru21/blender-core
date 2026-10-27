import Welcome from './components/Welcome'
import { consumeLaunchToken } from './launchSession'
import { apiFetch } from './api'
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
  const [activeTab, setActiveTab] = useState('home')
  const [overview, setOverview] = useState(null)
  const [doctorStatus, setDoctorStatus] = useState('UNKNOWN')
  const [apiToken, setApiToken] = useState(
    () => consumeLaunchToken()
  )

  const [guidedExample, setGuidedExample] = useState(false)
  const [connection, setConnection] = useState('Checking connection…')
  useEffect(() => {
    let active = true
    apiFetch('/api/session').then(async response => {
      const session = response.ok ? await response.json() : null
      const authenticated = session?.application === 'blender-core' && session?.authenticated === true
      if (active) setConnection(authenticated ? 'Connected to the local app' : 'Open the connection link printed by the launcher, or enter its connection key below.')
    }).catch(() => { if (active) setConnection('Cannot reach the local app. Start the launcher and try again.') })
    return () => { active = false }
  }, [apiToken])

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
        <p role="status" className="connection-status">{connection}</p>
        {activeTab === 'home' && <Welcome onChoose={(tab, example = false) => { setGuidedExample(example); setActiveTab(tab) }} />}
        {activeTab === 'modeling' && <ModelingStudio />}
        {activeTab === 'build123d' && <Build123dStudio guidedExample={guidedExample} />}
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
            <strong style={{ color: '#94a3b8' }}>blender-core</strong> • Local modeling workspace
          </div>
          <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              Connection key
              <input
                type="password"
                value={apiToken}
                onChange={(event) => updateApiToken(event.target.value)}
                placeholder="Paste launcher key"
                aria-label="Dashboard mutation API token"
                style={{ width: 180, padding: '5px 8px', margin: 0 }}
              />
            </label>
          </div>
        </div>
      </footer>
    </div>
  )
}
