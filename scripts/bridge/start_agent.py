#!/usr/bin/env python3
import os
import json
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TASK_FILE = os.path.join(REPO_ROOT, "blueprints", "incoming_task.json")

if not os.path.exists(TASK_FILE):
    print(f"❌ No incoming task file found at {TASK_FILE}")
    sys.exit(1)

with open(TASK_FILE, 'r') as f:
    task = json.load(f)

obj_name = task.get('mainObject', '3D Model')
print("==========================================================")
print(f"⚡ ANTIGRAVITY AGENT INITIATED: {obj_name}")
print("==========================================================")
print(f"📁 Blueprint: {TASK_FILE}")
print(f"📸 Saved Views: {len(task.get('savedViews', []))} reference image(s)")
print("==========================================================\n")

prompt = f"A new 3D modeling task for '{obj_name}' arrived in {TASK_FILE}. Please analyze the blueprint, create the implementation plan, and execute the 3D model creation in Blender via Blender MCP."

# Execute gemini CLI agent cleanly
os.execvp("gemini", ["gemini", "-i", prompt])
