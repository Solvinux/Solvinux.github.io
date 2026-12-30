#!/usr/bin/env python3
"""Validate and preview/apply a single post, without deleting other entries."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
from build import ROOT, MAX, load, registry, validate_post, expect, dump, string

def upsert(root, packet, apply=False):
    expect(isinstance(packet,dict) and set(packet).issubset({"_comment","category","post"}) and {"category","post"}<=set(packet),"Invalid packet envelope")
    cats,posts,volumes=registry(root)
    cat=packet["category"]
    expect(cat in {c["id"] for c in cats},"Unknown category")
    p=deepcopy(packet["post"])
    expect(isinstance(p,dict),"Invalid post")
    cat_posts=[x for x in posts if x["category"]==cat]
    match=next((x for x in posts if x["slug"]==p.get("slug")),None)
    action="append"
    if match:
        expect(match["category"]==cat and p.get("id")==match["id"] and p.get("serial")==match["serial"],"Existing slug requires exact original category, ID and serial")
        expect(p.get("date")==match["date"],"Keep original publication date")
        serial=match["serial"]; action="update"
    else:
        # For an append, the supplied template's serial/id are not reused.
        # Existing IDs cannot be repurposed by changing the slug.
        supplied=p.get("id")
        expect(not any(x["id"]==supplied for x in posts),"Existing ID with a different slug cannot be reused")
        serial=len(cat_posts)+1
        p["serial"]=serial; p["id"]=f"{cat}-{serial:06d}"
    validate_post(p,cat,serial,root)
    vol=(serial-1)//MAX+1
    path=root/"content/insights"/f"{cat}-{vol}.json"
    if path.exists(): data=load(path)
    else:
        data={"_comment":"Append in serial order; max 100 records. See docs/EDITORIAL.md.","version":1,"category":cat,"volume":vol,"posts":[]}
    if action=="update": data["posts"][(serial-1)%MAX]=p
    else: data["posts"].append(p)
    expect(len(data["posts"])<=MAX,"Volume limit exceeded")
    if apply:
        # Atomic replacement, no delete operations. The final CI validates all volumes.
        fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".post-",suffix=".tmp",text=True)
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write("\n")
        os.replace(tmp,path)
        registry(root)
    return {"mode":"applied" if apply else "dry-run","action":action,"path":str(path.relative_to(root)),"id":p["id"],"serial":serial,"volume":vol,"count_in_volume":len(data["posts"]),"status":p["status"]}
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("packet",type=Path);parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    try:print(json.dumps(upsert(ROOT,load(args.packet),args.apply),ensure_ascii=False,indent=2))
    except (ValueError,KeyError,TypeError,OSError) as e:print(f"Upsert refused: {e}",file=sys.stderr);sys.exit(1)
if __name__=="__main__":main()
