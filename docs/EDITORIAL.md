# Solvinux Insights — publishing guide

**Content is data. Design is code.** Hane edits only the categorized source JSON and approved article images. Veyra reviews factual accuracy, brand alignment, spelling, structure, links, duplicates and image rights. Mehedi retains publishing approval as applicable. Approved technical/design changes use a separate developer PR.

## Category volumes and stable identity

- `content/insights/<category>-1.json`, then `<category>-2.json` etc. Examples: `ai-in-practice-1.json`, `secure-web-1.json`.
- **Maximum 100 records per JSON file**, including drafts. Volume 1 holds serials 1–100; volume 2 holds serials 101–200; etc. Numeric order, never lexicographic order.
- Every category starts serial 1. Every record gets a stable ID `<category>-000001` and unique URL slug. Never renumber, reuse an ID, modify its slug, or silently delete an article.
- JSON does **not** support // or /* */ comments. The file-level `_comment` is valid JSON; full field instructions are here. Do not add unexpected keys or raw HTML.
- Keep previous volumes full and preserve input entries in ascending serial order. Category pages show latest serial first; all-insights shows latest published date first with stable tie-breaking.
- Drafts are validated but never appear in article HTML, public JSON, preview, sitemap, or RSS. Approved published content only. Source files on this public repository are visible; confidential draft material belongs privately off GitHub.
- The build creates `archive/manifest.json` with actual counts, per-category/volume totals and index paths. Never manually edit a count or generated file. Compact one-post preview JSON and separate article HTML pages allow one-at-a-time loading, native lazy image loading and direct sharing. Static pagination ensures no-JavaScript and crawler access.

## Seven-day category plan

Sunday **AI in Practice**; Monday **Secure Web**; Tuesday **How-To & Tech Skills**; Wednesday **Trending Software**; Thursday **Knowledge Nuggets**; Friday **GFX & Creative Technology**; Saturday **Tech Roundup**. Verified high-priority trends can override the day's category. Categorize by actual topic, not just publication day.

## Add one post

1. Verify sources (original documentation, official releases, primary evidence), prepare a short preview and a substantially useful full article with real-world examples and visuals if appropriate. Avoid fake case studies, promises, unsupported numbers, hidden adverts or invented client names.
2. Save original/approved artwork under `content/images/`, using a unique kebab-case filename and a sensible compressed format. No remote image hotlinks, SVG/script payloads, third-party logos without rights, raw HTML, personal identities, private information or secrets. Alternative text and image credit required when artwork is used. The default card works without art where appropriate.
3. Duplicate `docs/post-template.json` into a private working file, set category and fields, and use the command:
   ```sh
   python scripts/upsert.py /path/to/your-post.json         # preview only
   python scripts/upsert.py /path/to/your-post.json --apply # writes one source volume
   ```
   Leave serial and ID null in new records; the helper derives both from existing state. Existing records can be safely updated only by providing their unchanged category, ID and slug. The helper rejects duplicate slugs, validates input and rolls to a new numbered volume after 100 records. Review the dry run before applying.
4. Run `python scripts/build.py --validate-only` and `python scripts/test_build.py`. Generate a fresh output directory: `python scripts/build.py --out /tmp/solvinux-preview` (must not already exist). Preview via `python -m http.server 8000 --directory /tmp/solvinux-preview`, confirm card, full page, source links, CTA, category, mobile layout and image. Discard any unapproved material before committing public source.
5. Use branch `editorial/<short-topic>`; commit only the relevant `content/insights/*.json` and new approved `content/images/*`. Open a PR for review. **Do not edit** CSS, site templates, scripts, workflow, manifest, categories, config, or generated output. No direct push to master.
6. After approval, change status to published in that reviewed PR if not already approved for release. CI validates the branch and master build deploys Pages. Verify the live article URL and feed before logging a publication.

## Optional YouTube video

Leave `video` absent or null for text-only articles. For a relevant, approved public YouTube video, set the following object using its actual 11-character video ID (not a URL, playlist, timestamp, iframe or HTML) and descriptive text:

```json
"video": {
  "youtube_id": "REPLACE_ID_",
  "title": "Descriptive video title",
  "caption": "Explain why this video helps the reader with this topic."
}
```

The ID above is deliberately a placeholder; replace it with the actual approved video ID. Verify the public video plays, the publisher permits embedding, content is relevant, and access and rights are appropriate before editorial approval. The full article renders a click-to-load privacy-enhanced YouTube player; no third-party player request or autoplay occurs before interaction. The first tap loads the player and requests playback immediately; browser or YouTube restrictions can still require a second interaction. A direct YouTube link remains accessible if scripts or embedding are unavailable. Article cards and RSS remain unchanged. Do not upload video files or use remote thumbnails. No video should be added to any existing article without a separately-approved editorial update.

## Verified publication timestamps

Keep the original `date` (YYYY-MM-DD) and stable ID, slug and serial. Optional publication metadata is backward-compatible. Leave unknown times null or omit the field. Never use a scheduled time, PR time, midnight, or guessed timezone as an actual publication timestamp.

- `published_at`: independently verified actual original publication time, whole-second ISO 8601 (YYYY-MM-DDTHH:mm:ssZ or explicit offset); if the second is unknown, use null rather than invent one. Verified source fractions may be normalized down to whole seconds, retaining source precision in private evidence. It supplies the primary date/time on previews, article details, SEO and RSS.
- `website_published_at`: verified actual website release, not when the PR was opened or merged.
- `social_publications`: array of objects with exactly `platform`, `url`, and `published_at` (null if not yet verified). Use lowercase platform identifiers: facebook, instagram, linkedin, x, youtube, tiktok, threads, pinterest, reddit, telegram, tumblr, bluesky, substack. Up to 20 canonical public post permalinks; distinct posts on one platform are allowed but duplicate URL aliases are not. No private/authentication links, duplicates or invented records.
- Example structure (fields deliberately empty): `"published_at": null, "website_published_at": null, "social_publications": []`.
- Actual times display as date, hour and minute in UTC; original machine-readable ISO values retain their precision and offset. Unknown primary times render only the original calendar date; no RSS pubDate is invented. A social permalink with unknown time may be recorded after verification; detail shows "Time not verified".
- The validator rejects malformed or future actual timestamps, even in drafts, unsafe links and duplicate URLs; no profile-only or tracking links. It cannot independently attest external data; verify each source, publication event and public link before review. Drafts remain excluded from public output.

## Updating existing posts

Preserve ID, serial, slug and original date. Update inaccurate content in place with reviewed PR; include explanation of corrections in PR description. If withdrawal is needed, use status `draft` with approval, keeping the stable record. Do not delete source entries, article assets or archive volumes.

## Regeneration, maintenance and safety

`python scripts/build.py --dry-run-cleanup` lists only files currently present in the repository's generated `dist` directory. It **does not delete anything**. Build uses a fresh output directory; CI uses fresh workspace. Source is never deleted or reformatted by automation. No bot auto-commits source or force pushes. The published Pages artifact contains static display files, public previews and approved article imagery only.

CI's `Editorial source guard` tests content-only editorial PR paths against unchanged base generator. Branch protection needs to require this check and reviews; a workflow by itself cannot enforce repository permissions. Developer changes are separately reviewed and tested.

The architecture follows a proven numbered-volume archive pattern: deterministic manifest, precise count, rollover after validation, safe upsert, comments separating content/template, stable identifiers and lazy individual preview loading. Implemented independently using structured JSON and a small standard-library generator; no old HTML parser or privileged auto-push/deletion.
