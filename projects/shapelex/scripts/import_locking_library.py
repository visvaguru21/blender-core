#!/usr/bin/env python3
"""Idempotently import authored locking vocabulary without moving existing terms."""
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'content/locking-library.yaml'
FIELDS = ('relatedCategories', 'lockingGroup', 'retentionPrinciple', 'releaseAction', 'lockingFeature', 'lockingDiagram', 'referenceUrls')
RELEASES = {
    'lobster-clasp': 'Operate the spring gate lever and remove the mating loop.',
    'toggle-clasp': 'Align the bar with the ring opening and pass it back through.',
    'snap-fit': 'Deflect the retaining feature clear of its keeper; some snap fits are permanent.',
    'cantilever-snap-fit': 'Bend the cantilever hook away from its keeper.',
    'annular-snap-fit': 'Expand or compress the compliant ring to clear the mating shoulder.',
    'torsional-snap-fit': 'Twist the compliant member until its hook clears the keeper.',
    'u-shaped-snap-fit': 'Deflect the folded arm until the retaining hook clears.',
    'snap-fit-lid': 'Deflect the lid hooks or lip as provided by the enclosure design.',
    'snap-undercut': 'Deflect the mating snap feature enough to clear this retention shoulder.',
    'bayonet-mount': 'Reverse the locking rotation, align lugs with entry slots and withdraw.',
    'latch': 'Operate the latch actuator to disengage its keeper.',
    'cam-lock': 'Rotate the clamping cam toward its low-force position.',
    'cotter-pin': 'Straighten the split legs and withdraw; replace as specified.',
    'hitch-pin': 'Pull the spring clip from the cross-hole; this imported draft uses the hitch-pin-clip interpretation.',
    'external-retaining-ring': 'Expand the ring with the intended tool and lift it from the shaft groove.',
    'internal-retaining-ring': 'Compress the ring with the intended tool and remove it from the bore groove.',
    'e-clip': 'Push or pull the clip radially out of its shaft groove.',
    'push-on-clip': 'Remove with the specified method; some clips require replacement.',
    'spring-clip': 'Deflect the spring clip clear of the retained feature.',
    'din-rail-clip': 'Operate the release tab to disengage the rail edge.',
    'nylon-insert-lock-nut': 'Unscrew against prevailing torque; follow the specified reuse limits.',
    'castle-nut': 'Remove the cross-pin before unscrewing the nut.',
    'jam-nut': 'Release the opposing nut preload, then unscrew.',
    'split-lock-washer': 'Unscrew the fastener to remove washer preload.',
    'tooth-lock-washer': 'Unscrew the fastener to release the toothed bearing contact.',
    'threaded-joint': 'Unscrew the mating thread after releasing any additional locking feature.',
    'nut-trap': 'Unscrew the fastener; the pocket restrains the nut from turning.',
    'captive-nut-pocket': 'Unscrew the mating fastener; remove the nut through its intended access.',
    'catch': 'Overcome or disengage the catch using its provided release.',
    'detent': 'Move past the detent resistance or retract its engaging element.',
    'magnetic-joint': 'Separate the mating magnetic faces.',
    'interlocking-tabs': 'Slide or deflect the tabs along the intended disengagement path.',
}

