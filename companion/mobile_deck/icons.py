"""Extract and cache native application icons as 96x96 PNG data URIs."""

from __future__ import annotations

import base64
import hashlib
import io
import ipaddress
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

from .config import DeckConfig, get_app_data_dir

_MEMORY_ICON_CACHE: dict[str, Optional[str]] = {}
_MEMORY_FAVICON_CACHE: dict[str, Optional[str]] = {}


def _icons_cache_dir(cache_dir: Optional[Path] = None) -> Optional[Path]:
    target = cache_dir or (get_app_data_dir() / "icons")
    try:
        target.mkdir(parents=True, exist_ok=True)
        return target
    except OSError:
        return None


def _cache_file_for(app_id: str, cache_dir: Optional[Path] = None) -> Optional[Path]:
    folder = _icons_cache_dir(cache_dir)
    if folder is None:
        return None
    digest = hashlib.sha256(app_id.encode("utf-8")).hexdigest()[:24]
    return folder / f"{digest}_full192.png"


def _trim_transparent_margins(png_path: Path, target_size: int = 192) -> None:
    """Crop empty transparent margins (such as macOS .icns padding) so app icons fill buttons cleanly."""
    try:
        from PIL import Image
    except ImportError:
        return

    try:
        with Image.open(png_path) as raw:
            im = raw.convert("RGBA")
            w, h = im.size
            bbox = im.getchannel("A").point(lambda p: 255 if p >= 32 else 0).getbbox()
            if not bbox:
                return
            left, top, right, bottom = bbox
            bw, bh = right - left, bottom - top
            if bw <= 0 or bh <= 0 or (bw >= w - 2 and bh >= h - 2):
                return
            side = max(bw, bh)
            cx = (left + right) / 2.0
            cy = (top + bottom) / 2.0
            sq_left = max(0, int(round(cx - side / 2.0)))
            sq_top = max(0, int(round(cy - side / 2.0)))
            sq_right = min(w, sq_left + side)
            sq_bottom = min(h, sq_top + side)
            cropped = im.crop((sq_left, sq_top, sq_right, sq_bottom))
            if cropped.size != (target_size, target_size):
                cropped = cropped.resize((target_size, target_size), Image.Resampling.LANCZOS)
            cropped.save(png_path, format="PNG")
    except Exception:
        return


def get_app_icon_data_uri(
    app_id: str,
    name: Optional[str] = None,
    *,
    cache_dir: Optional[Path] = None,
) -> Optional[str]:
    """Return a cached 'data:image/png;base64,...' URI for app_id, or None if unavailable."""
    if not app_id:
        return None
    cache_key = f"{cache_dir}:{app_id.lower()}"
    if cache_key in _MEMORY_ICON_CACHE:
        return _MEMORY_ICON_CACHE[cache_key]

    png_path = _cache_file_for(app_id.lower(), cache_dir=cache_dir)
    if png_path is None:
        return None

    try:
        if png_path.exists() and png_path.stat().st_size > 0:
            uri = _encode_png(png_path)
            _MEMORY_ICON_CACHE[cache_key] = uri
            return uri
    except OSError:
        return None

    extracted = False
    if sys.platform == "darwin":
        extracted = _extract_macos_icon(app_id, name, png_path)
    elif sys.platform.startswith("linux"):
        extracted = _extract_linux_icon(app_id, png_path)

    try:
        if extracted and png_path.exists() and png_path.stat().st_size > 0:
            _trim_transparent_margins(png_path)
            uri = _encode_png(png_path)
            _MEMORY_ICON_CACHE[cache_key] = uri
            return uri
    except OSError:
        pass

    _MEMORY_ICON_CACHE[cache_key] = None
    return None


