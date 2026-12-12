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
    elif sys.platform == "win32":
        extracted = _extract_windows_icon(app_id, name, png_path)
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


_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def _parse_icon_location(raw: str) -> tuple[str, int]:
    """Split a Windows 'path,index' icon location string."""
    cleaned = raw.strip()
    if "," in cleaned:
        left, right = cleaned.rsplit(",", 1)
        try:
            idx = int(right.strip())
            from mobile_deck.platform.windows import _clean_windows_path

            return _clean_windows_path(left), idx
        except ValueError:
            pass
    from mobile_deck.platform.windows import _clean_windows_path

    return _clean_windows_path(cleaned), 0


def _save_image_to_png(src_path: Path, out_png: Path, target_size: int = 192) -> bool:
    """Convert a .ico/.png/.bmp/.jpg image file into a normalized PNG."""
    try:
        from PIL import Image

        with Image.open(src_path) as im:
            # For multi-size .ico files, pick the largest available icon frame.
            if getattr(im, "format", "") == "ICO" and hasattr(im, "ico"):
                try:
                    sizes = sorted(im.ico.sizes(), key=lambda s: s[0] * s[1], reverse=True)
                    if sizes:
                        im = im.ico.getimage(sizes[0])
                except Exception:
                    pass
            rgba = im.convert("RGBA")
            if max(rgba.size) > target_size:
                resampling = getattr(Image, "Resampling", Image).LANCZOS
                rgba.thumbnail((target_size, target_size), resampling)
            rgba.save(out_png, format="PNG")
            return out_png.exists() and out_png.stat().st_size > 0
    except Exception:
        return False


def _resolve_windows_icon_source(app_id: str, name: Optional[str]) -> tuple[Optional[Path], int]:
    """Resolve an appId/name on Windows to an icon file or executable + icon index."""
    import os
    import shutil
    from mobile_deck.platform.windows import _clean_windows_path, resolve_windows_shortcut

    raw_cleaned = _clean_windows_path(app_id)
    direct = Path(os.path.expandvars(raw_cleaned)) if raw_cleaned else None
    if direct and direct.exists():
        if direct.suffix.lower() == ".lnk":
            target, icon_loc = resolve_windows_shortcut(direct)
            if icon_loc:
                ic_path_str, ic_idx = _parse_icon_location(icon_loc)
                ic_path = Path(os.path.expandvars(ic_path_str))
                if ic_path.exists():
                    return ic_path, max(0, ic_idx)
            if target:
                tgt_path = Path(os.path.expandvars(target))
                if tgt_path.exists():
                    return tgt_path, 0
        return direct, 0

    # Check executable name on PATH
    for candidate_name in (app_id, name):
        if candidate_name:
            found = shutil.which(candidate_name) or shutil.which(f"{candidate_name}.exe")
            if found:
                return Path(found), 0

    # Check Windows App Paths registry
    try:
        import winreg

        names_to_try = [x for x in (app_id, name) if x]
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for n in names_to_try:
                exe_key = n if n.lower().endswith(".exe") else f"{n}.exe"
                sub = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_key}"
                try:
                    with winreg.OpenKey(hive, sub) as key:
                        val, _ = winreg.QueryValueEx(key, None)
                        p = Path(os.path.expandvars(_clean_windows_path(str(val))))
                        if p.exists():
                            return p, 0
                except OSError:
                    pass
    except ImportError:
        pass

    # Fallback: match Start Menu .lnk shortcuts by stem/name
    targets = {x.lower().removesuffix(".exe") for x in (app_id, name) if x}
    start_dirs = [
        Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs",
        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs",
    ]
    for root in start_dirs:
        if not root.exists():
            continue
        try:
            for lnk in root.rglob("*.lnk"):
                if lnk.stem.lower() in targets:
                    target, icon_loc = resolve_windows_shortcut(lnk)
                    if icon_loc:
                        ic_str, ic_idx = _parse_icon_location(icon_loc)
                        ic_p = Path(os.path.expandvars(ic_str))
                        if ic_p.exists():
                            return ic_p, max(0, ic_idx)
                    if target:
                        tgt_p = Path(os.path.expandvars(target))
                        if tgt_p.exists():
                            return tgt_p, 0
        except OSError:
            pass

    return None, 0


def _extract_hicon_with_win32(exe_path: Path, icon_index: int, out_png: Path) -> bool:
    """Extract an icon from a Windows .exe/.dll via Win32 PrivateExtractIcons."""
    try:
        import win32gui  # type: ignore
        import win32ui  # type: ignore
        from PIL import Image
    except ImportError:
        return False

    hicon = None
    hbm_color = None
    hbm_mask = None
    try:
        res = win32gui.PrivateExtractIcons(str(exe_path), icon_index, 128, 128, 1)
        icons = res[0] if isinstance(res, tuple) and res else res
        if isinstance(icons, (list, tuple)) and icons:
            hicon = icons[0]
        elif isinstance(icons, int) and icons:
            hicon = icons
        if not hicon:
            large, small = win32gui.ExtractIconEx(str(exe_path), icon_index, 1)
            for s in small or []:
                win32gui.DestroyIcon(s)
            if large:
                hicon = large[0]
                for extra in large[1:]:
                    win32gui.DestroyIcon(extra)
        if not hicon:
            return False

        info = win32gui.GetIconInfo(hicon)
        hbm_mask = info[3]
        hbm_color = info[4]
        if not hbm_color:
            return False

        bmp_obj = win32gui.GetObject(hbm_color)
        width, height = int(bmp_obj.bmWidth), int(bmp_obj.bmHeight)
        bpp = int(bmp_obj.bmBitsPixel)
        if width <= 0 or height <= 0 or bpp != 32:
            return False

        py_bmp = win32ui.CreateBitmapFromHandle(hbm_color)
        raw = py_bmp.GetBitmapBits(True)
        img = Image.frombuffer("RGBA", (width, height), raw, "raw", "BGRA", 0, 1)
        # Ensure alpha channel is actually populated (some legacy icons have all-0 alpha)
        alpha = img.getchannel("A")
        if alpha.getbbox() is None:
            return False
        img.save(out_png, format="PNG")
        return out_png.exists() and out_png.stat().st_size > 0
    except Exception:
        return False
    finally:
        for obj in (hbm_color, hbm_mask):
            if obj:
                try:
                    win32gui.DeleteObject(obj)
                except Exception:
                    pass
        if hicon:
            try:
                win32gui.DestroyIcon(hicon)
            except Exception:
                pass


