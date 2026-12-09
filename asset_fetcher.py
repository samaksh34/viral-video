#!/usr/bin/env python3
"""
Hidden Atlas — Dynamic Visual Asset Fetcher
- Fetches topic-specific high-resolution historical, space, and archaeological imagery
- Uses Wikipedia Page Images & Wikimedia Commons 1920px thumbnail endpoints
- Falls back gracefully to previously fetched topic scenes or an atmospheric backdrop
- Wipes temporary scene images upon upload verification
"""

import io
import re
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path
from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
TEMP_SCENES_DIR = ASSETS_DIR / "temp_scenes"
TEMP_SCENES_DIR.mkdir(parents=True, exist_ok=True)

API_USER_AGENT = "HiddenAtlasBot/1.0 (https://github.com/hidden-atlas; contact@hiddenatlas.local) Python-urllib/3.11"
CDN_HEADERS = {
    "User-Agent": API_USER_AGENT,
}


def clean_query(q: str) -> str:
    """Removes special characters that might break API queries."""
    return re.sub(r"[^\w\s-]", "", q).strip()


def download_image_pil(img_url: str, timeout: int = 15) -> Image.Image:
    """Downloads an image from URL with polite Wikimedia headers and 429 retry."""
    last_err = None
    for attempt in range(3):
        if attempt > 0:
            time.sleep(1.5 * attempt)
        try:
            req = urllib.request.Request(img_url, headers=CDN_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                im = Image.open(io.BytesIO(data))
                return im.convert("RGB")
        except Exception as e:
            last_err = e
            if "429" not in str(e):
                raise
    raise last_err


def search_wikipedia_page_image(query: str):
    """Searches Wikipedia for the best matching article and retrieves its 1920px thumbnail URL."""
    try:
        s_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json"
        req = urllib.request.Request(s_url, headers={"User-Agent": API_USER_AGENT})
        titles_to_try = []
        with urllib.request.urlopen(req, timeout=8) as r:
            s_data = json.loads(r.read().decode("utf-8"))
            for res in s_data.get("query", {}).get("search", [])[:3]:
                titles_to_try.append(res["title"])

        if not titles_to_try:
            titles_to_try = [query]

        for title in titles_to_try:
            p_url = f"https://en.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(title)}&prop=pageimages&pithumbsize=1920&format=json"
            req_p = urllib.request.Request(p_url, headers={"User-Agent": API_USER_AGENT})
            with urllib.request.urlopen(req_p, timeout=8) as r_p:
                p_data = json.loads(r_p.read().decode("utf-8"))
                for page in p_data.get("query", {}).get("pages", {}).values():
                    thumb = page.get("thumbnail", {})
                    src_url = thumb.get("source", "")
                    if src_url and ".svg" not in src_url.lower():
                        return src_url, f"Wikipedia ({title})"
    except Exception:
        pass
    return None, None


def search_commons_image(query: str):
    """Searches Wikimedia Commons for 1920px thumbnail images matching the query."""
    try:
        c_url = f"https://commons.wikimedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&srnamespace=6&format=json"
        req_c = urllib.request.Request(c_url, headers={"User-Agent": API_USER_AGENT})
        with urllib.request.urlopen(req_c, timeout=8) as r_c:
            c_data = json.loads(r_c.read().decode("utf-8"))
            results = c_data.get("query", {}).get("search", [])

        for res in results[:5]:
            t = res["title"]
            if any(ext in t.lower() for ext in [".pdf", ".ogg", ".webm", ".djvu", ".svg", ".tif", ".tiff"]):
                continue

            info_url = f"https://commons.wikimedia.org/w/api.php?action=query&titles={urllib.parse.quote(t)}&prop=imageinfo&iiprop=url|size&iiurlwidth=1920&format=json"
            req_info = urllib.request.Request(info_url, headers={"User-Agent": API_USER_AGENT})
            with urllib.request.urlopen(req_info, timeout=8) as r_info:
                d_info = json.loads(r_info.read().decode("utf-8"))
                for p in d_info.get("query", {}).get("pages", {}).values():
                    imginfo = p.get("imageinfo", [{}])[0]
                    u = imginfo.get("thumburl") or imginfo.get("url")
                    if u:
                        return u, f"Commons ({t})"
    except Exception:
        pass
    return None, None


def fetch_single_scene_image(query: str, out_path: Path) -> bool:
    """Tries multiple strategies to fetch a high-res image and save it as JPEG."""
    clean_q = clean_query(query)

    img_url, src = search_wikipedia_page_image(clean_q)

    if not img_url:
        img_url, src = search_commons_image(clean_q)

    if not img_url and len(clean_q.split()) > 2:
        shorter_q = " ".join(clean_q.split()[:2])
        img_url, src = search_wikipedia_page_image(shorter_q)
        if not img_url:
            img_url, src = search_commons_image(shorter_q)

    if img_url:
        try:
            im = download_image_pil(img_url)
            w, h = im.size
            if w < 1080 and h < 1080:
                scale = max(1080 / w, 1080 / h)
                im = im.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

            im.save(out_path, "JPEG", quality=92)
            print(f"  [OK] Fetched [{query[:32]}] via {src} ({im.size[0]}x{im.size[1]})")
            return True
        except Exception as e:
            print(f"  Error downloading image from {img_url}: {e}")

    return False


def _ensure_fallback_backdrop(out_path: Path) -> Path:
    """Generates a moody dark documentary fallback image if needed."""
    if not out_path.exists():
        img = Image.new("RGB", (1080, 1920), (12, 16, 28))
        draw = ImageDraw.Draw(img)
        for y in range(1920):
            shade = int(12 + 16 * (1.0 - abs(y - 960) / 960))
            draw.line([(0, y), (1080, y)], fill=(shade, shade + 4, shade + 14))
        img.save(out_path, "JPEG", quality=90)
    return out_path


def fetch_scene_assets(topic: dict) -> dict:
    """
    Fetches topic-specific unique images for every scene in the topic.
    Returns a dict mapping scene_key to Path.
    """
    TEMP_SCENES_DIR.mkdir(parents=True, exist_ok=True)
    scene_paths = {}

    scene_queries = topic.get("scene_queries", {})
    topic_id = topic.get("id", "topic")
    fallback_path = _ensure_fallback_backdrop(TEMP_SCENES_DIR / "_fallback_backdrop.jpg")
    fetched_pool = []
    topic_fallback_q = topic.get("fallback_query") or clean_query(topic.get("title", "").replace("#shorts", ""))

    for scene_key, query in scene_queries.items():
        time.sleep(0.6)
        out_file = TEMP_SCENES_DIR / f"{topic_id}_{scene_key}.jpg"

        if out_file.exists() and out_file.stat().st_size > 15000:
            scene_paths[scene_key] = out_file
            fetched_pool.append(out_file)
            print(f"  Using cached asset for [{scene_key}]: {out_file.name}")
            continue

        print(f"Fetching unique image for [{scene_key}]: '{query}'...")
        success = fetch_single_scene_image(query, out_file)
        if not success and topic_fallback_q and topic_fallback_q != query:
            print(f"  Retrying [{scene_key}] with topic fallback '{topic_fallback_q}'...")
            success = fetch_single_scene_image(topic_fallback_q, out_file)

        if success and out_file.exists():
            scene_paths[scene_key] = out_file
            fetched_pool.append(out_file)
        else:
            print(f"  [WARN] Could not find image for [{query}], reusing best topic scene.")
            if fetched_pool:
                scene_paths[scene_key] = fetched_pool[len(scene_paths) % len(fetched_pool)]
            else:
                scene_paths[scene_key] = fallback_path

    # Replace any early scenes that hit fallback_path if later scenes succeeded
    if fetched_pool:
        for idx, k in enumerate(list(scene_paths.keys())):
            if scene_paths[k] == fallback_path:
                scene_paths[k] = fetched_pool[idx % len(fetched_pool)]

    if not scene_paths:
        scene_paths["hook"] = fallback_path

    return scene_paths


def wipe_temp_scene_assets():
    """Wipes out all temporary scene images after verified upload."""
    if TEMP_SCENES_DIR.exists():
        count = 0
        for f in TEMP_SCENES_DIR.glob("*"):
            if f.is_file():
                try:
                    f.unlink()
                    count += 1
                except Exception as e:
                    print(f"Error deleting {f.name}: {e}")
        print(f"Cleaned {count} temporary scene image(s) from assets/temp_scenes/")
