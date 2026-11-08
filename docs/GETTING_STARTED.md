# Your first part

This walkthrough makes a **40 × 30 × 10 mm block** and downloads it as an STL.
You do not need Blender, a printer, or your own model file. The included values
live in [`examples/first-part.json`](../examples/first-part.json).

## 1. Open the local app

Install Python 3.11 or newer and Node.js with npm (Node 22 is tested). In a
terminal opened in this repository's folder, run:

```bash
python3 scripts/launch.py --setup
```

Wait for installation and the browser to open. Leave the terminal open while
using the app. For later visits, omit `--setup`.

The page should say **Connected to the local app**. If it asks for a connection,
open the full link printed by the launcher. That link contains a local access
key; keep it private. The page removes the key from its address after opening.
A restarted launcher creates a new key, so use its new link.

## 2. Load the example

On **Start here**, choose **Try the beginner example**. You will see a box with
Width (X) = 40, Depth (Y) = 30, and Height (Z) = 10, all in millimetres. Keep these values for this run.
The part description is a name, not an instruction to generate arbitrary shapes.

## 3. Generate and inspect

Choose **Generate part**. Wait for “Your part is ready” and the model preview.
Inspect the block in the viewer. If generation fails, the page displays the
error; a failed request does not count as a completed part.

## 4. Download

Choose **Download STL** below the preview. Open the downloaded file in your
preferred model viewer or slicer. Select millimetres if asked for units and
confirm the overall size is **40 × 30 × 10 mm**. STL does not store a unit label.
You can stop here: you have created and exported your first part.

A successful export is not a physical print test. Review orientation, material,
and printer settings separately before printing.

## Next steps and recovery

- Return to **Start here** to choose another task. Save/download your work before
  changing tasks; the current editor form is not retained across navigation.
- **Create a part** supports boxes, cylinders, and spheres. Surface comments
  record requested changes; saving a comment does not regenerate the part.
- **Edit a model** starts from your own mesh file. Check its scale before editing.
- **Make a lithophane** is experimental and starts from a photo.
- **Open the Blender viewer** needs the separately configured bridge described
  in the [README](../README.md). It is not needed for this walkthrough.
- If startup reports a busy port, run `python3 scripts/launch.py --port 8081`.
- If dependencies are missing, rerun with `--setup`. To inspect prerequisites
  without launching, use `python3 scripts/launch.py --check`.
- If the server fails, the launcher prints the location of its startup log.
- Press Ctrl+C in the launcher's terminal when finished.
