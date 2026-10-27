import React from 'react'
import './welcome.css'

export default function Welcome({ onChoose }) {
  return <section className="welcome">
    <p className="welcome-eyebrow">YOUR LOCAL MODELING WORKSPACE</p>
    <h2>What would you like to make?</h2>
    <p>Start with a simple part, bring your own model, or explore a photo project.</p>
    <div className="welcome-tasks">
      <article>
        <span aria-hidden="true">01</span><h3>Create a part</h3>
        <p>Make a measured box, cylinder, or sphere. Preview it and download an STL.</p>
        <p className="welcome-note">No Blender connection needed</p>
        <button onClick={() => onChoose('build123d')}>Create a part</button>
      </article>
      <article>
        <span aria-hidden="true">02</span><h3>Edit a model</h3>
        <p>Upload an existing mesh, inspect its scale, and select a region for a supported edit.</p>
        <p className="welcome-note">Start with a model file</p>
        <button onClick={() => onChoose('user-model')}>Edit a model</button>
      </article>
      <article>
        <span aria-hidden="true">03</span><h3>Make a lithophane</h3>
        <p>Turn a photo into a raised panel designed to show an image when backlit.</p>
        <p className="welcome-note">Experimental · start with a photo</p>
        <button onClick={() => onChoose('lithophane')}>Make a lithophane</button>
      </article>
    </div>
    <section className="welcome-example">
      <div><h3>New here? Make your first part.</h3>
        <p>A ready-filled example takes you from a 40 × 30 × 10 mm block to a downloaded STL.</p></div>
      <button onClick={() => onChoose('build123d', true)}>Try the beginner example</button>
    </section>
    <p>Working in an open Blender scene? <button className="welcome-link" onClick={() => onChoose('modeling')}>Open the Blender viewer</button> (requires a configured Blender connection).</p>
  </section>
}
