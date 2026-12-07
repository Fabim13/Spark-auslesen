"""Laedt den neuesten Paper-Server (stabil, sonst neuester Build) nach <ziel>."""
import json
import sys
import urllib.request

UA = {"User-Agent": "spark-auslesen-ci/1.0 (https://github.com/Fabim13/Spark-auslesen)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


proj = json.loads(get("https://fill.papermc.io/v3/projects/paper"))
ver = list(proj["versions"].values())[0][0]
builds = json.loads(get(f"https://fill.papermc.io/v3/projects/paper/versions/{ver}/builds"))
stabil = [b for b in builds if b.get("channel") == "STABLE"] or builds
url = stabil[0]["downloads"]["server:default"]["url"]
print("Paper", ver, url)
open(sys.argv[1], "wb").write(get(url))
