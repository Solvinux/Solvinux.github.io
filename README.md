# Solvinux Solutions, Inc.

A compact, fast, static technology services site and knowledge journal for https://solvinux.github.io/.

## Local preview
Python 3.11+; no third-party packages or client frameworks.
```sh
python scripts/build.py --validate-only
python scripts/test_build.py
python scripts/build.py --out dist
python -m http.server 8000 --directory dist
```
Build creates a fresh output directory and never overwrites an existing one. Read [the editorial guide](docs/EDITORIAL.md) and [the post template](docs/post-template.json) before adding content. Editorial source changes are reviewed PRs limited to numbered JSON volumes and verified local artwork. Content approval and review are mandatory; source files are public.

GitHub Pages should use **GitHub Actions** deployment. On master the workflow builds a clean static artifact; source, draft data and scripts are not deployed. Activate mandatory review/check requirements in repo settings. No auto-push of data and no automated source deletion.
