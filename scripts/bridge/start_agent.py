#!/usr/bin/env python3
import os
import json
import sys

TASK_FILE = "/Users/visva/blender-core/blueprints/incoming_task.json"

if not os.path.exists(TASK_FILE):
    print("❌ No incoming task file found at /Users/visva/blender-core/blueprints/incoming_task.json")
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

prompt = f"A new 3D modeling task for '{obj_name}' arrived in /Users/visva/blender-core/blueprints/incoming_task.json. Please analyze the blueprint, create the implementation plan, and execute the 3D model creation in Blender via Blender MCP."

# Execute gemini CLI agent cleanly
os.execvp("gemini", ["gemini", "-i", prompt])
