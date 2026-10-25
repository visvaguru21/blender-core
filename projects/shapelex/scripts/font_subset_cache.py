"""Reuse deterministic font subsets only when their byte integrity matches."""
import hashlib
import json
from pathlib import Path


def cached_subset(directory: Path, inputs: dict, create):
    fingerprint=hashlib.sha256(json.dumps(inputs,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    directory.mkdir(parents=True,exist_ok=True)
    binary=directory/(fingerprint+'.woff')
    metadata=directory/(fingerprint+'.json')
    if binary.is_file() and metadata.is_file():
        try:
            data=binary.read_bytes()
            record=json.loads(metadata.read_text())
            if data[:4]==b'wOFF' and record.get('inputs')==inputs and record.get('sha256')==hashlib.sha256(data).hexdigest():return data
        except (OSError,ValueError):pass
    data=create()
    if data[:4]!=b'wOFF':raise ValueError('Subset producer did not return WOFF bytes')
    binary.write_bytes(data)
    metadata.write_text(json.dumps({'inputs':inputs,'sha256':hashlib.sha256(data).hexdigest()},sort_keys=True)+'\n')
    return data
