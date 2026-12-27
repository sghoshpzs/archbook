<p align="center">
  <a href="https://sghoshpzs.github.io/archbook/"><img src="docs/assets/logo.png" alt="Archbook logo" height="140"></a>
</p>

<h1 align="center">Archbook: System Design and Architecture Notes</h1>

<p align="center"><b><a href="https://sghoshpzs.github.io/archbook/">Read the blog</a></b> · <a href="#contributing">Contribute</a> · <a href="#test-locally">Test locally</a></p>

## About this blog

Archbook is a free learning blog on system design and architecture, written for engineers preparing for senior and staff level interviews. Posts start from first principles and build up to interview depth.

It's organised like a system itself:

| Path | What it covers |
|---|---|
| **Fundamentals** | Requirements, estimation and distributed systems basics |
| **Compute** | Where code runs: architecture styles, scaling, platforms, data processing |
| **Storage** | Where data lives: databases, replication, sharding, caches, files, search |
| **Network & Communication** | How requests travel: protocols, traffic management, APIs, queues |
| **Add-on Layers** | What wraps all three: reliability, security, observability, delivery, cost, governance |
| **Case Studies** | Classic interview problems, designed end to end |

Topics are ordered by **how the ideas evolved**: each one fixes a drawback of the one before. Every post answers four questions: **why** it's needed, **how** it works, **where it fails**, and **what came next**. Each has a short summary, diagrams, worked numbers, a trade-off table and interview questions.

The blog is still growing. Topics marked *Planned* on the site haven't been written yet.

## Contributing

Corrections, clearer explanations, better diagrams and new posts are all welcome.

