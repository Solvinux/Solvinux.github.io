"""Trusted-base gate: copy only allowed editorial regular files from PR head."""
import re
import subprocess
import sys
from pathlib import Path
from build import ROOT, registry, expect, MAX
sha=sys.argv[1]
expect(bool(re.fullmatch(r"[a-f0-9]{40}",sha)),"Invalid commit SHA")
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT)
# Use exact base and head; reject removal, renames, symlinks and unusual filenames.
diff=git("diff","--name-status","-z","--no-renames","HEAD",sha).decode("utf-8").split("\0")
before=registry(ROOT)[1]
for i in range(0,len(diff)-1,2):
    status,path=diff[i:i+2]
    expect(status in ("A","M"),f"Editorial PR may not delete/rename {path}")
    expect(bool(re.fullmatch(r"content/insights/[a-z0-9-]+-[1-9]\d*\.json",path) or re.fullmatch(r"content/images/[a-zA-Z0-9_.-]+\.(?:jpg|jpeg|png|webp|avif|gif)",path)),f"Editorial path is forbidden: {path}")
    entry=git("ls-tree",sha,"--",path).decode().split()
    expect(entry and entry[0]=="100644" and entry[1]=="blob",f"Not a regular file: {path}")
    blob=git("show",sha+":"+path)
    expect(len(blob)<=12*1024*1024,f"Editorial file exceeds 12 MiB: {path}")
    if path.startswith("content/images/"):
        expect(status=="A",f"Existing approved art must not be replaced: {path}")
        sig=(blob[:8]==b"\x89PNG\r\n\x1a\n" or blob[:3]==b"\xff\xd8\xff" or blob[:6] in (b"GIF87a",b"GIF89a") or blob[:4]==b"RIFF" and blob[8:12]==b"WEBP" or blob[4:8]==b"ftyp" and blob[8:12] in (b"avif",b"avis"))
        expect(sig,f"Not an approved raster format: {path}")
    dest=ROOT/path
    expect(dest.resolve().is_relative_to(ROOT.resolve()),"Path escapes repository")
    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(blob)
after=registry(ROOT)[1]
lookup={p["id"]:p for p in after}
for old in before:
    new=lookup.get(old["id"])
    expect(new is not None,f"Cannot remove existing ID {old['id']}")
    for k in ("category","id","slug","serial","date"):
        expect(old[k]==new[k],f"Immutable identity changed: {old['id']} {k}")
print("Editorial source paths and immutable identities validated.")
