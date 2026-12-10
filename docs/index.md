---
title: "Archbook"
kind: home
---

<p class="lead">System design and architecture notes for senior and staff engineering interviews, organised into five learning paths that go from basics to whole systems. Every post answers four questions: <b>why</b> it's needed, <b>how</b> it works, <b>where it fails</b>, and <b>what came next</b>.</p>

<div class="path-grid">
<a class="path-card" href="foundations/"><span class="path-card__num">Path 1</span><span class="path-card__title">Foundations</span><span class="path-card__text">How to think about a design, size it with rough numbers, and how requests travel between machines.</span><span class="path-card__meta">3 chapters · 1/9 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:11%"></span></span></a>
<a class="path-card" href="building-blocks/"><span class="path-card__num">Path 2</span><span class="path-card__title">Building Blocks</span><span class="path-card__text">The standard parts every design is assembled from: databases, storage, caches, queues and common components.</span><span class="path-card__meta">5 chapters · 0/16 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:0%"></span></span></a>
<a class="path-card" href="distributed-systems/"><span class="path-card__num">Path 3</span><span class="path-card__title">Distributed Systems</span><span class="path-card__text">What changes when one machine becomes many: consistency, scaling, failure and data processing.</span><span class="path-card__meta">4 chapters · 0/15 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:0%"></span></span></a>
<a class="path-card" href="architecture/"><span class="path-card__num">Path 4</span><span class="path-card__title">Architecture &amp; Patterns</span><span class="path-card__text">How systems are structured, secured, run, shipped, paid for and governed, up to TOGAF.</span><span class="path-card__meta">7 chapters · 0/24 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:0%"></span></span></a>
<a class="path-card" href="case-studies/"><span class="path-card__num">Path 5</span><span class="path-card__title">Case Studies</span><span class="path-card__text">Classic interview problems, designed end to end with the building blocks from the other paths.</span><span class="path-card__meta">2 chapters · 0/8 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:0%"></span></span></a>
</div>

## How the paths connect

```mermaid
flowchart TD
    F["1. Foundations<br/>requirements · estimation · networking · APIs"]
    B["2. Building Blocks<br/>databases · caches · queues · storage"]
    D["3. Distributed Systems<br/>consistency · scaling · reliability"]
    A["4. Architecture & Patterns<br/>microservices · security · cloud · ops · TOGAF"]
    C["5. Case Studies<br/>URL shortener · chat · feed · payments"]
    F --> B --> D --> A
    B --> C
    D --> C
    A --> C
    click F "foundations/"
    click B "building-blocks/"
    click D "distributed-systems/"
    click A "architecture/"
    click C "case-studies/"
```

New to system design? Read the paths in order. Preparing for an interview next week? Start with the [interview framework](foundations/index.md#thinking), then jump to the case studies.
