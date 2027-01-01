#!/usr/bin/env python3
"""Synthetic-only tests; never publish fixture articles."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
import shutil
import subprocess
from build import ROOT, registry, build, dump, load, validate_post, url, article, config
from upsert import upsert
class TestArchive(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/"src";self.root.mkdir()
        for d in ("content","site"):shutil.copytree(ROOT/d,self.root/d)
        # Tests use isolated synthetic content; never count real editorials or archive volumes.
        for volume in (self.root/"content/insights").glob("*.json"):
            payload=load(volume)
            if payload["volume"]==1:
                payload["posts"]=[];dump(volume,payload)
            else:volume.unlink()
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
    def test_optional_video_and_no_video_identity(self):
        p=self.post(1); p["category"]=self.cat
        names={self.cat:"AI in Practice"};cfg=config(self.root)
        baseline=article(cfg,p,names)
        p["video"]=None
        self.assertEqual(article(cfg,p,names),baseline)
        self.assertNotIn("video.js",baseline)
        p["video"]={"youtube_id":"aB3_-9cDeF0","title":"<unsafe> video title","caption":"An illustrative synthetic fixture."}
        p.pop("category")
        self.vol(1,[p,self.post(2)])
        out=Path(self.tmp.name)/"dist";build(self.root,out)
        a=next((out/"insights"/self.cat).glob("*article-test-1/index.html")).read_text()
        b=next((out/"insights"/self.cat).glob("*article-test-2/index.html")).read_text()
        self.assertIn("data-youtube-id=\"aB3_-9cDeF0\"",a)
        self.assertIn("/assets/video.js",a)
        self.assertIn("https://www.youtube.com/watch?v=aB3_-9cDeF0",a)
        self.assertIn("&lt;unsafe&gt; video title",a)
        self.assertNotIn("<unsafe>",a)
        self.assertNotIn("<iframe",a)
        self.assertNotIn("youtube-nocookie",a)
        self.assertNotIn("video.js",b)
        self.assertNotIn("youtube.com",b)
        self.assertNotIn("aB3_-9cDeF0",(out/"feed.xml").read_text())
        self.assertNotIn("video.js",(out/"insights/index.html").read_text())
    def test_video_rejects_bad_input(self):
        for val in ("https://youtu.be/aB3_-9cDeF0","javascript:alert(1)","aB3_-9cDeF0?","aB3_-9cDeF0\n","abcdefghij","abcdefghijkl",123,None):
            p=self.post(1);p["video"]={"youtube_id":val,"title":"Valid title","caption":"Valid description"}
            with self.subTest(val=val):
                with self.assertRaises(ValueError):validate_post(p,self.cat,1,self.root)
        for obj in ({"youtube_id":"aB3_-9cDeF0","title":"Valid title","caption":"Valid description","iframe":"evil"}, {"youtube_id":"aB3_-9cDeF0","title":"", "caption":"Valid description"}, {"youtube_id":"aB3_-9cDeF0","title":"Valid title"}):
            p=self.post(1);p["video"]=obj
            with self.assertRaises(ValueError):validate_post(p,self.cat,1,self.root)
    def test_video_player_click_contract_and_responsive_rules(self):
        css=(ROOT/"site/assets/styles.css").read_text()
        self.assertIn("aspect-ratio:16/9",css); self.assertIn(".article-video iframe{display:block;width:100%;height:100%",css)
        js=(ROOT/"site/assets/video.js").read_text()
        self.assertIn("?autoplay=1&playsinline=1",js)
        if not shutil.which("node"): self.skipTest("Node unavailable for DOM contract test")
        fixture="""
