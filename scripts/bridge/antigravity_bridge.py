#!/usr/bin/env python3
"""
Antigravity 3D Snip Bridge Daemon for Blender Core
Listens on http://localhost:8765/build (and /snip) for incoming reference snips
from the ImgPrompt Chrome extension with zero external API key requirements.
Saves reference images and task metadata into <repo-root>/blueprints/
"""

import os
import json
import base64
import time
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BLUEPRINTS_DIR = os.path.join(REPO_ROOT, "blueprints")


def send_system_notification(task_data):
    """Sends native macOS notification when a new snip arrives."""
    try:
        obj_name = str(task_data.get('mainObject', '3D Model'))
        target = str(task_data.get('targetSoftware', 'CAD Model'))
        views_count = str(len(task_data.get('savedViews', [])))
        
        applescript = """on run argv
    set views_count to item 1 of argv
    set obj_name to item 2 of argv
    set target to item 3 of argv
    set msg to "Received " & views_count & " snip(s) for '" & obj_name & "' (" & target & ")! Ready in Antigravity."
    display notification msg with title "⚡ Antigravity 3D Bridge" sound name "Glass"
end run"""
        subprocess.run(
            ["osascript", "-", views_count, obj_name, target],
            input=applescript,
            capture_output=True,
            text=True
        )
        print(f"[🚀 NOTIFICATION] Alerted user: '{obj_name}' ({views_count} views)")
    except Exception as e:
        print(f"[⚠️ NOTIFICATION ERROR] {e}")


class BridgeHandler(BaseHTTPRequestHandler):
    def _set_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')

    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self._set_cors_headers()
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response = {
            "status": "online",
            "service": "Antigravity 3D Snip Bridge",
            "workspace": REPO_ROOT,
            "blueprintsDir": BLUEPRINTS_DIR,
            "proVisionEnabled": True,
            "apiKeyRequired": False,
            "endpoints": ["/build", "/snip", "/health"]
        }
        self.wfile.write(json.dumps(response, indent=2).encode('utf-8'))

    def do_POST(self):
        if self.path not in ['/build', '/snip', '/api/snip']:
            self.send_response(404)
            self._set_cors_headers()
            self.end_headers()
            return

        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)

        try:
            payload = json.loads(post_data.decode('utf-8'))
            os.makedirs(BLUEPRINTS_DIR, exist_ok=True)
            timestamp = int(time.time())

            saved_views = []
            
            # Handle both multi-view array 'views' and single 'image'/'dataUrl'
            raw_views = payload.get('views', [])
            if not raw_views:
                single_data = payload.get('dataUrl') or payload.get('image') or payload.get('base64')
                if single_data:
                    raw_views = [{
                        "dataUrl": single_data,
                        "angleTag": payload.get('angleTag', 'primary_view'),
                        "label": payload.get('label', 'Snip')
                    }]

            for idx, view in enumerate(raw_views):
                angle = view.get('angleTag', f'angle_{idx+1}').replace('/', '_').replace(' ', '_')
                data_url = view.get('dataUrl', '')
                
                if not data_url:
                    continue

                if ',' in data_url:
                    base64_str = data_url.split(',')[1]
                else:
                    base64_str = data_url

                img_filename = f"view_{idx+1}_{angle}_{timestamp}.png"
                img_path = os.path.join(BLUEPRINTS_DIR, img_filename)
                
                with open(img_path, 'wb') as f:
                    f.write(base64.b64decode(base64_str))
                
                saved_views.append({
                    "viewIndex": idx + 1,
                    "angleTag": view.get('angleTag', 'Auto-Detect'),
                    "label": view.get('label', f'View {idx+1}'),
                    "imagePath": img_path,
                    "filename": img_filename
                })

            obj_name = payload.get('mainObject') or payload.get('title') or '3D Model'
            target_software = payload.get('targetSoftware') or payload.get('targetMode') or 'AUTO (AI Smart Choice)'
            user_notes = payload.get('notes') or payload.get('prompt') or payload.get('blueprint') or ''
            source_url = payload.get('sourceUrl') or payload.get('pageUrl') or ''

            task_file = os.path.join(BLUEPRINTS_DIR, "incoming_task.json")
            task_data = {
                "timestamp": timestamp,
                "mainObject": obj_name,
                "targetSoftware": target_software,
                "userNotes": user_notes,
                "sourceUrl": source_url,
                "excludedItems": payload.get('excludedItems', []),
                "includedItems": payload.get('includedItems', []),
                "includeAudit": payload.get('includeAudit', True),
                "savedViews": saved_views,
                "status": "pending_analysis"
            }

            with open(task_file, 'w') as f:
                json.dump(task_data, f, indent=2)

            print(f"\n===========================================================")
            print(f"⚡ [ANTIGRAVITY BRIDGE] 3D Blueprint Snip Received!")
            print(f"  • Object Name:    {task_data['mainObject']}")
            print(f"  • Target Engine:  {task_data['targetSoftware']}")
            print(f"  • Source URL:     {source_url or 'Browser Snip'}")
            print(f"  • Views Saved:    {len(saved_views)} image(s)")
            print(f"  • Task File:      {task_file}")
            print(f"===========================================================\n")

            send_system_notification(task_data)

            self.send_response(200)
            self._set_cors_headers()
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            resp = {
                "status": "success",
                "message": f"Successfully received {len(saved_views)} snip(s) in Antigravity!",
                "taskFile": task_file,
                "savedViews": saved_views
            }
            self.wfile.write(json.dumps(resp).encode('utf-8'))

        except Exception as e:
            print(f"[❌ BRIDGE ERROR] {e}")
            self.send_response(500)
            self._set_cors_headers()
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            resp = {"status": "error", "error": str(e)}
            self.wfile.write(json.dumps(resp).encode('utf-8'))


def run_server(port=8765):
    server_address = ('', port)
    httpd = HTTPServer(server_address, BridgeHandler)
    print(f"===========================================================")
    print(f"⚡ Antigravity 3D Snip Bridge Daemon Running!")
    print(f"   • Endpoint:   http://localhost:{port}/build (and /snip)")
    print(f"   • Target Dir: {BLUEPRINTS_DIR}")
    print(f"   • Zero API Keys Required (Powered by Antigravity Pro Vision)")
    print(f"===========================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping daemon...")
        httpd.server_close()


if __name__ == '__main__':
    run_server()
