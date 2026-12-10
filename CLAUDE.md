# Writing guide for Archbook

Archbook ("Archbook: System Design and Architecture Notes") is a learning blog on system design and architecture. Every thread that writes, rewrites or reviews a post follows this guide, so all posts read as one blog. Once the first in-depth post exists, it becomes the reference post: read it before writing, and when this guide and that post disagree, the post wins.

## 1. Who the site is for

- **Reader:** an engineer preparing for senior and staff level system design interviews. Sourav (the owner) is new to system design, so posts build from first principles but reach interview depth.
- **Goal:** comprehensive but easy to remember. Every post must be quick to revise from (TL;DR box, memory hook, trade-off table).
- No author bio, no dates, no archive page.

## 2. Site structure (do not change without asking)

- MkDocs Material with the theme copied from `sghoshpzs/the-gradient-notebook` (PaperMod look: centred column, TOC box on top, sticky left TOC, dash progress rail). Theme files: `overrides/`, `docs/stylesheets/extra.css`, `docs/javascripts/toc.js`, `docs/javascripts/video-row.js`, `hooks/reading_time.py`.
- **Six learning paths, shaped like a system:** Fundamentals (`docs/fundamentals/`), then the three pillars: Compute (`docs/compute/`), Storage (`docs/storage/`), Network & Communication (`docs/network/`); then Add-on Layers that wrap all three (`docs/layers/`: reliability, security, observability, delivery, cost, governance); then Case Studies (`docs/case-studies/`).
- Inside a chapter, topics are ordered by **how the ideas evolved**: each topic fixes the previous one's drawback. Chapters are nav headings only; there are no chapter index pages.
- **Each topic is written once.** Other posts link to it.
- `tools/build_site.py` is the single source of truth for paths, chapters, topics and status. Never hand-edit the generated files (`docs/index.md`, `docs/<path>/index.md`, the `nav:` block in `mkdocs.yml`, post `title`/`status` front matter).
- Suggest curriculum changes to Sourav before making them.

## 3. Adding or upgrading a post

1. Find the topic in `PATHS` in `tools/build_site.py` (slug, title, `limit` = the drawback the next topic fixes). If it's missing, add it in evolution order and say where it fits.
2. Start from `templates/post-template.md`; save as `docs/<path>/<chapter>/<slug>.md`; figures go in `docs/<path>/<chapter>/img/`.
3. Set the topic's status to `"deep"` (finished) or `"basic"` (draft).
4. Run `python tools/build_site.py`, then `mkdocs build --strict` (no errors or warnings).

## 4. Shape of every post (3,500 to 5,000 words)

Each post answers: **why is it needed → how does it work → where does it fail → what came next**.

1. Front matter, then a 1–3 sentence intro.
2. `!!! tip "TL;DR"` box: five key points and a memory hook.
3. `!!! abstract "Where this fits"`: path, chapter, prerequisites.
4. Motivating problem with one running example used through the whole post.
5. A mermaid `flowchart TD` of how the ideas evolved, each arrow labelled with the drawback the next idea fixed.
6. Numbered `##` sections, one per idea, each with: `!!! question "Why needed?"`, how it works, a `!!! example` with real numbers, an SVG diagram, `!!! failure "Drawback"`, `!!! success "What came next"`.
7. Long detail goes in collapsed `??? note` boxes so the main story reads quickly.
8. A trade-off table.
9. `## Interview questions`: 7–10 `??? question` items with full answers, several with numbers.
10. `## Further learning`: video cards (one paragraph each; `video-row.js` groups them).
11. `## References`: numbered list of primary sources (RFCs, official docs, papers, books such as *Designing Data-Intensive Applications*).

## 5. Writing style

- Diagrams and tables over prose. Short sentences, plain English, bold each key term on first use.
- Verify every claim against primary sources and cite them. Drafts Sourav pastes (for example from ChatGPT) are outlines: rewrite them, check them, and tell Sourav what was corrected.
- Show the working in estimates (`10M × 20 ÷ 86,400 ≈ 2,300 QPS`).
- When sources disagree, show both views.

## 6. Diagrams

- Flowcharts and sequences: mermaid. To colour a node, set the fill with `style` and wrap the label in a span with an explicit colour (Material ignores `style X color:`): dark fill `style C fill:#3c5ac8` + `C["<span style='color:#fff'>label</span>"]`.
- Architecture diagrams: hand-written or generated SVG in `img/`, embedded in a `<figure markdown="span">` with a caption. Must read well in light and dark mode.

## 7. Publishing

Repo `sghoshpzs/archbook`, served at <https://sghoshpzs.github.io/archbook/>. Pushing to `main` runs `.github/workflows/deploy.yml` (`mkdocs gh-deploy --force --strict` to `gh-pages`). **Ask Sourav before pushing.**