def main():
    library = yaml.safe_load(LIBRARY.read_text())
    groups = {g['id']: g for g in library['groups']}
    path = ROOT/'content/entries.yaml'
    entries = yaml.safe_load(path.read_text())
    by_id = {e['id']: e for e in entries}
    by_name = {e['name'].casefold(): e for e in entries}
    next_code = max([int(e['code'].split('-')[1]) for e in entries if e['category']=='locking'] or [0]) + 1
    added=[]
    for row in library['entries']:
        entry=by_name.get(row['name'].casefold())
        if entry is None:
            identifier=re.sub(r'[^a-z0-9]+','-',row['name'].lower()).strip('-')
            if identifier in by_id:
                raise ValueError(f'ID collision: {identifier}')
            entry={'id':identifier,'code':f'LCK-{next_code:03d}','name':row['name'],'category':'locking',
                   'definition':row['definition'],'family':'locking','variant':f'draft-locking-{identifier}',
                   'sampleDims':[{'label':'Illustrated mechanism','value':1,'unit':'count'}],
                   'contentStatus':'draft-imported','plateStatus':'schematic-review-needed'}
            next_code+=1; entries.append(entry); by_id[identifier]=entry;by_name[row['name'].casefold()]=entry;added.append(identifier)
        elif entry['category']=='locking':
            entry['definition']=row['definition']
        else:
            entry['relatedCategories']=sorted(set(entry.get('relatedCategories',[])+['locking']))
        group=groups[row['group']]
        entry.update(lockingGroup=row['group'],retentionPrinciple=row['definition'],releaseAction=row['release'],
                     lockingFeature=row['feature'],referenceUrls=group['references'])
        if entry['category']=='locking':
            entry['lockingDiagram']=row['recipe']
            entry['notes']=['Conceptual mechanism diagram; no manufacturing dimensions or fit claims.',group['note'],
                            'Terminology and illustration await content review. Family references are reading aids, not verification of each variant.']
        entry['hiddenAliases']=sorted(set(entry.get('hiddenAliases',[])+row.get('hiddenAliases',[])))
        entry['tags']=sorted(set(entry.get('tags',[])+['locking mechanism',group['name']]))
    for group in groups.values():
        for identifier in group['existing']:
            entry=by_id[identifier]
            entry['relatedCategories']=sorted(set(entry.get('relatedCategories',[])+['locking']))
            entry.update(lockingGroup=group['id'],retentionPrinciple=entry['definition'],releaseAction=RELEASES[identifier],referenceUrls=group['references'])
            entry['tags']=sorted(set(entry.get('tags',[])+['locking mechanism',group['name']]))
    # A newly introduced canonical term supersedes old aliases owned by another
    # entry. Exact search now resolves the named mechanism, not its broader mate.
    canonical = {e['name'].casefold(): e['id'] for e in entries}
    canonical.update({e['id'].casefold(): e['id'] for e in entries})
    for entry in entries:
        for field in ('aliases', 'hiddenAliases', 'misspellings'):
            if field in entry:
                entry[field] = [a for a in entry[field] if canonical.get(a.casefold(), entry['id']) == entry['id']]
    # Curated comparisons distinguish commonly conflated holding principles.
    pairs=[('snap-fit','bayonet-mount'),('cam-latch','cam-lock'),('magnetic-catch','electromagnetic-lock'),
           ('ball-lock-pin','detent-pin'),('draw-latch','compression-latch'),('push-to-close-latch','push-push-latch'),
           ('side-release-buckle','cam-buckle'),('rotary-latch','slide-bolt'),('captive-panel-screw','nylon-insert-lock-nut')]
    for first,second in pairs:
        for identifier,other in ((first,second),(second,first)):
            entry=by_id[identifier]; target=by_id[other]
            links=entry.setdefault('confusedWith',[])
            if not any(x['id']==other for x in links):
                links.append({'id':other,'difference':target['definition'][:160]})
    path.write_text(yaml.safe_dump(entries,sort_keys=False,allow_unicode=True,width=110))
    taxonomy_path=ROOT/'content/categories.yaml'
    taxonomy=yaml.safe_load(taxonomy_path.read_text())
    count=sum(e['category']=='locking' or 'locking' in e.get('relatedCategories',[]) for e in entries)
    category=dict(id='locking',code='LCK',name='Locks, Latches & Retention Mechanisms',terms=count,template='T4',base='conceptual-mechanism')
    prior=next((c for c in taxonomy if c['id']=='locking'),None)
    if prior:prior.update(category)
    else:taxonomy.append(category)
    taxonomy_path.write_text(yaml.safe_dump(taxonomy,sort_keys=False,allow_unicode=True))
    mappings_path=ROOT/'content/search-mappings.yaml'
    mappings=yaml.safe_load(mappings_path.read_text())
    queries={'snap lock':['snap-fit','cantilever-snap-fit','double-cantilever-snap-fit','squeeze-release-latch'],
             'twist lock':['bayonet-mount','bayonet-coupling','helical-ramp-twist-lock','push-and-turn-lock','twist-lock-container-latch'],
             'quarter turn lock':['quarter-turn-fastener','quarter-turn-compression-latch','cam-latch'],
             'quick release lock':['ball-lock-pin','ball-lock-coupling','side-release-buckle'],
             'push lock':['push-to-close-latch','push-push-latch','push-to-release-snap-latch'],
             'over centre lock':['over-center-latch','over-center-toggle-clamp'],
             'cabinet lock':['cam-latch','keyed-cam-latch','electronic-cabinet-latch'],
             'key lock':['pin-tumbler-lock','wafer-tumbler-lock','lever-tumbler-lock','disc-detainer-lock','padlock']}
    for query,ids in queries.items():
        mapping=next((m for m in mappings if m['query']==query),None)
        if mapping:mapping['ids']=ids
        else:mappings.append({'query':query,'ids':ids})
    mappings_path.write_text(yaml.safe_dump(mappings,sort_keys=False,allow_unicode=True))
    print(f'Added {len(added)} terms; locking library contains {count} unique members in {len(groups)} groups.')

if __name__=='__main__':main()
