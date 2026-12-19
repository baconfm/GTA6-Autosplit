import base64
import io
import os
import re
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageChops

# White GONE FISHING lettering in the lower-right cinematic bar, normalized to 80 x 12.
GONE_FISHING = base64.b64decode(
    "eHjM+B8xx2cnHvx8zPgfM+dnNz/s7OzgHDNnZzc3zOzs4BgzZ2c3M8Ds/PgfM4fnPzDA7Pz4HzPH5z8w"
    "/Oz8+B4x5+c/N8zs3OAYMGZnNzfM7MzgGDNnZzcz/PzM4BgzZ2c3P/x85PgYM+dnMz94eMR4GDHGYiEe"
)
# SWAMPED, normalized to 64 x 12, with and without a stream overlay on the D.
SWAMPED = tuple(map(base64.b64decode, (
    "fMGCDBn4fHz86YcOOfx8fuzthw553HB/7G+HD3mcYGfwf48P+dx8Z/h/D4/5/Hxn"
    "PH8Pjbn4eGcMfw2MOcBgZ8x/H4w5gGBn7HcfzDmAcH/8dx/MOYB8fnwzGMwxgHx8",
    "eMGCBBD4PgD4wYIOGPx8AMzJhw44zHAAwMmHD3jMYADgTQcP+MxwAPB/Dw/4/HwA"
    "OH8NDrj4cAAcfwmMGMBgMAx/DYwYwGAzzHcPjBjAYDP8dx+MGMB8P/hiGMwYwH4+",
)))
SKIP = base64.b64decode("OHGc8H5znP7udxz/7ncc5+R2HOfwfhzneH4c/j5+HP4edxzgDncc4M53HODuc5zg/nOc4HxznOA=")
CASH = tuple(map(base64.b64decode, (
    "AAAAYAAAAGAAAABgAAAAYDw+PH8+fj5/ZnYmd2AGMGPgHzxj4D8+Y+J3H2N/ZyNjf3c3Yz5/PmM=",
    "AAAAYAAAAOAAAADgAAAAYDwcPH5+fn7//mZm98AGcOPAHnxjwH4+48ZmB+PvZifjfn5+YxAuHGM=",
    "AAAAIAAAAGAAAABgAAAAYEwUIH5+fj5/fnYmd+QGIGPAHjxjwD4+Y8J2HmN+ZiZjfn5+Y3x+PmM=",
    "AAAAQAAAAGAAAABgAAAAYD4+PH5+fn5//3dmd+YffGfgP35n4H8/Z+fnJ2d/f35nPj9+RxgwGAA=",
    "AAAAYAAAAOAAAADgAAAA4Hx+fP7+fn7//2/u/8AffOfAP37n4n8+5//vZuf+f/bnfH9+5xgwGAI=",
    "AAAAwAAAAOAAAADAABgQ6D58Pv5/fn7+72du9+AffOfgfz7n53c+5+dnJsd+f/7nPn9+xxgQGAI=",
)))
TRUCK = tuple(map(base64.b64decode, (
    "AAAAMGAAAHDgAABw97Afduf5v3bnuf9+xhGwfkYTsH5mGbP+dj+/93YPv2cQAYAA",
    "cAAAMPHwDj7/+N+///n///f5///3nf+/9x34P/cd+D93H///fx///38P3zNyD44w",
    "YAAAMPAAAHj/4J98//3f/ue9/37nP/x+5z/8fmc//H5nP/t+fz///34f/79gDwYQ",
    "IAAAMGAAADBgAAAw+9nPM/vZ3zZjGZk+Yxm4PGMZuD5jGfm2cx2fN3sf3zMaBIYh",
    "AAAAMGAAADBgAAAwcAAAMPvY3zNjmN+2YxjwPmMY8D5jGNmycx/fszMf3zMQAAIA",
    "AAAAEGAAADBgAAAw99iPM/eZnzfnGZk2ZxmYPGcZkDxnGZA+ZxmZt3cZm7dzD48T",
)))


def normalize(text):
    return re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("'", "").replace("’", ""))


def matches(text, cue):
    if cue == "Leave When Ready" and " ".join(normalize(text).split()) == "leayebwhen ready":
        return True
    return " " + " ".join(normalize(cue).split()) + " " in " " + " ".join(normalize(text).split()) + " "


# Small luminance templates from the Chapter 2 opening. Centering and
# normalizing each patch keeps the comparisons stable through the fade.
def _centered(values):
    mean = sum(values) / len(values)
    return [v - mean for v in values]


