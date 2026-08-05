import urllib.request, json, time, traceback

code = '''
import adsk.core, adsk.fusion, traceback

try:
    app = adsk.core.Application.get()
    
    # Clear document
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = app.activeProduct
    rootComp = design.rootComponent
    extrudes = rootComp.features.extrudeFeatures
    
    # Helper to draw and extrude a perfectly stable 2D rounded rectangle
    def create_rounded_box(width, length, radius, height, operation, y_offset=0):
        sketch = rootComp.sketches.add(rootComp.xZConstructionPlane)
        lines = sketch.sketchCurves.sketchLines
        arcs = sketch.sketchCurves.sketchArcs
        
        x = width / 2.0
        z = length / 2.0
        r = radius
        
        # Create 4 lines
        l1 = lines.addByTwoPoints(adsk.core.Point3D.create(-x+r, z, 0), adsk.core.Point3D.create(x-r, z, 0))
        l2 = lines.addByTwoPoints(adsk.core.Point3D.create(x, z-r, 0), adsk.core.Point3D.create(x, -z+r, 0))
        l3 = lines.addByTwoPoints(adsk.core.Point3D.create(x-r, -z, 0), adsk.core.Point3D.create(-x+r, -z, 0))
        l4 = lines.addByTwoPoints(adsk.core.Point3D.create(-x, -z+r, 0), adsk.core.Point3D.create(-x, z-r, 0))
        
        # Connect with fillets (arcs)
        arcs.addFillet(l1, l1.endSketchPoint.geometry, l2, l2.startSketchPoint.geometry, r)
        arcs.addFillet(l2, l2.endSketchPoint.geometry, l3, l3.startSketchPoint.geometry, r)
        arcs.addFillet(l3, l3.endSketchPoint.geometry, l4, l4.startSketchPoint.geometry, r)
        arcs.addFillet(l4, l4.endSketchPoint.geometry, l1, l1.startSketchPoint.geometry, r)
        
        # Extrude the generated profile
        profile = sketch.profiles.item(0)
        extInput = extrudes.createInput(profile, operation)
        if y_offset > 0:
            offset = adsk.fusion.OffsetStartDefinition.create(adsk.core.ValueInput.createByReal(y_offset))
            extInput.startExtent = offset
        extInput.setDistanceExtent(False, adsk.core.ValueInput.createByReal(height))
        extrudes.add(extInput)

    # 1. Outer Solid Box (10.7 x 11.7 cm) - Extrude 2.25 cm height
    create_rounded_box(10.7, 11.7, 1.75, 2.25, adsk.fusion.FeatureOperations.NewBodyFeatureOperation, 0)
    
    # 2. Inner Cut Box (10.2 x 11.2 cm) - Extrude cut 2.0 cm height, starting 0.25 cm off the floor
    create_rounded_box(10.2, 11.2, 1.50, 2.0, adsk.fusion.FeatureOperations.CutFeatureOperation, 0.25)
    
    # Fit camera
    viewport = app.activeViewport
    if viewport:
        viewport.fit()
        viewport.refresh()

except Exception as e:
    app = adsk.core.Application.get()
    app.log(f"ERROR: {traceback.format_exc()}")
'''

req = urllib.request.Request(
    'http://localhost:8080',
    data=json.dumps({'tool': 'exec', 'params': {'code': code}}).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
try:
    resp = urllib.request.urlopen(req, timeout=10)
    print("Success:", resp.read().decode('utf-8'))
except Exception as err:
    print("Error:", str(err))
