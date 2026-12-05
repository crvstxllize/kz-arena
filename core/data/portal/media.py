"""Local image masters and feed renditions used by the archive importer."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from django.conf import settings
from PIL import Image, ImageOps

ART = Path(__file__).resolve().parents[1] / "portal_art"
ROOT = "portal-archive"


def write_image(image, relative, **options):
    destination = Path(settings.MEDIA_ROOT) / relative
    if destination.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, suffix=destination.suffix, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        image.save(path, **options)
        path.chmod(0o644)
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)


def prepare_cover(story, cache):
    photo_id = story["photo"]
    cover = f"{ROOT}/photos/{photo_id}.png"
    preview = f"{ROOT}/photos/{photo_id}-feed.jpg"
    if all((Path(settings.MEDIA_ROOT) / name).is_file() for name in (cover, preview)):
        return cover
    original = cache / f"{photo_id}.jpg"
    if not original.exists():
        cache.mkdir(parents=True, exist_ok=True)
        url = f"https://images.pexels.com/photos/{photo_id}/pexels-photo-{photo_id}.jpeg"
        with urlopen(url, timeout=60) as response:
            payload = response.read()
        original.write_bytes(payload)
    with Image.open(original) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    width = min(3840, image.width, image.height * 16 // 9)
    crop_y = {"strandja": .28, "wells": .34, "melbourne": .36}.get(story["key"], .50)
    image = ImageOps.fit(image, (width, round(width * 9 / 16)), Image.Resampling.LANCZOS,
                         centering=(.5, crop_y))
    write_image(image, cover, compress_level=6)
    image.thumbnail((1280, 720), Image.Resampling.LANCZOS)
    write_image(image, preview, quality=87, optimize=True)
    return cover


def crest(key, source):
    path = f"{ROOT}/crests/{key}.png"
    with Image.open(source) as img:
        write_image(img.convert("RGBA"), path, optimize=True)
    return path


def portraits(sheet, indices, club):
    result = []
    with Image.open(ART / f"characters-{sheet}.jpg") as image:
        for i in indices:
            x, y = i % 4, i // 4
            box = (round(x*image.width/4)+2, round(y*image.height/3)+2,
                   round((x+1)*image.width/4)-2, round((y+1)*image.height/3)-2)
            path = f"{ROOT}/portraits/{club}-{i+1:02d}.png"
            write_image(image.crop(box), path, compress_level=6)
            result.append(path)
    return result


def fixture_badge(match):
    sides = (match.home_team, match.away_team)
    canvas = Image.new("RGBA", (300, 160))
    for i, team in enumerate(sides):
        with Image.open(team.logo.path) as source:
            emblem = source.convert("RGBA")
            box = emblem.getbbox()
            emblem = emblem.crop(box) if box else emblem
            emblem.thumbnail((146, 148), Image.Resampling.LANCZOS)
            canvas.alpha_composite(emblem, (i*150+(150-emblem.width)//2, (160-emblem.height)//2))
    write_image(canvas, f"{ROOT}/fixtures/{match.pk}.png", optimize=True)