| You want to | Do this |
|---|---|
| Ask a question about a post | Comment at the end of that post |
| Report a mistake or a broken link | [Open an issue](https://github.com/sghoshpzs/archbook/issues) with the post's link, what's wrong and, if you can, a source |
| Fix something small | Open a pull request |
| Write or rewrite a post | Open an issue first, so we can agree the topic and where it fits |

### Open a pull request

1. Fork the repo and create a branch: `git checkout -b fix-tls-handshake`
2. Make your change. Posts are Markdown files in `docs/<path>/<chapter>/`.
3. [Test it locally](#test-locally). The strict build must pass.
4. Open a pull request against `main` that says what changed and why. For factual changes, link a source.

### Write a post

1. Find the topic in `PATHS` in `tools/build_site.py`. If it isn't there, suggest it in an issue first.
2. Copy `templates/post-template.md` to `docs/<path>/<chapter>/<slug>.md`, using the topic's slug. Figures go in an `img/` folder next to it.
3. In `tools/build_site.py`, set the topic's status to `"deep"` (finished) or `"basic"` (early version).
4. Run `python tools/build_site.py` to update the home page, path pages and menu.

Before you open the pull request, check that:

- [ ] claims are backed by primary sources (RFCs, official docs, papers, books) listed under *References*
- [ ] estimates show their working
- [ ] text and diagrams are your own, or their licence allows reuse and you credit the source
- [ ] diagrams are readable in both light and dark mode

By contributing, you agree that your text and figures are published under CC BY-NC 4.0 and your code under Apache 2.0 (see [License](#license)).

[CLAUDE.md](CLAUDE.md) has the full writing guide: post structure, style and diagram rules.

**Don't edit generated content by hand**, because the script overwrites it: `docs/index.md`, `docs/<path>/index.md`, the `nav:` block in `mkdocs.yml`, and the `title` and `status` lines at the top of posts.

## Test locally

You need Git and Python 3.10 or newer.

**1. Get the code** (use your fork's address if you plan to contribute)

```bash
git clone https://github.com/sghoshpzs/archbook.git
cd archbook
```

**2. Create a virtual environment and install the tools**

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**3. Preview the site**

```bash
mkdocs serve
```

Open <http://127.0.0.1:8000/archbook/>. The page reloads when you save a post. After changing `overrides/` or `hooks/`, stop the server with Ctrl+C and start it again.

**4. Run the same check as the live site**

```bash
mkdocs build --strict
```

It must finish without errors or warnings; broken internal links fail it. The result goes to `site/`, which Git ignores.

**5. Look at your page** in light and dark mode, in a narrow window, and as a PDF (the download icon at the top of a post).

> [!NOTE]
> In local preview, claps aren't sent to the counter, but **comments are real**: anything you post appears publicly in this repo's Discussions.

If a style change doesn't show up, hard-refresh the page (Ctrl+F5, or Cmd+Shift+R on a Mac).

## Install as an app

Archbook is a progressive web app: it can be installed, and pages you have opened can be read offline.

| Device | How to install |
|---|---|
| Android (Chrome) | Menu → **Add to Home screen** or **Install app** |
| iPhone / iPad (Safari) | Share → **Add to Home Screen** |
| Computer (Chrome, Edge) | Install icon in the address bar |

It's built from `docs/manifest.webmanifest`, `docs/sw.js` (offline copy), `docs/offline.html` and `docs/assets/pwa/` (icons). Local preview at `127.0.0.1` turns the offline copy off.

## Search engines

- Each post has a `description` (110–160 characters) at the top of its file. It's the text under the title in search results. `build_site.py` prints a note if one is missing.
- Page titles, link previews, structured data and the sitemap are built automatically (`overrides/main.html`, `hooks/seo.py`).
- Search titles and descriptions of the path pages are `seo_title` and `seo_desc` in `tools/build_site.py`.

To register the site with Google:

1. In [Search Console](https://search.google.com/search-console), add the **URL prefix** `https://sghoshpzs.github.io/archbook/` and choose **HTML tag**.
2. Copy only the `content="..."` value into `extra.search_verification.google` in `mkdocs.yml`, then publish.
3. Click **Verify**, then submit `sitemap.xml` under **Sitemaps**.

## Project structure

```
docs/
├── index.md                          # Home: the six path cards     (generated)
├── <path>/index.md                   # Path page: chapters + posts  (generated)
├── <path>/<chapter>/<post>.md        # Posts
├── <path>/<chapter>/img/             # Figures
├── assets/                           # Logo, tab icon, link-preview image
├── javascripts/                      # Side contents, zoom, claps, comments, PDF
└── stylesheets/extra.css             # Look and feel, including the PDF layout
hooks/                                # Reading time, descriptions, sitemap dates, app cache version
overrides/                            # Page layout and header
templates/post-template.md            # Start new posts from this
tools/build_site.py                   # PATHS: the list of paths, chapters and topics
mkdocs.yml                            # Site settings
```

Built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/), using the theme from [The Gradient Notebook](https://github.com/sghoshpzs/the-gradient-notebook).

## Publishing (maintainer notes)

Every push to `main`, including a merged pull request, runs `.github/workflows/deploy.yml`. It builds the site with `mkdocs gh-deploy --strict` and pushes it to the `gh-pages` branch. In the repo settings, Pages must be set to *Deploy from a branch*, `gh-pages` / root.

## Comments and claps (maintainer notes)

Settings are under `extra` in `mkdocs.yml`; the code is in `docs/javascripts/post-actions.js` and `overrides/main.html`.

**Comments** use [giscus](https://giscus.app): each post gets a thread in this repo's GitHub Discussions. One-time setup:

1. Repo **Settings → General → Features**: tick **Discussions**.
2. Install the [giscus app](https://github.com/apps/giscus) and give it access to this repo only.
3. Open `https://giscus.app/api/discussions/categories?repo=sghoshpzs/archbook` and copy the `id` of **Announcements** (only maintainers and giscus can start threads there; anyone can reply).
4. Put it in `category_id` under `extra.giscus`, then build and publish.

Until `category_id` is set, the live site hides comments and local preview shows a reminder. Moderate comments in the repo's Discussions tab.

**Claps** are counted by the Cloudflare Worker in The Gradient Notebook's repo (`tools/claps-worker`), shared by both blogs. Archbook's counts are stored under `/archbook/...`. Each reader can give 10 claps per post. Local preview shows totals but doesn't send claps.

## License

| What | Licence |
|---|---|
| **Posts and figures:** the text and original diagrams in `docs/` | [CC BY-NC 4.0](LICENSE-CONTENT) |
| **Code:** `tools/`, `hooks/`, `overrides/`, `docs/javascripts/`, `docs/stylesheets/`, site settings, and code samples in posts | [Apache 2.0](LICENSE) |

You can share and adapt the posts for non-commercial use if you give credit, link to the original post and the licence, and say if you changed anything. For example:

> "Post title" by Sourav Ghosh, [Archbook](https://sghoshpzs.github.io/archbook/), licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

**Not covered:** other people's material, such as video thumbnails, product names and logos, quotations, and figures marked as adapted from another source. Those stay under their owners' terms.

For commercial use of the posts, open an issue to ask.
