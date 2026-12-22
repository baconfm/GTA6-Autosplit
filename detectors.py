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


def allowed_misreads(cue):
    # Short cues must be exact. A long cue can absorb up to three wrong letters.
    size = len(cue)
    return 0 if size < 11 else 1 if size < 16 else 2 if size < 28 else 3


def matches(text, cue, *, whole=False):
    """Find the cue in OCR text, starting and ending on a word boundary, despite a few misread letters."""
    text, cue = (" ".join(normalize(value).split()) for value in (text, cue))
    if not cue:
        return False
    if (text == cue) if whole else f" {cue} " in f" {text} ":
        return True
    limit = allowed_misreads(cue)
    if not limit:
        return False
    # Edit distance where a match may begin at any word (or only at the start for whole text).
    worst = len(cue) + 1
    row = [0 if not at or (not whole and text[at - 1] == " ") else worst for at in range(len(text) + 1)]
    for count, letter in enumerate(cue, 1):
        previous, row = row, [row[0] + 1]
        for at, other in enumerate(text, 1):
            row.append(min(previous[at - 1] + (letter != other), previous[at] + 1, row[at - 1] + 1))
    ends = [len(text)] if whole else [at for at in range(1, len(text) + 1) if at == len(text) or text[at] == " "]
    return any(row[at] <= limit for at in ends)


# Small luminance templates from the Chapter 2 opening. Centering and
# normalizing each patch keeps the comparisons stable through the fade.
def _centered(values):
    mean = sum(values) / len(values)
    return [v - mean for v in values]


def _template(encoded):
    pattern = _centered(base64.b64decode(encoded))
    return pattern, sum(v * v for v in pattern)


_GIRLS_TRIP = _template(
    "Q1JLMxMJCwoKDg8SJzEvJB0oPz4+RUVFSUtHREZGRUZERkpLTExMTExLSks/S0ItDwoMCQcQFBcm"
    "LS8qIio/QEFFRUVHSEpJSUpKSEZHSElJS0xMSkpLSj9HPSoXIR4PEBgVJC8vLCsiKTtAPzw7O0Y/"
    "P0NAOEREQEE+PDxBQUVJSUtKQEY6JlGFeytDWyp9hmguZjskT4d7N18/RTpojGozf4NmNGlGUYd/"
    "T0hJSUlAQjEheFlqN1JuModhhTN4RiNkfWc3WDxFPEaNRzqHXoM3eU5ce29qQ0lIST84JB59XGIz"
    "VXE1lY58MHhJLUuKazQ3O0ZGRoZEQ5GLfzd6TVuThVRBSEhJNikeHHxdhkpVcjaMfG4veEwwNU+J"
    "SUFGSEdGhUNDiHZxN3tOXHo+PklKSUklHBkVZn+GOE9rNIJPeTJ8fUNaf4ZDQkdJSESBQ0J8SXs2"
    "dktYbEBKS0tJSBsYFBIdPTEUIy0eOyY7ITxKNTJKRTxGR0hHOUM5OEEtRSg7NDY7QEpMTEpJGxkW"
    "EwsKCw4UFxwhKSgrLzA1OTk/RkhGRkhFRElJRkhJSEREREVJTE5NSkkdGxgXDAcIDBASEhUbISks"
    "LDE4PEFHSklISEhISEhISUtLR0VISEhLTk1KSw=="
)


