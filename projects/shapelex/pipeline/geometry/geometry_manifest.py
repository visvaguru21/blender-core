"""One deterministic manifest contract shared by batch and legacy commands."""

def build_manifest(entries,records,renders,supported,render_settings=None):
    records=sorted(records,key=lambda r:r['id'])
    renders=sorted(renders,key=lambda r:r['id'])
    ids={r['id'] for r in records}
    manifest={'schemaVersion':1,'sourceEntries':'content/entries.yaml',
              'supportedCount':len(records),'unsupportedCount':sum(e['id'] not in ids for e in entries),
              'unsupportedEntries':[{'id':e['id'],'family':e['family'],'variant':e['variant'],
                 'reason':'CAD generation pending or failed; see batch-report.json' if e['variant'] in supported else 'Intentional vector illustration'}
                 for e in entries if e['id'] not in ids],
              'entries':records,'renders':renders,'renderPendingCount':max(0,len(records)-len(renders))}
    if renders:
        manifest['renderSettings']=render_settings or {
            'engine':'deterministic geometry renderers',
            'rendererKinds':sorted({r.get('rendererKind','unknown') for r in renders}),
            'resolution':[800,600],'passes':['beauty','lineart','depth','mask'],
            'camera':'fixed orthographic isometric; no geometry scaling'}
    return manifest
