"""Delivery budgets scale with independently classified CAD and vector plates.

Scene bytes exclude portable font subsets, which have a separate allowance.
The original fixed 10 MiB ceiling predated the complete 1,316-entry catalogue.
Keep per-plate ceilings as well as class averages so one oversized asset cannot
hide behind a larger catalogue. See docs/ASSET_BUDGETS.md for the rationale.
"""
import re

KIB = 1024
LIMITS = {'cad': {'average': 24*KIB, 'maximum': 96*KIB},
          'vector': {'average': 8*KIB, 'maximum': 24*KIB}}


def inspect_plate_budget(entries, plates):
    groups = {'cad': [], 'vector': []}
    fonts = 0
    for entry in entries:
        data = plates[entry['id']]
        scene = len(re.sub(r'@font-face\{[^}]+\}', '', data.decode()).encode())
        fonts += len(data)-scene
        group = 'cad' if entry.get('cadModel') else 'vector'
        if len(data) > 512*KIB:
            raise ValueError(f"{entry['id']}: SVG exceeds 512 KiB delivery ceiling")
        if scene > LIMITS[group]['maximum']:
            raise ValueError(f"{entry['id']}: {group} scene exceeds per-plate delivery ceiling")
        groups[group].append(scene)
    if fonts > 80*1024*KIB:
        raise ValueError('Portable SVG font subsets exceed 80 MiB')
    report = {'schemaVersion': 1, 'fontBytes': fonts, 'classes': {}}
    for group, values in groups.items():
        average = sum(values)/len(values) if values else 0
        if average > LIMITS[group]['average']:
            raise ValueError(f'{group}: mean scene bytes exceed delivery budget')
        report['classes'][group] = {'count': len(values), 'sceneBytes': sum(values),
                                   'averageBytes': round(average, 2), 'maximumBytes': max(values, default=0),
                                   'limits': LIMITS[group]}
    return report
