# Archbook: System Design and Architecture Notes

In-depth system design and architecture notes for senior and staff engineering interviews, organised like a system itself: **Fundamentals**, then the three pillars (**Compute**, **Storage**, **Network & Communication**), then the **Add-on Layers** that wrap them (reliability, security, observability, delivery, cost, governance), and finally **Case Studies**. Inside each chapter, topics are ordered by **how the ideas evolved**, and every post answers four questions: why it's needed, how it works, where it fails, and what came next.

Built with MkDocs Material, using the theme from [The Gradient Notebook](https://github.com/sghoshpzs/the-gradient-notebook).

Live site: <https://sghoshpzs.github.io/archbook/>

## Run locally

```bash
pip install -r requirements.txt
python tools/build_site.py   # regenerate home, path pages and nav
mkdocs serve                 # open http://127.0.0.1:8000
```

## Publish to GitHub Pages

Every push to `main` runs `.github/workflows/deploy.yml`, which builds the site with `mkdocs gh-deploy --strict` and pushes it to the `gh-pages` branch. In the repo settings, set Pages to *Deploy from a branch*, `gh-pages` / root.

## Structure

```
docs/
├── index.md                          # Home: the six path cards    (generated)
├── <path>/index.md                   # Path page: chapters + posts  (generated)
├── <path>/<chapter>/<post>.md        # Posts
└── <path>/<chapter>/img/             # Figures
paths: fundamentals/  compute/  storage/  network/  layers/  case-studies/
overrides/                            # Layout (post header, TOC box, header menu)
docs/javascripts/toc.js               # Left sticky TOC + right dash rail
docs/stylesheets/extra.css            # PaperMod-style look, status pills, path cards
hooks/reading_time.py                 # "Estimated reading time"
tools/build_site.py                   # PATHS: single source of truth
templates/post-template.md            # Start new posts from this
```

## Adding a post

1. Copy `templates/post-template.md` to `docs/<path>/<chapter>/<slug>.md`.
2. In `tools/build_site.py`, set that topic's status to `"deep"` or `"basic"`.
3. Run `python tools/build_site.py`, then `mkdocs build --strict`.

See `CLAUDE.md` for the full writing guide.
