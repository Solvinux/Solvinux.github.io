#!/usr/bin/env python3
"""Synthetic-only tests; never publish fixture articles."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
import shutil
from build import ROOT, registry, build, dump, load, validate_post, url
from upsert import upsert
class TestArchive(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/"src";self.root.mkdir()
        for d in ("content","site"):shutil.copytree(ROOT/d,self.root/d)
        self.cat="ai-in-practice"
        self.first=self.root/"content/insights"/(self.cat+"-1.json")
    def tearDown(self):self.tmp.cleanup()
    def post(self,n,status="published"):
        block={"type":"paragraph","text":"Illustrative test data used only for validating the static publishing pipeline. "*8}
        return {"serial":n,"id":f"{self.cat}-{n:06d}","slug":f"article-test-{n}","status":status,"date":"2026-12-30","title":f"Test article {n}","summary":"A synthetic preview used by automated validation only, never intended to be published.","image":None,"image_alt":"","image_credit":"","sections":[{"heading":"First section","blocks":[block]},{"heading":"Second section","blocks":[block]}],"sources":[{"label":"Synthetic test reference","url":"https://example.com/"}],"tags":["test"]}
    def vol(self,n,posts):
        dump(self.root/"content/insights"/f"{self.cat}-{n}.json",{"_comment":"Test fixture","version":1,"category":self.cat,"volume":n,"posts":posts})
    def test_rollover_and_order(self):
        self.vol(1,[self.post(i) for i in range(1,101)])
        before=load(self.first)
        pkt={"category":self.cat,"post":self.post(101)}
        result=upsert(self.root,pkt,False)
        self.assertEqual(result["volume"],2);self.assertFalse((self.root/"content/insights"/f"{self.cat}-2.json").exists())
        self.assertEqual(upsert(self.root,pkt,True)["serial"],101)
        self.assertEqual(load(self.first),before)
        cats,posts,vols=registry(self.root)
        self.assertEqual(len(posts),101)
        self.assertEqual(posts[-1]["serial"],101)
    def test_101_in_single_volume_rejected(self):
        self.vol(1,[self.post(i) for i in range(1,102)])
        with self.assertRaisesRegex(ValueError,"max 100"):registry(self.root)
    def test_gap_rejected(self):
        self.vol(3,[])
        with self.assertRaises(ValueError):registry(self.root)
    def test_duplicate_slug_rejected(self):
        a,b=self.post(1),self.post(2);b["slug"]=a["slug"]
        self.vol(1,[a,b])
        with self.assertRaisesRegex(ValueError,"Duplicate slug"):registry(self.root)
    def test_draft_excluded_escape_and_individual_preview(self):
        a,b=self.post(1),self.post(2,"draft")
        a["title"]="<script>Test malicious</script>"
        self.vol(1,[a,b])
        out=Path(self.tmp.name)/"dist";build(self.root,out)
        manifest=load(out/"archive/manifest.json")
        self.assertEqual(manifest["total_records"],2);self.assertEqual(manifest["total_published"],1)
        self.assertEqual(len(load(out/"archive/all.json")["items"]),1)
        self.assertFalse((out/"archive/posts"/f'{b["id"]}.json').exists())
        self.assertNotIn("<script>Test malicious</script>", next((out/"insights"/self.cat).glob("*-article-test-1/index.html")).read_text())
        self.assertNotIn(b["id"], (out/"feed.xml").read_text())
    def test_unsafe_image_and_source(self):
        p=self.post(1);p.update(image="../logo.png",image_alt="An image",image_credit="Example")
        with self.assertRaises(ValueError):validate_post(p,self.cat,1,self.root)
        p=self.post(1);p["sources"][0]["url"]="javascript:alert(1)"
        with self.assertRaises(ValueError):validate_post(p,self.cat,1,self.root)
    def test_upsert_preserves_id(self):
        a=self.post(1);self.vol(1,[a])
        a["title"]="Edited original article"
        result=upsert(self.root,{"category":self.cat,"post":a},True)
        self.assertEqual(result["action"],"update");self.assertEqual(len(load(self.first)["posts"]),1)
        a["slug"]="different-slug"
        with self.assertRaises(ValueError):upsert(self.root,{"category":self.cat,"post":a},True)
    def test_bad_order_rejected(self):
        self.vol(1,[self.post(2),self.post(1)])
        with self.assertRaisesRegex(ValueError,"expected serial"):registry(self.root)
    def test_output_never_overwrites(self):
        out=Path(self.tmp.name)/"existing";out.mkdir();(out/"keep").write_text("unchanged")
        with self.assertRaisesRegex(ValueError,"already exists"):build(self.root,out)
        self.assertEqual((out/"keep").read_text(),"unchanged")
if __name__=="__main__":unittest.main(verbosity=2)
