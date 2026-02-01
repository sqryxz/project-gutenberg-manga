#!/usr/bin/env python3
"""Check pipeline progress."""

import json
from pathlib import Path

state_path = "output/dorian-gray/state/dorian-gray_state.json"

if not Path(state_path).exists():
    print(f"State file not found: {state_path}")
    exit(1)

with open(state_path) as f:
    state = json.load(f)

print("="*60)
print("PIPELINE PROGRESS REPORT")
print("="*60)
print(f"Current Stage: {state.get('current_stage', 'unknown')}")
print(f"Current Index: {state.get('current_index', 0)}")
print()

# Characters
characters = state.get('characters', {})
character_refs = state.get('character_refs', {})
print(f"Characters Extracted: {len(characters)}")
print(f"Character Sheets Generated: {len(character_refs)}")
if characters:
    print("  Character names:", ", ".join(list(characters.keys())[:5]) + ("..." if len(characters) > 5 else ""))
print()

# Scenes
scenes = state.get('scenes', [])
ch1_scenes = [s for s in scenes if isinstance(s, dict) and s.get('chapter_id') == 'ch1']
print(f"Total Scenes: {len(scenes)}")
print(f"Chapter 1 Scenes: {len(ch1_scenes)}")
if ch1_scenes:
    print("  Chapter 1 Scene IDs:", ", ".join([s.get('id', '?') for s in ch1_scenes[:5]]) + ("..." if len(ch1_scenes) > 5 else ""))
print()

# Panels
panels = state.get('panels', [])
ch1_panels = [p for p in panels if isinstance(p, dict) and p.get('scene_id', '').startswith('ch1_')]
panels_with_images = [p for p in ch1_panels if p.get('image_path')]
print(f"Total Panels: {len(panels)}")
print(f"Chapter 1 Panels: {len(ch1_panels)}")
print(f"Chapter 1 Panels with Images: {len(panels_with_images)}")
print()

# Pages
pages = state.get('pages', [])
print(f"Total Pages: {len(pages)}")
print()

# File system check
char_dir = Path("output/dorian-gray/characters")
panel_dir = Path("output/dorian-gray/panels")
page_dir = Path("output/dorian-gray/pages")

char_files = len(list(char_dir.glob("*.png"))) if char_dir.exists() else 0
panel_files = len(list(panel_dir.glob("*.png"))) if panel_dir.exists() else 0
page_files = len(list(page_dir.glob("*.png"))) if page_dir.exists() else 0

print("="*60)
print("FILE SYSTEM CHECK")
print("="*60)
print(f"Character Images on Disk: {char_files}")
print(f"Panel Images on Disk: {panel_files}")
print(f"Page Images on Disk: {page_files}")
print("="*60)