# The title flashes white before settling to pink. Keep both appearances.
_GIRLS_TRIP_VARIANTS = (
    _GIRLS_TRIP,
    _template(
        "RUVJTEpNTk1MTU1NSExMSkRHS01OTUpGQ0dLTlBQUFBOTEtMTk9OSUZDQkJISUxMTEtOUUxMT01L"
        "TlBJRkxNSktOR0ZHR0dLT1FRUFFRTE1OTU1PTUhDP0xOTEtRcmlLV19HcnVbR2BNTk5tZkJcQ0xH"
        "Y3VrRHB1XkpkVFl3bE1PTUhET01MTIKIll5yhlKfipdMjGRQcI+MToFST0tvonhNmYmVUI5udpiQ"
        "ek5PS0hMSU5QjmpnVXSHVp59nFKOZ1RxlmpIWUlQUFOWWVeYe5hVkHB4kYeBT1BMSUdHT1GPfJht"
        "dYdVoZuLT41oVlJ+m1dTUE9QVJVYV5ybjVORb3eegFpRTkpIQ0hRUIt1kWtzh1OacY9MjG1KY22S"
        "YlRRT09Qk1NUk3CPUI9sdYJMVFFMSEdGSk9RYIyFUWRzSYFUgkN2i15Yi4JNUk9OTkp6SU59Un5I"
        "d1thbUtSTkpHR0xMT1NPTU1RSklISEhMR0hKSElJSU1PTU5NRkFHSkdGSUVGRkVETE5MSkdIT05R"
        "UlRVUk9QUU1LTVFPUFFPTEtPTUpMTU5OTUxNTk1NTk5OTU1OTUtKSUhRUFBRUVFOTU5NSEZJTElL"
        "TkxIREpLRkpMTk9MR0lKSkhISUpKSUtLS0tKSQ=="
    ),
    _template(
        "Pj08Ozo7PTw9PTw6Ojs9PD08PDs6Ojo6Ojo5OTg2NTMvNjY1ODc2NTcnFhg9PDs7ODQ2Ozc2NzM0"
        "Nzo0Nzw6NTU3MzY6ODQ0MzIxLyw0MTExMDM1NyQWGTw7Ojc0TUcuMz4lSk87Kz0wOTJLRic9Ljkw"
        "QVFGHEZNOCk/Ly9QSjI0IRYZPDo5MFVXZDZCXCluW2koXT01RWFdKlQ3OTBBc0kgaFhnK15AQGph"
        "Ui4eFhk5OTkvXjcyJ0FcKW1QbCldPDNDZ0AkMS86OTFlMixmTWgrX0BBZlpWLBkWGTY2Ni5eR2Q/"
        "QV0pcWxcJl48MiZMajI1Nzs7M2QzLmtrXCZeQEFxUjUuGBYZNjU1L1xMYz1CXSlqR2EmXkcnNkJj"
        "OjY3OToyZDMvY0FeKV9BQFoqMysWGBo1NTQxO15YKjdIJFEsUB9JXjoyWlYvNzY4OjBOLSxMJ0wl"
        "SjU1RS00JxUYGzU1NTUvKisyKiorKSkpJigpKi4sLTU4Nzc4MisvMCoqKiYpKysqMjQnFRgbNDM0"
        "MzQ0NTU1NTU1NTY2NjU1NTY2Nzc3Nzc4OTk4OTg5NjU3NzU2NiQWGR0yMjMzMjQzNDMzNDU2NjU1"
        "NDU1NjY3Nzc2Nzg5OTc3ODg2NTc2NjU1HhYaHg=="
    ),
)


def girls_trip_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        gray = image.convert("L")
    title = gray.resize((44, 11), Image.Resampling.BILINEAR)
    if any(_similar(title, ref, .74) for ref in _GIRLS_TRIP_VARIANTS):
        return True
    # Allow capture offsets without relaxing the reference score.
    if title.getextrema()[1] - title.getextrema()[0] < 20:
        return False
    padded = Image.new("L", (gray.width + 12, gray.height + 12))
    padded.paste(gray, (6, 6))
    for dy in (0, -2, 2, -4, 4, -1, 1, -3, 3):
        for dx in (0, -2, 2, -4, 4, -1, 1, -3, 3):
            if not (dx or dy):
                continue
            left, top = 6 + dx, 6 + dy
            patch = padded.resize((44, 11), Image.Resampling.BILINEAR,
                                  box=(left, top, left + gray.width, top + gray.height))
            if _similar(patch, _GIRLS_TRIP, .74):
                return True
    return False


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