def _extract_windows_icon_powershell(exe_path: Path, out_png: Path) -> bool:
    """Fallback Windows icon extractor using .NET ExtractAssociatedIcon without a console window."""
    src_escaped = str(exe_path).replace("'", "''")
    dst_escaped = str(out_png).replace("'", "''")
    script = (
        "Add-Type -AssemblyName System.Drawing; "
        f"$ic = [System.Drawing.Icon]::ExtractAssociatedIcon('{src_escaped}'); "
        "if ($ic) { "
        "$bmp = $ic.ToBitmap(); "
        f"$bmp.Save('{dst_escaped}', [System.Drawing.Imaging.ImageFormat]::Png); "
        "$bmp.Dispose(); $ic.Dispose() }"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=_CREATE_NO_WINDOW,
        )
        return out_png.exists() and out_png.stat().st_size > 0
    except Exception:
        return False


def _pick_best_uwp_asset(install_dir: Path, rel_asset: str) -> Optional[Path]:
    """Find highest-resolution qualified UWP PNG asset matching AppxManifest relative path."""
    cleaned = rel_asset.replace("\\", "/").lstrip("/")
    direct = install_dir / cleaned
    parent = direct.parent
    if not parent.exists():
        return direct if direct.exists() else None
    stem = direct.stem
    ext = direct.suffix or ".png"
    candidates = [
        p
        for p in parent.iterdir()
        if p.is_file()
        and p.suffix.lower() == ".png"
        and (p.stem == stem or p.stem.startswith(f"{stem}."))
    ]
    if candidates:
        # Prefer larger file size (correlates with scale-200 / targetsize-256)
        candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
        return candidates[0]
    if direct.exists() and ext.lower() == ".png":
        return direct
    return None


def _extract_uwp_icon(app_id: str, out_png: Path) -> bool:
    """Extract logo PNG for a Microsoft Store / UWP AUMID (FamilyName!AppId)."""
    import xml.etree.ElementTree as ET

    family_name = app_id.split("!", 1)[0].strip()
    if not family_name:
        return False
    pkg_base = family_name.rsplit("_", 1)[0]
    fam_esc = family_name.replace("'", "''")
    base_esc = pkg_base.replace("'", "''")
    ps_cmd = (
        f"$p = Get-AppxPackage | Where-Object {{ $_.PackageFamilyName -eq '{fam_esc}' -or $_.Name -eq '{base_esc}' }} | Select-Object -First 1; "
        "if ($p -and $p.InstallLocation) { Write-Output $p.InstallLocation }"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=_CREATE_NO_WINDOW,
        )
        loc_str = res.stdout.strip().splitlines()[0].strip() if res.stdout.strip() else ""
        if not loc_str:
            return False
        install_dir = Path(loc_str)
        manifest = install_dir / "AppxManifest.xml"
        if not manifest.exists():
            return False
        tree = ET.parse(manifest)
        root = tree.getroot()

        logo_rels: list[str] = []
        for elem in root.iter():
            tag = elem.tag.split("}", 1)[-1]
            if tag == "VisualElements":
                for attr in (
                    "Square150x150Logo",
                    "Square44x44Logo",
                    "Square71x71Logo",
                    "Logo",
                ):
                    val = elem.attrib.get(attr)
                    if val:
                        logo_rels.append(val)
            elif tag == "Logo" and elem.text:
                logo_rels.append(elem.text.strip())

        for rel in logo_rels:
            asset = _pick_best_uwp_asset(install_dir, rel)
            if asset and _save_image_to_png(asset, out_png):
                return True
    except Exception:
        return False
    return False


def _extract_windows_icon(app_id: str, name: Optional[str], out_png: Path) -> bool:
    """Extract an application icon on Windows into out_png."""
    if "!" in app_id:
        if _extract_uwp_icon(app_id, out_png):
            return True

    src_path, icon_idx = _resolve_windows_icon_source(app_id, name)
    if not src_path or not src_path.exists():
        return False

    suffix = src_path.suffix.lower()
    if suffix in (".png", ".ico", ".bmp", ".jpg", ".jpeg", ".webp"):
        return _save_image_to_png(src_path, out_png)

    if _extract_hicon_with_win32(src_path, icon_idx, out_png):
        return True
    return _extract_windows_icon_powershell(src_path, out_png)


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