def _template(encoded):
    pattern = _centered(base64.b64decode(encoded))
    return pattern, sum(v * v for v in pattern)


_MOTEL = _template(
    "kZSTkpWKjJGSkpGRjIGQl6Skn6aoqKCdo6OUlJB/a4Z7b4KNmp+SjZaWmZaNlJaYlJecoZGTi4Vd"
    "fYVffIifj2+IlJCVlpCRkoyMioeIkJWKbVdweGB7dX+DVmWSkJF+h4+UiJOPiomLkYlWZnhlXHJR"
    "eYlcVo54doiOj5l9j4t7iXyDgVxzeXBWaExohWlXiXZykpWQjYKFen+Oc3l+foJ0fl1yX3aVemqL"
    "dW+OmIWRfYF9fI91fYKNkIWBfYB+gIh3gYmIcoiTe4uKiYV9j5WckI2JhYWDgH56e3qAhop/goqa"
    "loKTjIKHnp6ehoKFkJqVjId4eHt9goF/g4SJkKCQing="
)
_FIRE = _template(
    "Nj04OTw+PD5ESkdIWVdFQy44NDc/PTIwMzE3PTw9PTs7a3JjTEZQU0A+SEM6Nzo0O29VSUxQamdq"
    "YHxuS01XRD5wUj5FTmA9WVZWTlFZWkZAaVpMR05oYlpUYFtTXmFFPl03NEpNWENWVU9ARV9oRD1c"
    "ODRRVFozWlRcW0Jke0U/RTw+TUxDNVBWYGlHcoFFQVVYWl5YV11dWmNiSXuHSkZdW1hdXmxwaW5q"
    "b1B+iEk+SUVGUFNVUldSWFpOc3pLMEJDQ09SSEFFQkVJSlBRQg=="
)
_FIRE_MOVING = _template(
    "HDs5P0tGOzg8PDxBSkk+PSs/Q0ZKQDItLCkvMS8wMi9Jg31fU0tdXj9GVUczNDszSGtCOktQVU5V"
    "U11RP0NNPEZsVDdDSUw9RENCPEFISjpAUjswQUNPUUE/RkA6SFA3OEYnKz8/Ni49PDQpL0lcNjM7"
    "JCg8PjMnQTxJUi9OZDQvLy4xNzEpKzU2OTwuW2c1Mzg4Nz83PEI6PUJGMlxoNTI4NC81Nz1APj4+"
    "QjJcZTMiJSUmLi4pKCspLS8uPD4vJCUmKS0tKysrKS41MDI0Kg=="
)
_MAP_UPDATED = _template(
    "GRoXGRkaGhkaGxwSESElJSQkIyMjIyMkJSQkIREdJiYmHyAvNVsxMTEqKG9ICwQFBQUICDUxJCAg"
    "HxgXUSwaGhxaJxsbGxISICUlJCMjIyMkJCMlJSYiEx4mJiEoMExUNTExLC1SMgwFBAUFCAg0NCpI"
    "ExMYGYyTJRtnwjkcLjEdFSsuNygiIyMkMSUkMCYwLDEUHCQpOUWQOC48NSgzklQZBhUnFAcJMURJ"
    "jhgXFBWJyHVTvcg4aLG0ejSrrreTMSEhL5EyM5E9oJGUhyItiZOblyV+kZc7Zb6cQT6Rk4skJYmU"
    "m5YZGBkZi5iyvZm+OmBsib5OvIhKsnIWFimeMDOfQ7JNJIFnd2cgV5YjUDmNaSKUQxOQbziKZnhs"
    "NWSWGRoKEYxnWntMvzx5n5fBUrleGpiMJCw5nkFEn0qlPDNqfo1CID6QKIR2l3IqlEcemoNyfVON"
    "T0BVjhkaCQqOZRAZSMJNs42IxVK8pHi+YzdBP5VmYqhJtnJNmFllgj53mi+WPY5xKpFmLYR2NXZB"
    "YIVPgpgYGhUXZkocJ0CENWONe4NFuZmIZzQ5PUVXh3t2Rah8h2IvNGeEcWQla4B2Ty5Wgk5FboJn"
    "GRNhhnNiFhkiKSspLTExNzs3NDU0Pr9jJzM7Ozo8OzQ2NUSlPy8sLzgqGicsMiwnKi0yYEdGSQ4M"
    "BwkMITYvGBgZLjU4NTU1Nz06OD4+PzptQDU7PT46NTQ5NzU3bDEoJyYrJhsrLzAuLSwvM2ZOUEgL"
    "CQYJCx5ANhkaGg=="
)


