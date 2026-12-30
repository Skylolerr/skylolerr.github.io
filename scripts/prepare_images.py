"""Build the site images from the projects' docs/images folders.

Reads the README images of both projects (read only), writes resized WebP files,
app icons, Open Graph images, the favicon PNGs and the touch icon into assets/img/.
Run it again after the project images change:

    python scripts/prepare_images.py [--efm PATH] [--dc PATH]

Crops and stills are made from the WebP files already in assets/img/. To rebuild
only those, without the project folders:

    python scripts/prepare_images.py --derived

Requires Pillow. The default paths are the sibling project folders on the
maintainer's machine.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageSequence

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "assets" / "img"
PROJECTS = ROOT.parent
FONT_DIR = Path("C:/Windows/Fonts")

# Icon boxes inside the 2400x600 banners: (left, top, size).
EFM_ICON = (134, 128, 344)
DC_ICON = (113, 124, 352)

# Crop boxes inside the built 1600 px screenshots: (left, top, right, bottom).
EFM_FLOW = (339, 280, 1261, 862)  # the diagram of the "Energy flow" card, with both groups
DC_CARD_ONE = (26, 26, 523, 543)  # the push-ups card

# Frames that show the action the alt text of each animation describes.
STILLS = (
    ("efm", "periods", (62, 68, 74)),  # 30 days selected
    ("efm", "drag", (31,)),  # the coffee machine on its way to Office, targets lit
    ("efm", "tabs", (34, 40, 46)),  # the gas tab with its gas devices
    ("efm", "groups", (138, 144, 150)),  # both groups collapsed, Basement with its sum
    ("efm", "solar-drag", (54,)),  # Balcony solar placed below Garage
    ("efm", "card-colors-editor-light", (171,)),  # all colors picked
    ("efm", "card-colors-editor-dark", (171,)),
    ("efm", "untracked-create-vertical-light", (48,)),  # Kitchen untracked created
    ("efm", "untracked-create-vertical-dark", (48,)),
    ("dc", "buttons", (25, 27, 32)),  # +5 reached today's goal, with Undo in the message
    ("dc", "input", (26,)),  # the input with 32 typed
    ("dc", "catch-up", (38, 42, 46)),  # Deficit made up
)
DC_START = (0, 9, 47)  # the card before anything is tapped: 15 of 20, like the ring around it


def webp(src: Path, dst: Path, width: int | None = None, quality: int = 82) -> None:
    im = Image.open(src).convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.Resampling.LANCZOS)
    im.save(dst, "WEBP", quality=quality, method=6)
    print(f"{dst.relative_to(ROOT)}  {im.size}  {dst.stat().st_size // 1024} KB")


def animated_webp(src: Path, dst: Path) -> None:
    im = Image.open(src)
    frames, durations = [], []
    for frame in ImageSequence.Iterator(im):
        frames.append(frame.convert("RGBA"))
        durations.append(frame.info.get("duration", 100))
    frames[0].save(
        dst,
        "WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        lossless=True,  # smaller than lossy for these flat UI recordings
        method=6,
    )
    print(f"{dst.relative_to(ROOT)}  {im.size}  {len(frames)} frames  {dst.stat().st_size // 1024} KB")


def crop_webp(src: Path, dst: Path, box: tuple[int, int, int, int]) -> None:
    im = Image.open(src).convert("RGB").crop(box)
    im.save(dst, "WEBP", quality=88, method=6)
    print(f"{dst.relative_to(ROOT)}  {im.size}  {dst.stat().st_size // 1024} KB")


def still_webp(src: Path, dst: Path, frames: tuple[int, ...]) -> None:
    """A still of an animation, for reduced motion and for the pause control.

    Three frames of one state are merged per pixel (the median), which removes the
    mouse cursor because it is somewhere else in each of them.
    """
    anim = Image.open(src)
    shots = []
    for number in frames:
        anim.seek(number)
        shots.append(anim.convert("RGB"))
    im = shots[0]
    if len(shots) == 3:
        a, b, c = shots
        im = ImageChops.lighter(ImageChops.darker(a, b), ImageChops.darker(ImageChops.lighter(a, b), c))
    im.save(dst, "WEBP", quality=88, method=6)
    print(f"{dst.relative_to(ROOT)}  {im.size}  {dst.stat().st_size // 1024} KB")


def derived() -> None:
    """Crops and stills, made from the files already in assets/img/."""
    for theme in ("light", "dark"):
        crop_webp(IMG / "efm" / f"groups-{theme}.webp", IMG / "efm" / f"flow-{theme}.webp", EFM_FLOW)
        crop_webp(IMG / "dc" / f"hero-{theme}.webp", IMG / "dc" / f"card-one-{theme}.webp", DC_CARD_ONE)
    for folder, name, frames in STILLS:
        still_webp(IMG / folder / f"{name}.webp", IMG / folder / f"{name}-still.webp", frames)
    still_webp(IMG / "dc" / "buttons.webp", IMG / "dc" / "buttons-start.webp", DC_START)


def rounded(im: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def icon(banner: Path, box: tuple[int, int, int], size: int = 256) -> Image.Image:
    left, top, side = box
    im = Image.open(banner).convert("RGB").crop((left, top, left + side, top + side))
    im = im.resize((size * 2, size * 2), Image.Resampling.LANCZOS)
    return rounded(im, round(size * 2 * 0.22)).resize((size, size), Image.Resampling.LANCZOS)


def font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


def og_project(banner: Path, dst: Path, bg: tuple[int, int, int]) -> None:
    """1200x630: the light banner centred on its own background colour."""
    canvas = Image.new("RGB", (1200, 630), bg)
    band = Image.open(banner).convert("RGB").resize((1200, 300), Image.Resampling.LANCZOS)
    canvas.paste(band, (0, 150))
    canvas.save(dst, "PNG", optimize=True)
    print(f"{dst.relative_to(ROOT)}  {dst.stat().st_size // 1024} KB")


def og_home(logo: Path, icons: list[Image.Image], dst: Path) -> None:
    """The logo, the name and the project icons."""
    canvas = Image.new("RGB", (1200, 630), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    mark = Image.open(logo).convert("RGB").resize((560, 560), Image.Resampling.LANCZOS)
    mark = rounded(mark, 123).resize((280, 280), Image.Resampling.LANCZOS)
    canvas.paste(mark, (90, 175), mark)
    draw.text((430, 170), "Skylolerr", font=font(True, 104), fill=(13, 27, 42))
    draw.text((434, 315), "Home Assistant integrations,", font=font(False, 40), fill=(70, 84, 102))
    draw.text((434, 365), "from the Marketplace or with HACS", font=font(False, 40), fill=(70, 84, 102))
    for i, ic in enumerate(icons):
        tile = ic.resize((72, 72), Image.Resampling.LANCZOS)
        canvas.paste(tile, (434 + i * 88, 443), tile)
    canvas.save(dst, "PNG", optimize=True)
    print(f"{dst.relative_to(ROOT)}  {dst.stat().st_size // 1024} KB")


def site_icons(logo: Path) -> None:
    """Touch icon and favicon.ico from the 1024 px render of the logo.

    favicon.svg is the logo SVG with rounded corners; Pillow cannot render SVG, so
    the raster sizes come from the PNG export of the same design.
    """
    im = Image.open(logo).convert("RGB")
    touch = im.resize((180, 180), Image.Resampling.LANCZOS)  # iOS rounds it itself
    touch.save(ROOT / "apple-touch-icon.png", "PNG", optimize=True)
    rounded(im, round(im.width * 0.22)).resize((48, 48), Image.Resampling.LANCZOS).save(
        ROOT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)]
    )
    print("apple-touch-icon.png, favicon.ico")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--efm", type=Path, default=PROJECTS / "HA Energy Hierarchy" / "docs" / "images")
    parser.add_argument("--dc", type=Path, default=PROJECTS / "Hacs integrationen" / "docs" / "images")
    # Screenshots made for the site that are not in the README (local only, on the maintainer's machine)
    parser.add_argument("--efm-site", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-090")
    parser.add_argument("--efm-sources", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-092")
    parser.add_argument("--efm-0100", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-0100")
    parser.add_argument("--efm-0110", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-0110")
    parser.add_argument("--efm-0120", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-0120")
    parser.add_argument("--efm-0130", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-0130")
    parser.add_argument("--efm-0140", type=Path, default=PROJECTS / "HA Energy Hierarchy" / ".superpowers" / "website-0140")
    parser.add_argument("--derived", action="store_true", help="only rebuild the crops and stills")
    args = parser.parse_args()
    if args.derived:
        derived()
        return
    efm, dc = args.efm, args.dc
    (IMG / "efm").mkdir(parents=True, exist_ok=True)
    (IMG / "dc").mkdir(parents=True, exist_ok=True)

    # Energy Flow Mapper
    for name in ("banner-light", "banner-dark"):
        webp(efm / f"{name}.png", IMG / "efm" / f"{name}.webp", 1200)
    for src, name in (
        (args.efm_site / "groups-light.png", "groups-light"),
        (args.efm_site / "groups-dark.png", "groups-dark"),
        (efm / "card-groups.png", "card-groups"),
    ):
        webp(src, IMG / "efm" / f"{name}.webp", 1600)
        webp(src, IMG / "efm" / f"{name}-800.webp", 800)
    for name in ("period", "save", "backups", "water-dark", "sum-meter"):
        webp(efm / f"{name}.png", IMG / "efm" / f"{name}.webp", 1200)
    for name in ("phone-light", "phone-dark"):
        webp(efm / f"{name}.png", IMG / "efm" / f"{name}.webp", 412)
    webp(args.efm_site / "phone-groups-dark.png", IMG / "efm" / "phone-groups.webp", 412)
    for theme in ("light", "dark"):
        webp(args.efm_sources / f"sources-{theme}.png", IMG / "efm" / f"sources-{theme}.webp", 1200)
        for name in ("mark-helpers", "fold"):
            webp(args.efm_0100 / f"{name}-{theme}.png", IMG / "efm" / f"{name}-{theme}.webp", 1200)
    webp(args.efm_sources / "phone-sources-dark.png", IMG / "efm" / "phone-sources.webp", 412)
    for theme in ("light", "dark"):
        webp(args.efm_0110 / f"solar-placed-{theme}.png", IMG / "efm" / f"solar-placed-{theme}.webp", 1600)
        webp(args.efm_0110 / f"solar-placed-{theme}.png", IMG / "efm" / f"solar-placed-{theme}-800.webp", 800)
    for name in ("solar-free-dark", "solar-dialog-dark", "hint-dark"):
        webp(args.efm_0110 / f"{name}.png", IMG / "efm" / f"{name.removesuffix('-dark')}.webp", 1200)
    animated_webp(args.efm_0110 / "solar-drag.gif", IMG / "efm" / "solar-drag.webp")
    for name in ("periods", "drag"):
        animated_webp(efm / f"{name}.gif", IMG / "efm" / f"{name}.webp")
    animated_webp(args.efm_0120 / "tabs.gif", IMG / "efm" / "tabs.webp")  # 0.12.0: with the gas devices
    for theme in ("light", "dark"):
        webp(args.efm_0120 / f"gas-devices-{theme}.png", IMG / "efm" / f"gas-devices-{theme}.webp", 1200)
        webp(args.efm_0120 / f"battery-directions-crop-{theme}.png", IMG / "efm" / f"battery-directions-{theme}.webp", 1200)
    webp(args.efm_0120 / "solar-home-dark.png", IMG / "efm" / "solar-home.webp", 1200)
    for theme in ("light", "dark"):
        for name in ("card-default", "card-colors"):
            webp(args.efm_0130 / f"{name}-{theme}.png", IMG / "efm" / f"{name}-{theme}.webp", 1200)
        animated_webp(args.efm_0130 / f"card-colors-editor-{theme}.gif", IMG / "efm" / f"card-colors-editor-{theme}.webp")
        # 0.14.0: the vertical view (the overview replaces the old vertical.webp)
        for name in ("overview-vertical", "untracked-before-vertical", "untracked-device-vertical", "untracked-dialog-vertical"):
            webp(args.efm_0140 / f"{name}-{theme}.png", IMG / "efm" / f"{name}-{theme}.webp", 1200)
        animated_webp(args.efm_0140 / f"untracked-create-vertical-{theme}.gif", IMG / "efm" / f"untracked-create-vertical-{theme}.webp")
    animated_webp(efm / "groups.gif", IMG / "efm" / "groups.webp")  # full size: scaling blurs the text and makes the file bigger

    # Daily Challenge
    for name in ("banner-light", "banner-dark"):
        webp(dc / f"{name}.png", IMG / "dc" / f"{name}.webp", 1200)
    for name in ("hero-light", "hero-dark"):
        webp(dc / f"{name}.png", IMG / "dc" / f"{name}.webp", 1600)
        webp(dc / f"{name}.png", IMG / "dc" / f"{name}-800.webp", 800)
    webp(dc / "card-finished.png", IMG / "dc" / "card-finished.webp", 376)
    for name in ("buttons", "input", "catch-up"):
        animated_webp(dc / f"{name}.gif", IMG / "dc" / f"{name}.webp")

    # App icons (the light banner for both themes of the Energy Flow Mapper tile;
    # Daily Challenge has a light and a dark tile)
    efm_icon = icon(efm / "banner-light.png", EFM_ICON)
    efm_icon.save(IMG / "efm" / "icon.png", optimize=True)
    dc_light = icon(dc / "banner-light.png", DC_ICON)
    dc_light.save(IMG / "dc" / "icon-light.png", optimize=True)
    icon(dc / "banner-dark.png", DC_ICON).save(IMG / "dc" / "icon-dark.png", optimize=True)

    # Open Graph images
    og_project(efm / "banner-light.png", IMG / "og-energy-flow-mapper.png", (238, 245, 250))
    og_project(dc / "banner-light.png", IMG / "og-daily-challenge.png", (253, 241, 233))
    logo = ROOT / "assets" / "logo" / "skylolerr-logo-1024.png"
    og_home(logo, [efm_icon, dc_light], IMG / "og-home.png")
    site_icons(logo)

    derived()


if __name__ == "__main__":
    main()