_SCOOTER_BROS = _template(
    "bW1ubm5tbGpqampqampra2trbG1tbW1sa2xtbm5ub3BwcG9ub3BxcG9ubm5ubWxsbGxtbGxtbW5v"
    "bWtkbWxiamtqampqampra2trbG1tbWtoa2xtbm5ub3BwcHBwbWZjYmRrbW5ubWxsbGxtbGxtbW5v"
    "bHCxxcuiaGpnZ2lramhpamtqaWpra3+SZGxtbGxubm1tcHBwfMvFyLdzbGtra2tpaWtsamlpbG5v"
    "aonPXXC9eGmMlHxmbY6QcGRsjJFyZ7LJh2d7mI5qeYeOhXFxfdJqcdqGf4SRc2uOknRlc5GSdGpv"
    "a3ratI9uWqbHr8Zsu7yzxmG2wrDKdL7WpW7NncGYjt6xjnFyfdqio89srdStcbLBsMttwaqirm1u"
    "bWF4o8TSaM2FYGtx02lh0obTd1rNgJG2W4LgpLyzisBgbHNxfd2trNB1rKpbbNV7WNCBuseqgWhv"
    "bImxXlrSfsaJY5h50nNo1YHSfV3QgJTAYH/VeYmCjrplcHNwfdFdWMiXrKhjcNSAXdR+gYar1G9v"
    "a3TFyMHBapTLwr1oqMzIs2KhycC4bX/VvG2+w86TkLhqcXJvfdfHxcx0qaVnaaDJxrpmsry0tmpt"
    "bWttfH1sa2t7gmxrZnt9aGtoen5tbmh0emlugXxpcXZscHJxc315dm1pcW9sb2d2fmhpaXt+amxv"
    "b29vbm5wb29ubGptbGlqb29sa21ubm9qbXBubXBubG5tcHNycnFwcXBvcG5vcG9sbG1sbGxsbW5w"
)
_INSTALLED = _template(
    "c3JvcHFxcG9vb3Bwb3BvbnBvbG5tbWxsbXBycnBxcXFwcHFyc290b3BwcG9vb3BwcHBvb3FwbW5s"
    "c2tybm9xcnFycnFvcm5ycX+laG9sa25ua2hub3iJbG9taGpmoHOjb25ubW9wb2lnrXFxcIKtbo6W"
    "nXVtjJiIa6a8hmiPnYtipXGlaXGVmndseJiPu25xcYKtesaIop+BrmqfdJ+zeX6jb7JzpHGmZaWI"
    "e6tms4qLyG5ycoOreqtnhKRqs6GJaYKna2uJlMV8o3CmY8GemrhyrWpptG1xdIatfKtqhqhyeXK2"
    "gIOlZougZLB8o3GoY7FnY35otGlnu25ydomsf6ZuiKR9s5mzeny6kYOulcCAnnema5eqpKdpnqak"
    "wHFzeXh9d313eXlye4R5dXR1d3J8e3RzdnB4cXF/gHJzcXt1dHFzenp7e3p6eXh4d3d3d3d3d3h2"
    "dnd4dnNzdHR2dXV1dXR0dHR0"
)


_CRAWLER = _template(
    "LiUgVpKJeSIpKUR6JC4qa10qLSskH45jKzNYM5AujCSOU1hlaFZjcSptXViPMR0lLjAof0o5hzUs"
    "NoYzLC8qZmMqLiopH4IvLCxtcKUpdm1zf4owaViLgXJ9cVhjICUlLzErjzAkhj43hT0fJSwqOowx"
    "JjGIKYEsJGVeI5QuRKUscJIaaVh4VxxFOlViHyMmKSkjUn58bB6Fl398LigpJE6AfYBNHW8oJkWE"
    "dI0qJVYgNEshXk0zf32ENkxVIiQlKywsJyYqJCQrLS0sIisrKyYmLycnKCckLCYsKiglKSEqJiQp"
    "KScpJjAoKSUjKCwtNDg2OTs5Ojc3ODQyMzMyNDQ0MzIyMjIxMjEyMjIyMzIxMTIxMjExMTExMC8t"
    "Li4s"
)
_TO_MOSES = _template(
    "IiQnKCgnJiYkJCQfGhoYHB4dGRkbHx4WDQ0SJDA5Ozk7OTQ2NSgnHB0qIiYlJCUhJBgaFxonGhgb"
    "HCAfFQ0MEiUwOT48Ozk0NzYlJSYndj8jJyYmKIImGRdDcxkXGRoeHhQOCxMlKzE7PjQwLzk3JSMk"
    "Iyd5PiInJyiniB00pYMVRX11MxdPeFcUMnB/UipEeWwzNx9FYWFfcqc3JCcolG96h3F/Moo0Room"
    "iy9fIohJMYwwgENWPjIgO1BQTGyXLiYoKZQmbE1NgFliHBuHKWuEaCuidHKORVOHdTI5JSYpJj19"
    "MCcpKSmUJxkZUYBGexwojSs4IHtOjzIlVSE6I2JgNiUoJSpzLicqKSomfiQeHEhuGWqCg08dc3h7"
    "JE9/f3clZnp8QTktKyIhJSgqKioqIyEZHB0dHx8ZJyQbHBkfFBYpLzMwNTU3NDU9LywqLCsqKyoq"
    "KiohHhweIB8jGyIjHR4ZDQ0YMD08PThDRUQ+PQ=="
)


