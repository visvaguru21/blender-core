#!/usr/bin/env python3
"""
Antigravity Bridge Daemon for Blender Core
Listens on http://localhost:8765/build for incoming 3D Blueprint packages from the ImgPrompt Engine Chrome extension.
Saves reference images and task metadata into /Users/visva/blender-core/blueprints/
"""

import os
import json
import base64
import time
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

BLUEPRINTS_DIR = "/Users/visva/blender-core/blueprints"

def launch_antigravity_chat(task_data):
    try:
        obj_name = task_data.get('mainObject', '3D Model').replace('"', '').replace("'", "")
        applescript = f'display notification "Blueprint for \'{obj_name}\' saved! Return to Antigravity IDE to begin 3D modeling." with title "Antigravity Bridge"'
        
        proc = subprocess.run(["osascript", "-e", applescript], capture_output=True, text=True)
        if proc.returncode == 0:
            print(f"[🚀 NOTIFICATION] Sent system notification for '{obj_name}'!")
        else:
            print(f"[⚠️ APPLESCRIPT ERROR] {proc.stderr.strip()}")
    except Exception as e:
        print(f"[⚠️ LAUNCH ERROR] {e}")

class BridgeHandler(BaseHTTPRequestHandler):
    def _set_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self._set_cors_headers()
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response = {"status": "active", "workspace": "/Users/visva/blender-core"}
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def do_POST(self):
        if self.path != '/build':
            self.send_response(404)
            self.end_headers()
            return

        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)

        try:
            payload = json.loads(post_data.decode('utf-8'))
            
            os.makedirs(BLUEPRINTS_DIR, exist_ok=True)
            timestamp = int(time.time())

            saved_views = []
            views = payload.get('views', [])
            
            for idx, view in enumerate(views):
                angle = view.get('angleTag', f'angle_{idx+1}').replace('/', '_').replace(' ', '_')
                data_url = view.get('dataUrl', '')
                
                if ',' in data_url:
                    base64_str = data_url.split(',')[1]
                else:
                    base64_str = data_url

                img_filename = f"view_{idx+1}_{angle}_{timestamp}.png"
                img_path = os.path.join(BLUEPRINTS_DIR, img_filename)
                
                with open(img_path, 'wb') as f:
                    f.write(base64.b64decode(base64_str))
                
                saved_views.append({
                    "angleTag": view.get('angleTag', 'Auto-Detect'),
                    "imagePath": img_path
                })

            task_file = os.path.join(BLUEPRINTS_DIR, "incoming_task.json")
            task_data = {
                "timestamp": timestamp,
                "mainObject": payload.get('mainObject', '3D Model'),
                "targetSoftware": payload.get('targetSoftware', 'Blender'),
                "excludedItems": payload.get('excludedItems', []),
                "includedItems": payload.get('includedItems', []),
                "includeAudit": payload.get('includeAudit', False),
                "blueprint": payload.get('blueprint', ''),
                "savedViews": saved_views
            }

            with open(task_file, 'w') as f:
                json.dump(task_data, f, indent=2)

            print(f"\n[⚡ ANTIGRAVITY BRIDGE] New 3D Task Received!")
            print(f"  • Object: {task_data['mainObject']}")
            print(f"  • Target: {task_data['targetSoftware']}")
            print(f"  • Views Saved: {len(saved_views)} reference images")
            print(f"  • Task Metadata: {task_file}\n")

            # Launch interactive Antigravity chat session in Terminal
            launch_antigravity_chat(task_data)

            self.send_response(200)
            self._set_cors_headers()
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            resp = {"status": "success", "message": "Task received by Antigravity bridge daemon!", "taskFile": task_file}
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
    print(f"⚡ Antigravity Bridge Daemon for Blender Core Running!")
    print(f"   • Listening on: http://localhost:{port}/build")
    print(f"   • Target Dir: {BLUEPRINTS_DIR}")
    print(f"===========================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping daemon...")
        httpd.server_close()

if __name__ == '__main__':
    run_server()