def _similar(patch, reference, threshold):
    values = _centered(patch.tobytes())
    energy = sum(v * v for v in values)
    if energy < len(values) * 16:
        return False
    pattern, ref_energy = reference
    dot = sum(a * b for a, b in zip(values, pattern))
    return dot >= threshold * (energy * ref_energy) ** .5


def _red_background(patch):
    r, g, _ = patch.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    return r - g >= 14


def motel_sign(frame):
    # The red roof sign moves vertically across the lower-right crop.
    with Image.open(io.BytesIO(frame)) as image:
        strip = image.convert("RGB").resize((80, 76), Image.Resampling.BILINEAR)
    for y in range(57):
        sign = strip.crop((12, y, 64, y + 20))
        if _red_background(sign):
            patch = sign.convert("L").resize((26, 10), Image.Resampling.BILINEAR)
            if _similar(patch, _MOTEL, .74):
                return True
    return False


def chapter2_trigger(frame):
    # app.js stacks two crops from the same capture. Check the fire sign
    # first, including its shifted position as the camera begins moving.
    with Image.open(io.BytesIO(frame)) as image:
        if image.size != (288, 256):
            return ""
        signs = image.crop((0, 0, 288, 192)).convert("RGB").resize((72, 48), Image.Resampling.BILINEAR)
        notice = image.crop((16, 208, 248, 248)).convert("L")
    for cx, cy, ref in ((30, 8, _FIRE), (14, 14, _FIRE_MOVING), (22, 11, _FIRE)):
        for y in range(cy - 3, cy + 4):
            for x in range(cx - 4, cx + 5):
                sign = signs.crop((x, y, x + 32, y + 26))
                if _red_background(sign):
                    patch = sign.convert("L").resize((16, 13), Image.Resampling.BILINEAR)
                    if _similar(patch, ref, .72):
                        return "Fire extinguisher sign"
    if _similar(notice.resize((58, 10), Image.Resampling.BILINEAR), _MAP_UPDATED, .65):
        return "Map updated"
    return ""


def gone_fishing_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        red, green, blue = image.convert("RGB").split()
    # Ignore the colored glow and match the letter shapes without launching OCR.
    mask = ImageChops.darker(ImageChops.darker(red, green), blue).point(
        lambda n: 255 if n >= 145 else 0
    )
    return title_mask_matches(mask, 80, (GONE_FISHING,))


def swamped_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        # Luminance keeps both white and yellow letters while excluding the glow.
        mask = image.convert("L").point(lambda n: 255 if n >= 145 else 0)
    return title_mask_matches(mask, 64, SWAMPED)


def title_mask_matches(mask, columns, references):
    box = mask.getbbox()
    if not box:
        return False
    width, height = box[2] - box[0], box[3] - box[1]
    if not (.67 <= width / mask.width <= .90 and .38 <= height / mask.height <= .65):
        return False
    bits = mask.crop(box).resize((columns, 12), Image.Resampling.BILINEAR).point(
        lambda n: 255 if n >= 110 else 0
    ).convert("1").tobytes()
    for reference in references:
        overlap = sum((a & b).bit_count() for a, b in zip(bits, reference))
        union = sum((a | b).bit_count() for a, b in zip(bits, reference))
        if overlap >= .68 * union:
            return True
    return False


OBJECTIVE_COLORS = {"auto": "auto", "off": "pink", "protan": "yellow",
                    "deutan": "yellow", "tritan": "pink"}


def objective_masks(frame, *, cash=False, color="auto"):
    with Image.open(io.BytesIO(frame)) as image:
        red, green, blue = image.convert("RGB").split()
    if color != "yellow":
        yield ImageChops.multiply(
            ImageChops.subtract(red, green).point(lambda n: 255 if n > (45 if cash else 40) else 0),
            (ImageChops.subtract(blue, green) if cash else ImageChops.subtract(red, blue))
            .point(lambda n: 255 if n > (15 if cash else 20) else 0),
        )
    if color == "pink":
        return
    # The cash scene has a warm background close to the yellow highlight.
    yellow = ImageChops.multiply(
        ImageChops.subtract(green, blue).point(lambda n: 255 if n >= (100 if cash else 60) else 0),
        ImageChops.subtract(red, green).point(lambda n: 255 if n <= 75 else 0),
    )
    yellow = ImageChops.multiply(yellow, green.point(lambda n: 255 if n >= (165 if cash else 130) else 0))
    if cash:
        yellow = ImageChops.multiply(yellow, red.point(lambda n: 255 if n >= 218 else 0))
    yield yellow


