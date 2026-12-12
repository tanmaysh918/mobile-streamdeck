#!/usr/bin/env python3
"""Build installable desktop packages: macOS .app + .dmg, and Windows .exe + Setup .exe."""

from __future__ import annotations

import argparse
import os
import pkgutil
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from build_icons import build_all_icons


def discover_submodules(pkg_name: str, pkg_dir: Path) -> list[str]:
    """Collect all submodules under `pkg_dir` so PyInstaller bundles dynamic plugins."""
    modules = [pkg_name]
    if not pkg_dir.exists():
        return modules
    for mod in pkgutil.iter_modules([str(pkg_dir)]):
        if not mod.name.startswith("_"):
            modules.append(f"{pkg_name}.{mod.name}")
    return modules


def patch_macos_info_plist(app_path: Path) -> None:
    """Configure Info.plist inside the built .app for native macOS permissions & Dock."""
    plist_path = app_path / "Contents" / "Info.plist"
    if not plist_path.exists():
        return
    with plist_path.open("rb") as fh:
        info = plistlib.load(fh)

    info["CFBundleDisplayName"] = "Mobile Stream Deck"
    info["CFBundleName"] = "Mobile Stream Deck"
    info["CFBundleIdentifier"] = "com.mobiledeck.companion"
    info["NSHighResolutionCapable"] = True
    info["LSUIElement"] = True
    info["NSAppleEventsUsageDescription"] = (
        "Mobile Stream Deck uses Apple Events to restore minimized apps, control media, and manage browser tabs."
    )
    info["NSLocalNetworkUsageDescription"] = (
        "Mobile Stream Deck advertises over your local Wi-Fi network so your phone can connect."
    )
    info["NSAppTransportSecurity"] = {
        "NSAllowsLocalNetworking": True,
        "NSAllowsArbitraryLoads": True,
    }

    with plist_path.open("wb") as fh:
        plistlib.dump(info, fh)


def build_macos_dmg(app_path: Path, dmg_path: Path) -> Path:
    """Package `Mobile Stream Deck.app` into a drag-and-drop macOS `.dmg` installer."""
    if not app_path.exists():
        raise FileNotFoundError(f"Expected macOS app bundle at {app_path}")
    hdiutil = shutil.which("hdiutil")
    if not hdiutil:
        raise RuntimeError("hdiutil is required to build a .dmg on macOS")

    if dmg_path.exists():
        dmg_path.unlink()

    with tempfile.TemporaryDirectory() as staging_str:
        staging = Path(staging_str)
        dest_app = staging / app_path.name
        shutil.copytree(app_path, dest_app, symlinks=True)
        (staging / "Applications").symlink_to("/Applications")

        subprocess.run(
            [
                hdiutil,
                "create",
                "-volname",
                "Mobile Stream Deck",
                "-srcfolder",
                str(staging),
                "-ov",
                "-format",
                "UDZO",
                str(dmg_path),
            ],
            check=True,
        )
    return dmg_path


def find_inno_compiler() -> str | None:
    """Locate Inno Setup compiler (ISCC.exe) on Windows."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Inno Setup 6"
        / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Inno Setup 6"
        / "ISCC.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return shutil.which("iscc") or shutil.which("ISCC.exe")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Mobile Stream Deck DMG / EXE installers")
    parser.add_argument(
        "--onefile",
        action="store_true",
        help="Build single-file portable executable instead of folder bundle (Windows/Linux)",
    )
    parser.add_argument(
        "--skip-installer",
        action="store_true",
        help="Skip .dmg / Inno Setup .exe packaging step after PyInstaller",
    )
    args = parser.parse_args()

    companion_root = Path(__file__).resolve().parents[1]
    pkg_root = companion_root / "mobile_deck"
    entry_script = companion_root / "scripts" / "pyinstaller_entry.py"
    dist_dir = companion_root / "dist"
    icons = build_all_icons(companion_root / "assets")

    app_name = "Mobile Stream Deck" if sys.platform == "darwin" else "MobileStreamDeck"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--paths",
        str(companion_root),
        "--name",
        app_name,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(companion_root / "build"),
        "--specpath",
        str(companion_root / "build"),
    ]

    if sys.platform == "darwin":
        cmd.extend(["--windowed", "--osx-bundle-identifier", "com.mobiledeck.companion"])
        if "icns" in icons:
            cmd.extend(["--icon", str(icons["icns"])])
    elif sys.platform == "win32":
        cmd.append("--noconsole")
        cmd.append("--onefile" if args.onefile else "--onedir")
        cmd.extend(["--icon", str(icons["ico"])])
    else:
        if args.onefile:
            cmd.append("--onefile")
        cmd.extend(["--icon", str(icons["png"])])

    hidden = (
        discover_submodules("mobile_deck.actions", pkg_root / "actions")
        + discover_submodules("mobile_deck.platform", pkg_root / "platform")
        + [
            "mobile_deck.native_panel",
            "uvicorn.logging",
            "uvicorn.loops.auto",
            "uvicorn.protocols.http.auto",
            "uvicorn.protocols.websockets.auto",
            "uvicorn.lifespan.on",
            "zeroconf._utils.ipaddress",
        ]
    )
    if sys.platform == "darwin":
        hidden.extend(["AppKit", "Foundation", "objc", "ApplicationServices", "Quartz"])
    elif sys.platform == "win32":
        hidden.extend(
            [
                "webview",
                "win32gui",
                "win32con",
                "win32process",
                "win32api",
                "win32ui",
                "win32com",
                "win32com.client",
                "pythoncom",
                "pywintypes",
                "pycaw",
                "comtypes",
                "psutil",
            ]
        )
        cmd.extend(["--collect-all", "webview"])

    for pkg in ("mobile_deck", "pynput", "pystray"):
        cmd.extend(["--collect-submodules", pkg])

    for mod in hidden:
        cmd.extend(["--hidden-import", mod])

    cmd.append(str(entry_script))
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, cwd=str(companion_root), check=True)

    if sys.platform == "darwin":
        app_bundle = dist_dir / "Mobile Stream Deck.app"
        patch_macos_info_plist(app_bundle)
        codesign = shutil.which("codesign")
        if codesign:
            subprocess.run([codesign, "--force", "--deep", "--sign", "-", str(app_bundle)], check=False)
        print(f"Built macOS App Bundle: {app_bundle}")
        if not args.skip_installer:
            dmg = build_macos_dmg(app_bundle, dist_dir / "Mobile-Stream-Deck-macOS.dmg")
            print(f"Built macOS DMG Installer: {dmg}")
    elif sys.platform == "win32" and not args.skip_installer and not args.onefile:
        iscc = find_inno_compiler()
        iss = companion_root / "scripts" / "windows_installer.iss"
        if iscc and iss.exists():
            subprocess.run([iscc, str(iss)], cwd=str(companion_root), check=True)
            print(f"Built Windows Setup Installer: {dist_dir / 'Mobile-Stream-Deck-Setup.exe'}")
        else:
            print(
                f"Built portable Windows app in {dist_dir / 'MobileStreamDeck'}. "
                "Install Inno Setup 6 to also compile Mobile-Stream-Deck-Setup.exe."
            )
    else:
        print(f"Build complete! Output in: {dist_dir}")


if __name__ == "__main__":
    main()