def daily_driver_finish(frame):
    with Image.open(io.BytesIO(frame)) as image:
        notice = image.convert("L").resize((85, 10), Image.Resampling.BILINEAR)
    return (_similar(notice.crop((48, 0, 85, 10)), _TO_MOSES, .70)
            and _similar(notice.crop((0, 4, 48, 10)), _CRAWLER, .60))


def scooter_bros_installed(frame):
    with Image.open(io.BytesIO(frame)) as image:
        notice = image.convert("L").resize((57, 22), Image.Resampling.BILINEAR)
    return (_similar(notice.crop((0, 0, 57, 10)), _SCOOTER_BROS, .65)
            and _similar(notice.crop((0, 12, 36, 22)), _INSTALLED, .60))


def chapter2_trigger(frame):
    with Image.open(io.BytesIO(frame)) as image:
        notice = image.convert("L").resize((58, 10), Image.Resampling.BILINEAR)
    return "Map updated" if _similar(notice, _MAP_UPDATED, .65) else ""


def gone_fishing_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        red, green, blue = image.convert("RGB").split()
    # Ignore the colored glow and match the letter shapes without launching OCR.
    mask = ImageChops.darker(ImageChops.darker(red, green), blue).point(
        lambda n: 255 if n >= 145 else 0
    )
    return title_mask_matches(mask, 80, (GONE_FISHING,))


_MOSES = base64.b64decode(
    "wYPg8Pw+44/x+P5/447z/PB3/45z3OBz/45x4Px4/45x8Px+/45w+Pw/4Y5wPOAP4Y5zvOB34Y7z/PB34Y/x+Px/4YPg8Pw+"
)


_SLAM_DUNK = base64.b64decode(
    "HAAAAAAAAAAADH44HBzAP85zjH5+OD4/4D/e89z+fng+P+A///P+/n54Pz/gP/9z/v5+eD8/4D//c/7+"
    "f3h/P+A//3P+/n98fz/gP//z/v//fH888D/f8/7//z5/POA/z/P+/34//xzgP4fznP8AAAAYAA4AAAAA"
)


_BREAKFAST_RUN = base64.b64decode(
    "fHx8IADwAfPA/AYC/v78cPn44/fA/u7n/v748Pnw4/fA/v7///748Pnx4/PA/v7///74+Pnx8+PA"
    "/v///v78+Pnx8+PA/v///v74+Pnx8fPA/v////7w/Pnj8/PA/v////74/f3j+/PB/v7//v7//f3j"
    "+/PA/v7//P7///3D++HA7n5nOGAADAAAAAAAAAAA"
)


