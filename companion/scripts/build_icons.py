#!/usr/bin/env python3
"""Generate crisp high-DPI app icons (.png, .ico, .icns) for macOS DMG and Windows EXE builds."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw


def render_app_icon(size: int = 1024) -> Image.Image:
    """Draw a high-resolution rounded squircle Stream Deck app icon."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(round(size * 0.06))
    box = [pad, pad, size - pad, size - pad]
    radius = int(round(size * 0.22))

    # Outer bezel & subtle glass rim
    draw.rounded_rectangle(
        box,
        radius=radius,
        fill=(15, 19, 28, 255),
        outline=(59, 130, 246, 210),
        width=max(2, int(round(size * 0.018))),
    )

    inner_pad = int(round(size * 0.095))
    draw.rounded_rectangle(
        [inner_pad, inner_pad, size - inner_pad, size - inner_pad],
        radius=int(round(size * 0.185)),
        fill=(19, 24, 36, 255),
        outline=(255, 255, 255, 34),
        width=max(1, int(round(size * 0.008))),
    )

    # 3x2 vibrant keycaps
    palette = [
        (10, 132, 255, 255),   # Apple Blue
        (48, 209, 88, 255),    # Emerald
        (191, 90, 242, 255),   # Violet
        (255, 159, 10, 255),   # Amber
        (56, 189, 248, 255),   # Sky
        (255, 55, 95, 255),    # Rose
    ]

    cols, rows = 3, 2
    margin_x = int(round(size * 0.165))
    margin_y = int(round(size * 0.25))
    gap = int(round(size * 0.055))
    tile_w = int(round((size - margin_x * 2 - gap * (cols - 1)) / cols))
    tile_h = int(round((size - margin_y * 2 - gap * (rows - 1)) / rows))
    tile_r = max(3, int(round(min(tile_w, tile_h) * 0.26)))

    idx = 0
    for r in range(rows):
        for c in range(cols):
            x0 = margin_x + c * (tile_w + gap)
            y0 = margin_y + r * (tile_h + gap)
            col = palette[idx]
            idx += 1
            draw.rounded_rectangle(
                [x0, y0, x0 + tile_w, y0 + tile_h],
                radius=tile_r,
                fill=col,
                outline=(255, 255, 255, 90),
                width=max(1, int(round(size * 0.006))),
            )
            # Subtle inner glyph dot/ring highlight
            cx = x0 + tile_w // 2
            cy = y0 + tile_h // 2
            dot_r = max(2, int(round(min(tile_w, tile_h) * 0.16)))
            draw.ellipse(
                [cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r],
                fill=(255, 255, 255, 210),
            )
    return img


def _render_svg_with_appkit(svg_path: Path, size: int = 1024) -> Optional[Image.Image]:
    """Rasterize an SVG file cleanly on macOS via AppKit/CoreSVG."""
    if sys.platform != "darwin" or not svg_path.exists():
        return None
    try:
        import io
        import AppKit  # type: ignore[import-not-found]
        import Foundation  # type: ignore[import-not-found]

        ns_img = AppKit.NSImage.alloc().initWithContentsOfFile_(str(svg_path))
        if ns_img is None:
            return None
        rep = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
            None,
            size,
            size,
            8,
            4,
            True,
            False,
            AppKit.NSCalibratedRGBColorSpace,
            0,
            0,
        )
        rep.setSize_(Foundation.NSMakeSize(size, size))
        AppKit.NSGraphicsContext.saveGraphicsState()
        AppKit.NSGraphicsContext.setCurrentContext_(
            AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
        )
        ns_img.drawInRect_fromRect_operation_fraction_(
            Foundation.NSMakeRect(0, 0, size, size),
            Foundation.NSZeroRect,
            AppKit.NSCompositingOperationSourceOver,
            1.0,
        )
        AppKit.NSGraphicsContext.restoreGraphicsState()
        data = rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
        return Image.open(io.BytesIO(bytes(data))).convert("RGBA")
    except Exception:
        return None


def build_all_icons(assets_dir: Optional[Path] = None) -> dict[str, Path]:
    """Generate app_icon.png, app_icon.ico, and (on macOS) app_icon.icns."""
    companion_root = Path(__file__).resolve().parents[1]
    out_dir = assets_dir or (companion_root / "assets")
    out_dir.mkdir(parents=True, exist_ok=True)

    png_path = out_dir / "app_icon.png"
    svg_path = out_dir / "tapdeck-logo.svg"
    master: Optional[Image.Image] = _render_svg_with_appkit(svg_path, 1024)

    # On Windows/Linux builds, reuse committed high-res app_icon.png if present.
    if master is None and png_path.exists():
        try:
            with Image.open(png_path) as existing:
                if min(existing.size) >= 512:
                    master = existing.convert("RGBA")
        except Exception:
            master = None

    if master is None:
        master = render_app_icon(1024)
        master.save(png_path, format="PNG")
    elif not png_path.exists():
        master.save(png_path, format="PNG")
    else:
        master.save(png_path, format="PNG")

    ico_path = out_dir / "app_icon.ico"
    master.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    outputs: dict[str, Path] = {"png": png_path, "ico": ico_path}

    icns_path = out_dir / "app_icon.icns"
    try:
        master.save(icns_path, format="ICNS")
        outputs["icns"] = icns_path
    except Exception:
        iconutil = shutil.which("iconutil")
        if sys.platform == "darwin" and iconutil:
            with tempfile.TemporaryDirectory() as tmp:
                iconset = Path(tmp) / "AppIcon.iconset"
                iconset.mkdir()
                specs = [
                    ("icon_16x16.png", 16),
                    ("icon_16x16@2x.png", 32),
                    ("icon_32x32.png", 32),
                    ("icon_32x32@2x.png", 64),
                    ("icon_128x128.png", 128),
                    ("icon_128x128@2x.png", 256),
                    ("icon_256x256.png", 256),
                    ("icon_256x256@2x.png", 512),
                    ("icon_512x512.png", 512),
                    ("icon_512x512@2x.png", 1024),
                ]
                for filename, px in specs:
                    resized = master.resize((px, px), Image.Resampling.LANCZOS)
                    resized.save(iconset / filename, format="PNG")
                subprocess.run(
                    [iconutil, "-c", "icns", str(iconset), "-o", str(icns_path)],
                    check=True,
                )
                outputs["icns"] = icns_path

    return outputs


def main() -> None:
    outputs = build_all_icons()
    for kind, p in outputs.items():
        print(f"Generated {kind}: {p}")


if __name__ == "__main__":
    main()