def truck_objective(frame, color="auto"):
    return any(truck_mask_matches(mask) for mask in objective_masks(frame, color=color))


def truck_mask_matches(mask):
    box = mask.getbbox()
    if not box:
        return False
    width, height = box[2] - box[0], box[3] - box[1]
    if not .53 <= width / mask.width <= .76 or not .29 <= height / mask.height <= .46:
        return False
    bits = mask.crop(box).resize((32, 12), Image.Resampling.BOX).point(
        lambda n: 255 if n > 95 else 0
    ).convert("1").tobytes()
    return any(sum((a & b).bit_count() for a, b in zip(bits, ref))
               >= .72 * sum((a | b).bit_count() for a, b in zip(bits, ref))
               for ref in TRUCK)


def cash_objective(frame, color="auto"):
    return any(cash_mask_matches(mask) for mask in objective_masks(frame, cash=True, color=color))


def cash_mask_matches(mask):
    box = mask.getbbox()
    if not box:
        return False
    left, top, right, bottom = box
    if not (.63 <= left / mask.width <= .72 and .90 <= right / mask.width <= .99
            and .39 <= (bottom - top) / mask.height <= .65):
        return False
    bits = mask.crop(box).resize((32, 14), Image.Resampling.BOX).point(
        lambda value: 255 if value >= 100 else 0
    ).convert("1").tobytes()
    return any(sum((a & b).bit_count() for a, b in zip(bits, ref))
               >= .76 * sum((a | b).bit_count() for a, b in zip(bits, ref))
               for ref in CASH)


def skip_prompt(frame, *, raw=False):
    with Image.open(io.BytesIO(frame)) as image:
        if raw:
            red, green, blue = image.convert("RGB").split()
            mask = ImageChops.darker(ImageChops.darker(red, green), blue).point(
                lambda value: 255 if value >= 175 else 0
            )
        else:
            mask = ImageChops.invert(image.convert("L"))
    box = mask.getbbox()
    if not box:
        return False
    left, top, right, bottom = box
    if not (.58 <= (right - left) / mask.width <= .86
            and .40 <= (bottom - top) / mask.height <= .70
            and .40 <= (left + right) / (2 * mask.width) <= .60
            and .41 <= (top + bottom) / (2 * mask.height) <= .65):
        return False
    bits = mask.crop(box).resize((32, 14), Image.Resampling.BOX).point(
        lambda value: 255 if value >= 100 else 0
    ).convert("1").tobytes()
    overlap = sum((a & b).bit_count() for a, b in zip(bits, SKIP))
    union = sum((a | b).bit_count() for a, b in zip(bits, SKIP))
    return overlap >= .79 * union


def tesseract():
    bundled = Path(__file__).resolve().parent / "ocr" / "tesseract.exe"
    if bundled.is_file():
        return bundled
    return (shutil.which("tesseract") or
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe")


def read_prompt(frame, mode):
    executable = tesseract()
    bundled_data = Path(__file__).resolve().parent / "ocr" / "tessdata"
    data_args = ["--tessdata-dir", str(bundled_data)] if Path(executable).parent == bundled_data.parent else []
    result = subprocess.run(
        [str(executable), "stdin", "stdout", *data_args, "-l", "eng", "--psm", mode],
        input=frame, capture_output=True, timeout=4, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return result.stdout.decode("utf-8", errors="replace").strip()


def read_leave(frame):
    cue = "Leave When Ready"
    with Image.open(io.BytesIO(frame)) as image:
        red, green, blue = image.convert("RGB").split()
    mask = ImageChops.darker(ImageChops.darker(red, green), blue).point(
        lambda value: 0 if value >= 170 else 255
    )
    filtered = io.BytesIO()
    mask.save(filtered, format="PNG")
    text = read_prompt(filtered.getvalue(), "7")
    return text if matches(text, cue) else read_prompt(frame, "7")


def read_boutique(frame, cue):
    text = read_prompt(frame, "6")
    if matches(text, cue):
        return text
    with Image.open(io.BytesIO(frame)) as image:
        inset = image.crop((round(image.width * .028 / .194),
                            round(image.height * .006 / .069), image.width, image.height))
        cropped = io.BytesIO()
        inset.save(cropped, format="PNG")
    return read_prompt(cropped.getvalue(), "6")
