---
title: "Pillar 3: Network & Communication"
kind: path
seo_title: "Networking in System Design: Protocols, APIs & Queues"
description: "Networking for system design interviews: how requests and messages travel, from protocols and traffic management to APIs and message queues."
---

<p class="lead">How requests and messages travel: protocols, traffic management, APIs and queues.</p>

<div class="path-progress"><div class="path-progress__bar" style="width:36%"></div></div>
<p class="path-progress__label">5 of 14 posts written</p>


## 1. Networking Basics {#networking}

Every design is machines talking over a network. Know what happens between a click and a response.

<div class="post-list">
<a class="post-item" href="networking/url-to-response/"><span class="post-item__title">From URL to Response: Layers, IP, TCP, UDP &amp; DNS</span><span class="pill pill--deep">In-depth</span></a>
<a class="post-item" href="networking/http-tls/"><span class="post-item__title">HTTP/1.1, HTTP/2, HTTP/3, TLS &amp; mTLS</span><span class="pill pill--deep">In-depth</span></a>
<a class="post-item" href="networking/network-devices/"><span class="post-item__title">Network Devices: Switches, Bridges, Routers &amp; VLANs (with Linux)</span><span class="pill pill--deep">In-depth</span></a>
<a class="post-item" href="networking/container-networking/"><span class="post-item__title">Container Networking: Namespaces, veth, Bridges, VXLAN &amp; CNI</span><span class="pill pill--deep">In-depth</span></a>
<a class="post-item" href="networking/cloud-networking/"><span class="post-item__title">Cloud Networking: VPCs, Subnets &amp; Private Connectivity</span><span class="pill pill--deep">In-depth</span></a>
</div>

## 2. Traffic Management {#traffic}

Spread load, keep it close to users, and protect services from too much of it.

<div class="post-list">
<div class="post-item post-item--planned"><span class="post-item__title">Proxies, Reverse Proxies &amp; Load Balancers (L4 vs L7)</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Content Delivery Networks (CDN)</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">API Gateways &amp; Service Mesh</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Rate Limiting: Token Bucket, Leaky Bucket &amp; Sliding Window</span><span class="pill pill--planned">Planned</span></div>
</div>

## 3. API Design {#apis}

Services are only as usable as the contracts between them.

<div class="post-list">
<div class="post-item post-item--planned"><span class="post-item__title">API Styles: REST, gRPC, GraphQL &amp; WebSockets</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">API Design in Practice: Idempotency, Pagination, Versioning &amp; Errors</span><span class="pill pill--planned">Planned</span></div>
</div>

## 4. Messaging & Asynchronous Communication {#messaging}

Not every task must finish before the user gets a reply. Queues decouple and absorb spikes.

<div class="post-list">
<div class="post-item post-item--planned"><span class="post-item__title">Message Queues &amp; RabbitMQ</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Event Streams &amp; Kafka</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Delivery Guarantees, Retries &amp; Dead-Letter Queues</span><span class="pill pill--planned">Planned</span></div>
</div>