def pink_title(frame, reference):
    with Image.open(io.BytesIO(frame)) as image:
        red, green, _ = image.convert("RGB").split()
    mask = ImageChops.subtract(red, green).point(lambda n: 255 if n > 45 else 0)
    return title_mask_matches(mask, len(reference) * 8 // 12, (reference,))


def slam_dunk_title(frame):
    return pink_title(frame, _SLAM_DUNK)


_AFTERNOON_SMALL = base64.b64decode("8ACBgf7wAAAAAAAAAAAA8eHHg///4AEAAIAAAAHG8fHvg+//4AOAAIAAABnO8fvvi+//9wOAGIAAMf3e8f/ni+f/97OAOMCAMfyf8f/ng+H/57PAOMHAc/wO+//vg+H/5/PAOMPAd/wG+/vPg+n/9/eAON/Ac/yA++OPj+3+Z/eAGE/AMfiAcAGHjczwAPOAAAAAAAAAYAEDDYxwAHEAAAAAAAAAQAAAAABgAAAAAAAAAAAA")

_AFTERNOON_DELIGHT = base64.b64decode(
    "GAAAYOc4AAAAAAAAAAAAOBgwYHe/uACAAAAAAADEPHhx4HP/+AjADMAAGB3uPPzz4vP/+YjADMBgGN3vPP/z4/P/+8jgDuBgGfzPPD/w4vH/+8zgDmDgHfwPHv7z4PB/+93ADmDgHfwAnP7z4vJ/+/3ADGfgPfzAHPzz5vM/2/3ADGfgHdzgHGBx4nM/Ef3ADCLgGJjAHAAgQmMYABiAAAAAAAAACAAAAgAAAAAAAAAAAAAA"
)


def afternoon_delight_title(frame):
    # Reject warm highlights behind the pink letters.
    with Image.open(io.BytesIO(frame)) as image:
        r, g, b = image.convert("RGB").split()
    pink = ImageChops.darker(ImageChops.subtract(r, g), ImageChops.subtract(b, g))
    return title_mask_matches(pink.point(lambda n: 255 if n > 26 else 0), 120, (_AFTERNOON_DELIGHT, _AFTERNOON_SMALL))


def breakfast_run_title(frame):
    return pink_title(frame, _BREAKFAST_RUN)


_CHECKING_OUT = base64.b64decode(
    "eGc/HxzEIw8APDM//Gc/H53Ocx+A/nM/7mc8O5+OcxvA7nMezmc4O5+OexmA7nMOxH8+OR+OfzgA7nMOwH8/OB+OfzuA7nMOwH8+OB+OfzvA7nMOxHc4OR+OfzvA5nMOzGc4O52OdxnA7nMO7Gc8O53OdxvA7jcOfGc/Hx3Ocx+A/j8OeGc/HxzEIQ8APB4M"
)


_WELCOME_VICE_CITY = (
    base64.b64decode("wz4wPD4gh4D48AzMPDwDwz8jwz4wfj4wj4D4+AzOfjwH4z8z2zgwbnc5jgBx3AzOfjAHcx422zAwZnM/jABhnAzOZjAGcwweXz4wZGM/jwBhnA+OYDwGIwwefz4wYGM/j4BhnA+OYDwGAwwefzAwYGM3jgBhnAeOYDAGAwwMfzAwZGcwjABhnAeOYDAGIwwMfzAwZncwjABhnAeOZjAGcwwMdjgwbnYwjgBh3AeOfjAHcwwMdj48fD4wj4Bg+AOOfjwD4wwMZj48OBwwh4Ag8AMMPDwBwwwM"),
    base64.b64decode("ABgAOBgAAwBwcAAADBwAwA8AgjwgfDwwhwBw+AxGHhwB4Q8RgjwgfD44hwBw+AzOPhwB8Q8bvjAgxCc9hgBgjAfOchgBMQcf/jggwCc/hgAgjAfOcBgDAQYP/jxgwCc/hwAgjAfOcBwDAQYO/jxgwCc/hwAgjAfOcBwDAQcO/jAgwCcxhgAgjAeOcBgDAQcO/jAgxCcwhAAgjAeOchABMQYO/Dgw/D8whgAg/AOOfhgB8QQO/Dw4/D4whwAg/AOGfhwB8QQGRDw8fDwghwAg+AOCPhwB8QQC"),
)


def welcome_vice_city_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        mask = image.convert("L").point(lambda n: 255 if n >= 145 else 0)
    return title_mask_matches(mask, 144, _WELCOME_VICE_CITY)


def checking_out_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        mask = image.convert("L").point(lambda n: 255 if n >= 145 else 0)
    return title_mask_matches(mask, 96, (_CHECKING_OUT,))


def moses_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        mask = image.convert("L").point(lambda n: 255 if n >= 145 else 0)
    return title_mask_matches(mask, 48, (_MOSES,))


def swamped_title(frame):
    with Image.open(io.BytesIO(frame)) as image:
        # Luminance keeps both white and yellow letters while excluding the glow.
        mask = image.convert("L").point(lambda n: 255 if n >= 145 else 0)
    return title_mask_matches(mask, 64, SWAMPED)


_COFFEE_ROWS = (
    (0, 2, base64.b64decode("89jx5vBmM/v7+PPm8Gcz+/v68/b4ZzOf23vz99B3M4/7f/P/wHczzvt/s//w9zPO+2+z//j3M87bb7P/+PczDttvs//Y9zMO+++/9vj/s877zb/28P+/7vHNveZwn7/E")),
    (31, 47, base64.b64decode("/DOMjB83Hn78c6zMHzc/fv5zvMwbNzd37nn87Bs3d3f+efz8HD93f/55/PwfP3d//Hn8/A8/d37w+fz8Bzd3eOD5/NwbN3dw4P3czD83P3Dh/dzMHzc/cGCMyMQfMx4w")),
    (42, 92, base64.b64decode("AAAAADgAAADDud/AfnHu/ue53+D+ce7+/7nc4O5x7vb/udzg5nHu/v+53ODgce7+/7nc4OBx7v7Dudzg4HHu98O53uDmce73w7/f4O55/v/Dn5/Afn78/sOPH4A8fHx8")),
)


def coffee_choices(frame):
    # Compare only the three labels. Allow one row to be obscured or highlighted.
    with Image.open(io.BytesIO(frame)) as image:
        menu = image.convert("L").resize((140, 126), Image.Resampling.BILINEAR)
    hits = 0
    for x, y, reference in _COFFEE_ROWS:
        row = menu.crop((x, y, 140, y + 32))
        mask = row.point(lambda n: 255 if n > 45 else 0)
        hits += title_mask_matches(mask, 64, (reference,), max_width=.98)
    return hits >= 2


def without_specks(mask):
    """Drop marks that touch the crop edge or are much shorter than the lettering."""
    width, height = mask.size
    pixels = bytearray(mask.tobytes())
    parts = []
    for first in range(len(pixels)):
        if not pixels[first]:
            continue
        pixels[first] = 0
        part, stack = [], [first]
        while stack:
            at = stack.pop()
            part.append(at)
            x, y = at % width, at // width
            for ny in range(max(0, y - 1), min(height, y + 2)):
                for nx in range(max(0, x - 1), min(width, x + 2)):
                    near = ny * width + nx
                    if pixels[near]:
                        pixels[near] = 0
                        stack.append(near)
        xs, ys = [at % width for at in part], [at // width for at in part]
        if min(xs) and min(ys) and max(xs) < width - 1 and max(ys) < height - 1:
            parts.append((max(ys) - min(ys) + 1, part))
    if parts:
        tallest = max(size for size, _ in parts)
        for size, part in parts:
            if size >= .4 * tallest:
                for at in part:
                    pixels[at] = 255
    return Image.frombytes("L", mask.size, bytes(pixels))


def either_mask(mask, matcher):
    # A stray bright pixel stretches the bounding box, so retry once without specks.
    if matcher(mask):
        return True
    # Lettering never fills half the crop. Skip blank and washed-out frames.
    lit = mask.width * mask.height - mask.histogram()[0]
    return 0 < lit * 2 < mask.width * mask.height and matcher(without_specks(mask))


def title_mask_matches(mask, columns, references, *, max_width=.90):
    return either_mask(mask, lambda m: _title_mask_matches(m, columns, references, max_width))


def _title_mask_matches(mask, columns, references, max_width):
    box = mask.getbbox()
    if not box:
        return False
    width, height = box[2] - box[0], box[3] - box[1]
    if not (.67 <= width / mask.width <= max_width and .38 <= height / mask.height <= .65):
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
    return any(either_mask(mask, truck_mask_matches) for mask in objective_masks(frame, color=color))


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
    return any(either_mask(mask, cash_mask_matches) for mask in objective_masks(frame, cash=True, color=color))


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
    return either_mask(mask, skip_mask_matches)


def skip_mask_matches(mask):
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