def _encode_png(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _find_macos_app_bundle(app_id: str, name: Optional[str] = None) -> Optional[Path]:
    """Locate a .app bundle on macOS by bundle identifier or display name."""
    search_dirs = [
        Path("/Applications"),
        Path("/Applications/Utilities"),
        Path("/System/Applications"),
        Path("/System/Applications/Utilities"),
        Path("/System/Volumes/Preboot/Cryptexes/App/System/Applications"),
        Path("/System/Library/CoreServices"),
        Path.home() / "Applications",
    ]
    target_lower = app_id.lower()
    name_lower = name.lower() if name else None

    for root in search_dirs:
        try:
            if not root.exists():
                continue
            raw_entries = list(root.iterdir())
        except OSError:
            continue
        entries: list[Path] = []
        for item in raw_entries:
            if item.suffix == ".app":
                entries.append(item)
            elif item.is_dir():
                try:
                    entries.extend(sub for sub in item.iterdir() if sub.suffix == ".app")
                except OSError:
                    continue
        for entry in entries:
            if entry.suffix != ".app":
                continue
            plist_path = entry / "Contents" / "Info.plist"
            try:
                if not plist_path.exists():
                    continue
                with plist_path.open("rb") as fh:
                    info = plistlib.load(fh)
                bid = str(info.get("CFBundleIdentifier") or "").lower()
                if bid == target_lower:
                    return entry
                if name_lower and entry.stem.lower() == name_lower:
                    return entry
            except Exception:
                continue

    # Spotlight fallback for apps installed outside standard folders
    if shutil.which("mdfind"):
        try:
            proc = subprocess.run(
                ["mdfind", f'kMDItemCFBundleIdentifier == "{app_id}"'],
                capture_output=True,
                text=True,
                timeout=3,
            )
            for line in proc.stdout.splitlines():
                candidate = Path(line.strip())
                if candidate.suffix == ".app" and candidate.exists():
                    return candidate
        except Exception:
            pass
    return None


def _extract_macos_icon(app_id: str, name: Optional[str], out_png: Path) -> bool:
    bundle = _find_macos_app_bundle(app_id, name)
    if bundle is None:
        return False

    resources = bundle / "Contents" / "Resources"
    plist_path = bundle / "Contents" / "Info.plist"
    icns_path: Optional[Path] = None

    if plist_path.exists():
        try:
            with plist_path.open("rb") as fh:
                info = plistlib.load(fh)
            raw_icon = info.get("CFBundleIconFile") or info.get("CFBundleIconName")
            if isinstance(raw_icon, str) and raw_icon.strip():
                candidate = resources / (raw_icon if raw_icon.endswith(".icns") else f"{raw_icon}.icns")
                if candidate.exists():
                    icns_path = candidate
        except Exception:
            pass

    if icns_path is None and resources.exists():
        icns_files = sorted(resources.glob("*.icns"))
        if icns_files:
            icns_path = icns_files[0]

    sips = shutil.which("sips")
    if icns_path is not None and sips:
        try:
            proc = subprocess.run(
                [sips, "-s", "format", "png", "-z", "192", "192", str(icns_path), "--out", str(out_png)],
                capture_output=True,
                text=True,
                timeout=6,
            )
            if proc.returncode == 0 and out_png.exists():
                return True
        except Exception:
            pass

    # Fallback: QuickLook thumbnail for Assets.car-only system apps
    qlmanage = shutil.which("qlmanage")
    if qlmanage:
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                subprocess.run(
                    [qlmanage, "-t", "-s", "192", "-o", tmp_dir, str(bundle)],
                    capture_output=True,
                    text=True,
                    timeout=6,
                )
                generated = next(Path(tmp_dir).glob("*.png"), None)
                if generated is not None:
                    out_png.write_bytes(generated.read_bytes())
                    return True
        except Exception:
            pass

    return False


def _extract_linux_icon(app_id: str, out_png: Path) -> bool:
    desktop_dirs = [
        Path("/usr/share/applications"),
        Path.home() / ".local" / "share" / "applications",
    ]
    icon_name: Optional[str] = None
    for root in desktop_dirs:
        desktop_file = root / f"{app_id}.desktop"
        if desktop_file.exists():
            for line in desktop_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("Icon="):
                    icon_name = line.split("=", 1)[1].strip()
                    break
            break

    if not icon_name:
        return False

    if os.path.isabs(icon_name) and Path(icon_name).exists() and icon_name.endswith(".png"):
        out_png.write_bytes(Path(icon_name).read_bytes())
        return True

    for size in ("96x96", "128x128", "64x64", "48x48"):
        for base in (
            Path("/usr/share/icons/hicolor") / size / "apps",
            Path("/usr/share/pixmaps"),
        ):
            candidate = base / f"{icon_name}.png"
            if candidate.exists():
                out_png.write_bytes(candidate.read_bytes())
                return True
    return False


def resolve_app_icons_for_config(
    config: DeckConfig,
    *,
    cache_dir: Optional[Path] = None,
) -> dict[str, str]:
    """Collect data URI icons for every switch_app button in config."""
    icons: dict[str, str] = {}
    for button in config.iter_buttons():
        if button.action.type == "switch_app":
            app_id = str(button.action.params.get("appId") or "").strip()
            name = button.action.params.get("name")
            app_name = str(name).strip() if isinstance(name, str) and name.strip() else button.label
            if app_id and app_id not in icons:
                uri = get_app_icon_data_uri(app_id, app_name, cache_dir=cache_dir)
                if uri:
                    icons[app_id] = uri
    return icons


def extract_domain_from_url(raw_url: str) -> Optional[str]:
    """Return a clean public domain from a user URL, or None for local paths/IPs."""
    text = (raw_url or "").strip()
    if not text or text.startswith("/") or text.startswith("~"):
        return None
    candidate = text if "://" in text else (f"https://{text}" if "." in text else "")
    if not candidate:
        return None
    parsed = urllib.parse.urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        return None
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host or host == "localhost" or "." not in host:
        return None
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return None
    except ValueError:
        pass
    return host


def _convert_image_bytes_to_png(raw_bytes: bytes, out_path: Path, size: int = 128) -> bool:
    try:
        from PIL import Image
    except ImportError:
        if raw_bytes.startswith(b"\x89PNG"):
            out_path.write_bytes(raw_bytes)
            return True
        return False

    try:
        with Image.open(io.BytesIO(raw_bytes)) as raw:
            im = raw.convert("RGBA")
            if im.size != (size, size):
                im = im.resize((size, size), Image.Resampling.LANCZOS)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            im.save(out_path, format="PNG")
            return True
    except Exception:
        return False


def get_favicon_data_uri(url: str, *, cache_dir: Optional[Path] = None) -> Optional[str]:
    """Fetch, normalize to 128x128 PNG, and cache the favicon for a public URL."""
    domain = extract_domain_from_url(url)
    if not domain:
        return None

    cache_key = f"{cache_dir}:{domain}"
    if cache_key in _MEMORY_FAVICON_CACHE:
        return _MEMORY_FAVICON_CACHE[cache_key]

    folder = _icons_cache_dir(cache_dir)
    if folder is None:
        return None
    digest = hashlib.sha256(domain.encode("utf-8")).hexdigest()[:24]
    png_path = folder / f"fav_{digest}.png"

    try:
        if png_path.exists() and png_path.stat().st_size > 0:
            uri = _encode_png(png_path)
            _MEMORY_FAVICON_CACHE[cache_key] = uri
            return uri
    except OSError:
        return None

    encoded_domain = urllib.parse.quote(domain, safe="")
    candidates = [
        f"https://www.google.com/s2/favicons?domain={encoded_domain}&sz=128",
        f"https://{domain}/apple-touch-icon.png",
        f"https://{domain}/favicon.ico",
    ]
    headers = {"User-Agent": "MobileDeck/1.0 (+https://localhost)"}
    for candidate_url in candidates:
        try:
            req = urllib.request.Request(candidate_url, headers=headers)
            with urllib.request.urlopen(req, timeout=4) as resp:
                if resp.status != 200:
                    continue
                raw_bytes = resp.read(512 * 1024)
            if raw_bytes and _convert_image_bytes_to_png(raw_bytes, png_path, size=128):
                uri = _encode_png(png_path)
                _MEMORY_FAVICON_CACHE[cache_key] = uri
                return uri
        except Exception:
            continue

    _MEMORY_FAVICON_CACHE[cache_key] = None
    return None
