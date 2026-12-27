"""Codex | Validate package members before running the numerical replay."""
import hashlib,json,sys
from pathlib import Path
base=Path(__file__).resolve().parent
def verify():
    files=json.loads((base/'sha256.json').read_text(encoding='utf-8'))
    for name,expected in files.items():
        p=(base/name).resolve()
        if not p.is_relative_to(base) or not p.is_file():raise ValueError(name)
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected:raise ValueError('Hash mismatch: '+name)
    print('PASS',len(files),'file hashes')
if __name__=='__main__':verify()