const vm=require("node:vm"), assert=require("node:assert/strict");
let clicks, creates=0; const player={focus(){this.focused=true}};
const button={hidden:true,addEventListener(name,fn,opts){assert.equal(name,"click");assert.equal(opts.once,true);clicks=fn}};
const frame={dataset:{youtubeId:"aB3_-9cDeF0",videoTitle:"Synthetic video title"},querySelector(){return button},classList:{add(value){assert.equal(value,"video-active")}},replaceChildren(p){assert.equal(p,player)}};
vm.runInNewContext(process.argv[1],{document:{querySelectorAll(){return[frame]},createElement(tag){assert.equal(tag,"iframe");creates++;return player}}});
assert.equal(creates,0);assert.equal(button.hidden,false);clicks();assert.equal(creates,1);
assert.equal(player.src,"https://www.youtube-nocookie.com/embed/aB3_-9cDeF0?autoplay=1&playsinline=1");assert.match(player.allow,/autoplay/);assert.equal(player.title,"Synthetic video title");assert.equal(player.focused,true);
"""
        subprocess.run(["node","-e",fixture,js],check=True)
    def test_verified_publication_metadata(self):
        a,b,c=self.post(1),self.post(2),self.post(3,"draft")
        a.update(published_at="2026-12-30T15:42:17+04:00",website_published_at="2026-12-31T10:15:00Z",
            social_publications=[{"platform":"linkedin","url":"https://www.linkedin.com/posts/example-fixture","published_at":"2026-12-30T15:43:00+04:00"},
            {"platform":"x","url":"https://x.com/example/status/123","published_at":None}])
        c.update(published_at=None)
        self.vol(1,[a,b,c])
        out=Path(self.tmp.name)/"dist";build(self.root,out)
        detail=next((out/"insights"/self.cat).glob("*article-test-1/index.html")).read_text()
        legacy=next((out/"insights"/self.cat).glob("*article-test-2/index.html")).read_text()
        self.assertIn("30 Dec 2026, 11:42 UTC",detail)
        self.assertIn('datetime="2026-12-30T15:42:17+04:00"',detail)
        self.assertIn("31 Dec 2026, 10:15 UTC",detail)
        self.assertIn("30 Dec 2026, 11:43 UTC",detail)
        self.assertIn("Time not verified",detail); self.assertIn("https://www.linkedin.com/posts/example-fixture",detail)
        self.assertIn('"datePublished": "2026-12-30T15:42:17+04:00"',detail)
        self.assertIn('datetime="2026-12-30"',legacy); self.assertNotIn("Publication history",legacy)
        self.assertNotIn("00:00 UTC",legacy)
        self.assertIn("30 Dec 2026, 11:42 UTC",(out/"insights/index.html").read_text())
        self.assertEqual(load(out/"archive/posts"/f'{a["id"]}.json')["date"],"30 Dec 2026, 11:42 UTC")
        rss=(out/"feed.xml").read_text();self.assertIn("Wed, 30 Dec 2026 11:42:17 GMT",rss)
        self.assertEqual(rss.count("<pubDate>"),1);self.assertNotIn(c["id"],rss)

    def test_publication_metadata_rejects_bad_inputs(self):
        for field in ("published_at","website_published_at"):
            for bad in ("2026-12-30","2026-12-30T12:00:00","2026-12-30T12:00Z","2026-12-30T12:00:00.123Z","2026-02-30T12:00:00Z","2026-12-30T12:00:00+04:99","2026-12-30T12:00:00-00:00","2026-12-30T12:00:00+14:01","2026-12-30T12:00:00+15:00","2999-01-01T12:00:00Z",123):
                p=self.post(1);p[field]=bad
                with self.subTest(field=field,bad=bad),self.assertRaises(ValueError): validate_post(p,self.cat,1,self.root)
        for bad in ("http://x.com/test/status/1","https://x.com.evil.example/test/status/1","https://user@x.com/test/status/1","https://x.com:8080/test/status/1","https://x.com/","https://x.com/test","https://x.com/test/status/1?token=secret","https://x.com/messages/123"):
            p=self.post(1);p["social_publications"]=[{"platform":"x","url":bad,"published_at":None}]
            with self.subTest(bad=bad),self.assertRaises(ValueError): validate_post(p,self.cat,1,self.root)
        item={"platform":"x","url":"https://x.com/test/status/1","published_at":None}
        for entries in ([item,item], [item,{**item,"url":"https://twitter.com/test/status/1/"}], [{**item,"platform":"facebook"}],[{**item,"published_at":"2999-01-01T12:00:00Z"}]):
            p=self.post(1);p["social_publications"]=entries
            with self.assertRaises(ValueError): validate_post(p,self.cat,1,self.root)
        p=self.post(1,"draft"); p["published_at"]="2999-01-01T12:00:00Z"
        with self.assertRaises(ValueError): validate_post(p,self.cat,1,self.root)
    def test_output_never_overwrites(self):
        out=Path(self.tmp.name)/"existing";out.mkdir();(out/"keep").write_text("unchanged")
        with self.assertRaisesRegex(ValueError,"already exists"):build(self.root,out)
        self.assertEqual((out/"keep").read_text(),"unchanged")
if __name__=="__main__":unittest.main(verbosity=2)
