"""Interactive HTML Diagnostic & Visual Report Generator.

Compiles complete 3D print optimization telemetry, 3D visual renders,
geometric feature diagnostics, and physical rationales into a standalone,
dark-mode HTML report.
"""

import os
import json
import base64
from typing import Dict, Any, List, Optional


def generate_html_report(
    report_data: Dict[str, Any],
    output_html_path: str,
    overview_img_path: Optional[str] = None,
    zones_img_path: Optional[str] = None
) -> str:
    """Compiles and writes an interactive HTML visual report.

    :param report_data: Complete pipeline report dictionary
    :param output_html_path: Path to write optimization_report.html
    :param overview_img_path: Optional path to 3D overview render PNG
    :param zones_img_path: Optional path to 3D zones overlay render PNG
    :return: Absolute path to written HTML report
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_html_path)), exist_ok=True)

    # Encode images to base64 for self-contained portability
    overview_b64 = _file_to_base64(overview_img_path) if overview_img_path and os.path.exists(overview_img_path) else ""
    zones_b64 = _file_to_base64(zones_img_path) if zones_img_path and os.path.exists(zones_img_path) else ""

    classification = report_data.get("classification", {})
    geometry_cat = classification.get("geometry_category", "general_part")
    suitability_verdict = classification.get("suitability_verdict", "Optimization completed.")
    solidity_pct = round(classification.get("solidity_ratio", 0.0) * 100, 1)

    baseline = report_data.get("baseline", {})
    optimized = report_data.get("optimized", {})
    delta = report_data.get("delta", {})

    zones_count = report_data.get("zones_count", 0)
    modifiers_count = report_data.get("modifiers_count", 0)
    profile_applied = report_data.get("profile_applied", "functional-structural")
    task_id = report_data.get("task_id", "optimization_task")

    # Construct HTML document
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Adaptive 3D Print Optimization Report - {task_id}</title>
    <style>
        :root {{
            --bg-primary: #0f172a;
            --bg-secondary: #1e293b;
            --bg-card: #334155;
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --accent-blue: #38bdf8;
            --accent-green: #4ade80;
            --accent-orange: #fb923c;
            --accent-red: #f87171;
            --border: #475569;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-primary);
            margin: 0;
            padding: 24px;
            line-height: 1.5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border);
            padding-bottom: 16px;
            margin-bottom: 24px;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 9999px;
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
        }}
        .badge-functional {{ background-color: rgba(56, 189, 248, 0.2); color: var(--accent-blue); }}
        .badge-decorative {{ background-color: rgba(74, 222, 128, 0.2); color: var(--accent-green); }}
        .grid-2 {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 24px;
        }}
        .grid-4 {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
            margin-bottom: 24px;
        }}
        .card {{
            background-color: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 20px;
        }}
        .card h3 {{
            margin-top: 0;
            font-size: 1.1rem;
            color: var(--accent-blue);
            border-bottom: 1px solid var(--border);
            padding-bottom: 8px;
        }}
        .stat-value {{
            font-size: 1.8rem;
            font-weight: 700;
            margin: 4px 0;
        }}
        .stat-label {{
            font-size: 0.85rem;
            color: var(--text-secondary);
        }}
        .render-box {{
            background-color: #0b0f19;
            border-radius: 8px;
            overflow: hidden;
            text-align: center;
            border: 1px solid var(--border);
        }}
        .render-box img {{
            width: 100%;
            height: auto;
            display: block;
        }}
        .render-caption {{
            padding: 8px;
            font-size: 0.85rem;
            color: var(--text-secondary);
            background-color: var(--bg-secondary);
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 12px;
        }}
        th, td {{
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid var(--border);
            font-size: 0.9rem;
        }}
        th {{
            background-color: var(--bg-card);
            color: var(--text-primary);
        }}
        .verdict-box {{
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.9), rgba(51, 65, 85, 0.6));
            border-left: 4px solid var(--accent-blue);
            padding: 16px;
            border-radius: 8px;
            margin-bottom: 24px;
        }}
        .disclaimer {{
            font-size: 0.75rem;
            color: var(--text-secondary);
            margin-top: 32px;
            text-align: center;
            border-top: 1px solid var(--border);
            padding-top: 16px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1 style="margin:0; font-size: 1.6rem;">Adaptive 3D Print Optimization Telemetry</h1>
                <p style="margin:4px 0 0; color: var(--text-secondary);">Task: <code>{task_id}</code> | Target: Bambu Lab P1S (0.4mm Nozzle)</p>
            </div>
            <div>
                <span class="badge badge-functional">{profile_applied}</span>
            </div>
        </div>

        <div class="verdict-box">
            <strong style="color: var(--accent-blue); font-size: 1rem;">Optimization Assessment & Practical Verdict:</strong>
            <p style="margin: 6px 0 0; font-size: 0.95rem; color: var(--text-primary);">{suitability_verdict}</p>
        </div>

        <!-- Telemetry Cards -->
        <div class="grid-4">
            <div class="card">
                <div class="stat-label">Model Solidity</div>
                <div class="stat-value">{solidity_pct}%</div>
                <div class="stat-label">{ 'Thin-Walled Shell' if solidity_pct < 20 else 'Solid Structural Body' }</div>
            </div>
            <div class="card">
                <div class="stat-label">Geometry Category</div>
                <div class="stat-value" style="font-size: 1.2rem; color: var(--accent-blue);">{geometry_cat.replace('_', ' ').title()}</div>
                <div class="stat-label">Intent Confidence: {int(classification.get('confidence', 0)*100)}%</div>
            </div>
            <div class="card">
                <div class="stat-label">Identified Feature Zones</div>
                <div class="stat-value">{zones_count}</div>
                <div class="stat-label">{modifiers_count} Active Modifier Volumes</div>
            </div>
            <div class="card">
                <div class="stat-label">Print Profile Applied</div>
                <div class="stat-value" style="font-size: 1.2rem; color: var(--accent-green);">{profile_applied}</div>
                <div class="stat-label">Bambu Studio Native 3MF</div>
            </div>
        </div>

        <!-- Visual 3D Renders -->
        <div class="grid-2">
            <div class="render-box">
                { f'<img src="data:image/png;base64,{overview_b64}" alt="3D Model Overview">' if overview_b64 else '<p style="padding: 60px 0; color: var(--text-secondary);">3D Model View</p>' }
                <div class="render-caption">Isometric Diagnostic View (Geometry Extents & Orientation)</div>
            </div>
            <div class="render-box">
                { f'<img src="data:image/png;base64,{zones_b64}" alt="Optimization Zones Overlay">' if zones_b64 else '<p style="padding: 60px 0; color: var(--text-secondary);">Zone Map View</p>' }
                <div class="render-caption">Identified Zones & Reinforcement Boundaries</div>
            </div>
        </div>

        <!-- Evidence & Rationale Table -->
        <div class="card">
            <h3>Geometric Telemetry & Decision Evidence</h3>
            <table>
                <thead>
                    <tr>
                        <th>Signal / Feature</th>
                        <th>Classification Polarity</th>
                        <th>Signal Weight</th>
                        <th>Technical Details</th>
                    </tr>
                </thead>
                <tbody>
"""
    for ev in classification.get("evidence", []):
        html += f"""
                    <tr>
                        <td><strong>{ev.get('signal', 'Feature')}</strong></td>
                        <td><span style="color: {'var(--accent-blue)' if ev.get('polarity')=='functional' else 'var(--accent-green)'};">{ev.get('polarity', 'neutral').title()}</span></td>
                        <td>{ev.get('weight', 0.0)}</td>
                        <td>{ev.get('detail', '')}</td>
                    </tr>
"""

    html += """
                </tbody>
            </table>
        </div>

        <div class="disclaimer">
            MANDATORY DISCLAIMER: The strength score and reinforcement recommendations are geometric heuristics based on wall perimeter coverage, section modulus, and layer orientation. They do NOT predict certified failure loads. Do not use this system to qualify parts for safety-critical, load-bearing, structural, medical, aerospace or automotive service.
        </div>
    </div>
</body>
</html>
"""

    with open(output_html_path, "w", encoding="utf-8") as f:
        f.write(html)

    return os.path.abspath(output_html_path)


def _file_to_base64(filepath: str) -> str:
    try:
        with open(filepath, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception:
        return ""
