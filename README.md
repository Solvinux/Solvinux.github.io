# Solvinux Solutions, Inc.

**Build smarter. Grow faster.**

Solvinux brings technology, design and practical systems together for businesses that want their digital work to be clearer, more connected and easier to maintain. This repository maintains the public website and its technology knowledge journal, Solvinux Insights.

[Explore the website](https://solvinux.github.io/) · [Read Insights](https://solvinux.github.io/insights/) · [Discuss a project](https://solvinux.github.io/contact/) · [RSS feed](https://solvinux.github.io/feed.xml)

## What Solvinux does

| Capability | Focus |
| --- | --- |
| Web design & development | Responsive websites, landing pages and web applications |
| AI & automation | Workflow automation, AI assistants, retrieval-augmented generation and human oversight |
| Graphics & branding | Brand identity, UI/UX and digital creative work |
| Digital solutions | Integrations, digital systems, SEO and digital marketing |

Our approach: understand the goal, design with purpose, and improve through evidence and feedback. The website’s solution examples are illustrative, not claims of completed client projects.

## Insights — technology explained with care

The journal covers seven editorial categories, with a regular weekly rhythm and room for verified high-priority developments. Choose the category by the article’s actual subject, not solely by its date.

| Day | Category |
| --- | --- |
| Sunday | AI in Practice |
| Monday | Secure Web |
| Tuesday | How-To & Tech Skills |
| Wednesday | Trending Software |
| Thursday | Knowledge Nuggets |
| Friday | GFX & Creative Technology |
| Saturday | Tech Roundup |

See the [category registry](content/categories.json) for the canonical identifiers and descriptions. Drafts may exist in this public source repository, but only approved published articles appear on the website and in its feed.

## How the site works

A deterministic Python 3.11+ standard-library generator transforms structured JSON and local assets into a static website. No third-party Python packages or client-side frameworks are required. Editorial content is separate from the site templates and deployment logic.

- Each category uses numbered JSON volumes in `content/insights/`, with a maximum of 100 records per file, stable serial IDs and unique slugs.
- The build generates a manifest, individual article pages, lightweight previews, paginated category archives, an RSS feed and a sitemap. Only published records are included; drafts, source JSON and scripts are not served.
- Optional YouTube videos use a privacy-enhanced player loaded only when the reader explicitly presses play, with a direct link fallback.

## Editorial contributions

Read the [publishing guide](docs/EDITORIAL.md) and [post template](docs/post-template.json) before editing. Open **one source-only pull request per post** from an editorial topic branch; include only the relevant numbered JSON volume and approved local article artwork, if needed.

- Provide a concise preview and a substantial, useful article with verified primary references. Check wording, facts, links, artwork rights, accessibility and category fit.
- Preserve existing IDs, slugs, dates and other records. Use the [single-post upsert helper](scripts/upsert.py) to validate the change and derive the next serial or volume; preview before applying.
- Keep scheduled content in draft until release is approved and due. Record actual original, website and social publication timestamps only when verified; leave unknown times null. Never substitute a scheduled time or merge time.
- Keep template, stylesheet, generator, workflow, configuration and generated files out of editorial PRs. Technical changes require separate review and testing.

## Development and deployment

From the repository root, use Python 3.11 or later:

```sh
python scripts/build.py --validate-only
python scripts/test_build.py
python scripts/build.py --out dist
python -m http.server 8000 --directory dist
```

Open http://localhost:8000/ to inspect the local build. The output directory must not already exist; the generator never overwrites an existing build directory. The test suite uses synthetic fixtures and does not publish them.

The [site workflow](.github/workflows/site.yml) validates and tests the site on pull requests; master builds a clean artifact and deploys through GitHub Pages. Configure Pages to use **GitHub Actions**, with mandatory review and required checks in repository settings. Editorial changes must also pass the source-only editorial guard. No changes are pushed automatically to the source and there is no automated source deletion.
