# User Preferences

- **3D Printer Model:** Bambu Lab P1S
- **Default Machine Setting for Slicer Scripts:** `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json`
- **Build Plate Size:** 256 x 256 x 256 mm
- When slicing or planning 3D models, always assume the target machine is a Bambu Lab P1S and use its constraints.
- **Git Hygiene & Temporary File Routing:** All IDE-generated images, camera renders, Python scripts required for Blender execution, intermediate 3D model exports (STL, STEP, 3MF, GLB), and custom files created for a specific task MUST be saved in git-ignored temporary directories (`artifacts/<task-id>/` or `scratch/`). Never save or stage task-specific temporary scripts or heavy 3D binaries in tracked root directories.
