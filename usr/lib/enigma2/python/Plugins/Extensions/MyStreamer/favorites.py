# -*- coding: utf-8 -*-
"""Favorites storage and management for MyStreamer."""
import json
import os
import threading

FAVORITES_FILE = "/etc/enigma2/mystreamer_favorites.json"
_fav_lock = threading.Lock()


def get_item_key(item):
    """Return a unique string identifier for an item."""
    if not item:
        return ""
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        return str(item.get("url") or item.get("title") or "").strip()
    return str(item).strip()


def load_favorites():
    """Load list of favorite items from disk."""
    with _fav_lock:
        if not os.path.exists(FAVORITES_FILE):
            return []
        try:
            with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
                return []
        except Exception:
            return []


def save_favorites(items):
    """Save list of favorite items to disk."""
    with _fav_lock:
        try:
            folder = os.path.dirname(FAVORITES_FILE)
            if folder and not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)
            with open(FAVORITES_FILE, "w", encoding="utf-8") as f:
                json.dump(items, f, indent=2, ensure_ascii=False)
        except Exception:
            pass


def is_favorite(item):
    """Check if an item is currently favorited."""
    key = get_item_key(item)
    if not key:
        return False
    favs = load_favorites()
    return any(get_item_key(f) == key for f in favs)


def toggle_favorite(item, provider=None):
    """Toggle favorite status. Returns True if now favorited, False if unfavorited."""
    key = get_item_key(item)
    if not key:
        return False

    favs = load_favorites()
    idx = next((i for i, f in enumerate(favs) if get_item_key(f) == key), -1)

    if idx != -1:
        favs.pop(idx)
        save_favorites(favs)
        return False
    else:
        if isinstance(item, dict):
            c = dict(item)
        else:
            c = {"title": str(item), "url": str(item)}

        c.pop("cached_poster", None)
        if provider:
            c["provider"] = provider
        elif "provider" not in c or not c.get("provider"):
            try:
                from .scraper import get_provider_id
                c["provider"] = get_provider_id()
            except Exception:
                pass

        favs.insert(0, c)
        save_favorites(favs)
        return True


def get_favorites(provider=None):
    """Return all favorite items, optionally filtered by provider."""
    favs = load_favorites()
    if provider:
        return [f for f in favs if f.get("provider") == provider]
    return favs


def remove_favorite(item):
    """Remove an item from favorites."""
    key = get_item_key(item)
    if not key:
        return
    favs = load_favorites()
    favs = [f for f in favs if get_item_key(f) != key]
    save_favorites(favs)
