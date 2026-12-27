"""Stamps a build id into site/sw.js so each deploy gets fresh service-worker caches."""
import os
import time


def on_post_build(config, **kwargs):
    path = os.path.join(config["site_dir"], "sw.js")
    if not os.path.exists(path):
        return
    build_id = (os.environ.get("GITHUB_SHA") or "")[:12] or str(int(time.time()))
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.replace("__BUILD_ID__", build_id))
