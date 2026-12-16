"""Dede TV windows and textures that replace Estuary's media-center UI.

Layout follows the product vision (1920x1080 skin coordinates):
  * channel list: dark rounded panel on the left, the live picture stays
    visible on the right; current row is a light "pill" with dark text;
    key hints in the footer.
  * channel banner on switch: "03 | Kanal D" bottom left plus "OK" hint,
    with "Jetzt / Danach" from the programme guide when there is one.
Textures are generated here (white RGBA shapes, tinted via colordiffuse),
so no third-party artwork is shipped.
"""
import math
import struct
import zlib
from pathlib import Path

TEXT = "FFEDE6DC"          # warm white
TEXT_DIM = "B3EDE6DC"
ACCENT = "FFC9A98A"        # restrained gold-silver accent under the brand
PANEL = "E61C1D20"         # anthracite, slightly translucent
PILL = "FFEFE6DA"          # focused row
PILL_TEXT = "FF141414"
GREY_TEXT = "52EDE6DC"     # channel that cannot play (offline or dead)
GREY_PILL_TEXT = "66141414"
# While the internet is gone (service.dede-setup sets dede.offline and the
# own channels' numbers as dede.own.1 ...), every other channel is grey; so
# are the channels the guard noted as dead (dede.dead.1 ...).
OWN_SLOTS = 50
DEAD_SLOTS = 2000  # full IPTV lineup


def _matches(kind, limit):
    # Skip empty groups on the common path. Match complete channel numbers
    # (a substring search would also grey 1 when 11 is unavailable).
    groups = []
    for first in range(1, limit + 1, 25):
        labels = [f"Window(Home).Property(dede.{kind}.{n})"
                  for n in range(first, min(first + 25, limit + 1))]
        matches = " | ".join(f"String.IsEqual(ListItem.ChannelNumberLabel,{label})" for label in labels)
        groups.append(f"[!String.IsEmpty({labels[0]}) + [{matches}]]")
    return "[" + " | ".join(groups) + "]"


UNAVAILABLE = ("[!String.IsEmpty(Window(Home).Property(dede.offline)) + !"
               + _matches("own", OWN_SLOTS) + "] | " + _matches("dead", DEAD_SLOTS))
UNAVAILABLE = "[" + UNAVAILABLE + "]"
KEY_OUTLINE = "99EDE6DC"


def _png(width, height, alpha):
    """Encode an 8-bit white RGBA PNG whose alpha comes from alpha(x, y)."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw += bytes((255, 255, 255, alpha(x, y)))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def _rounded(width, height, radius, outline=None):
    """Anti-aliased rounded rectangle (filled, or an outline of given width)."""
    def coverage(x, y, w, h, r):
        # Distance from pixel centre to the rounded-rect edge (inside > 0).
        px, py = x + 0.5, y + 0.5
        cx = min(max(px, r), w - r)
        cy = min(max(py, r), h - r)
        d = r - ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5
        return max(0.0, min(1.0, d + 0.5))

    def alpha(x, y):
        outer = coverage(x, y, width, height, radius)
        if outline is None:
            return round(255 * outer)
        inner = coverage(x - outline, y - outline, width - 2 * outline,
                         height - 2 * outline, max(1, radius - outline))
        if not (outline <= x < width - outline and outline <= y < height - outline):
            inner = 0.0
        return round(255 * max(0.0, outer - inner))
    return _png(width, height, alpha)


# -- drawings for the Ezan screen: signed distances in pixels -----------------
def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v

def circle(cx, cy, r):
    return lambda x, y: math.hypot(x - cx, y - cy) - r

def ellipse(cx, cy, rx, ry):
    m = min(rx, ry)
    return lambda x, y: (math.hypot((x - cx) / rx, (y - cy) / ry) - 1) * m

def box(x0, y0, x1, y1):
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    def d(x, y):
        qx, qy = abs(x - cx) - hx, abs(y - cy) - hy
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0)
    return d

def segment(ax, ay, bx, by, w):
    def d(x, y):
        px, py, vx, vy = x - ax, y - ay, bx - ax, by - ay
        h = _clamp((px * vx + py * vy) / (vx * vx + vy * vy), 0, 1)
        return math.hypot(px - vx * h, py - vy * h) - w
    return d

def polygon(points):
    n = len(points)
    def d(x, y):
        best = (x - points[0][0]) ** 2 + (y - points[0][1]) ** 2
        sign = 1
        j = n - 1
        for i in range(n):
            (xi, yi), (xj, yj) = points[i], points[j]
            ex, ey, wx, wy = xj - xi, yj - yi, x - xi, y - yi
            h = _clamp((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
            best = min(best, (wx - ex * h) ** 2 + (wy - ey * h) ** 2)
            c1, c2, c3 = y >= yi, y < yj, ex * wy > ey * wx
            if (c1 and c2 and c3) or (not c1 and not c2 and not c3):
                sign = -sign
            j = i
        return sign * math.sqrt(best)
    return d

def union(*shapes):
    return lambda x, y: min(s(x, y) for s in shapes)

def cut(shape, *holes):
    return lambda x, y: max(shape(x, y), *(-h(x, y) for h in holes))

def clip_above(shape, line):
    """Only the part of shape above y = line."""
    return lambda x, y: max(shape(x, y), y - line)

def ring(cx, cy, r, w):
    return lambda x, y: abs(math.hypot(x - cx, y - cy) - r) - w


def mosque(W, H):
    s = lambda v: v * W  # unit: width
    g = H * 0.965        # ground
    parts = []
    # Base hall and plinth.
    parts.append(box(s(.20), H * .60, s(.80), g))
    parts.append(box(s(.02), g, s(.98), g + H * .03))
    # Main dome on a drum, finial with crescent.
    parts.append(box(s(.33), H * .50, s(.67), H * .60))
    parts.append(clip_above(ellipse(s(.50), H * .52, s(.215), H * .26), H * .52))
    parts.append(box(s(.496), H * .20, s(.504), H * .27))
    parts.append(circle(s(.50), H * .275, s(.012)))
    crescent = cut(circle(s(.50), H * .165, s(.035)), circle(s(.515), H * .155, s(.031)))
    parts.append(crescent)
    # Semi-domes either side.
    for cx in (.285, .715):
        parts.append(clip_above(ellipse(s(cx), H * .60, s(.095), H * .11), H * .60))
    # Minarets: shaft, two balconies, cone, finial.
    for cx in (.085, .915):
        parts.append(box(s(cx - .022), H * .22, s(cx + .022), g))
        for y in (.36, .52):
            parts.append(box(s(cx - .036), H * y, s(cx + .036), H * (y + .018)))
        parts.append(polygon([(s(cx - .024), H * .225), (s(cx + .024), H * .225), (s(cx), H * .05)]))
        parts.append(box(s(cx) - 1.5, H * .02, s(cx) + 1.5, H * .06))
    body = union(*parts)
    holes = [union(box(s(.465), H * .80, s(.535), g + 2), circle(s(.50), H * .80, s(.035)))]
    for cx in (.27, .36, .64, .73):
        holes.append(union(box(s(cx - .022), H * .72, s(cx + .022), H * .84), circle(s(cx), H * .72, s(.022))))
    for cx in (.42, .50, .58):
        holes.append(union(box(s(cx - .012), H * .535, s(cx + .012), H * .585), circle(s(cx), H * .535, s(.012))))
    return cut(body, *holes)

def rays(cx, cy, r0, r1, w, angles):
    return union(*(segment(cx + r0 * math.cos(a), cy - r0 * math.sin(a),
                           cx + r1 * math.cos(a), cy - r1 * math.sin(a), w) for a in angles))

def icon(kind, S):
    u = lambda v: v * S
    horizon = u(.70)
    line = segment(u(.08), horizon, u(.92), horizon, u(.022))
    up = [math.radians(a) for a in (0, 30, 60, 90, 120, 150, 180)]
    if kind == "imsak":
        glow = clip_above(ring(u(.5), horizon, u(.30), u(.022)), horizon - u(.04))
        glow2 = clip_above(ring(u(.5), horizon, u(.17), u(.022)), horizon - u(.04))
        stars = union(circle(u(.22), u(.20), u(.03)), circle(u(.72), u(.14), u(.025)), circle(u(.84), u(.34), u(.02)))
        return union(line, glow, glow2, stars)
    if kind in ("gunes", "aksam"):
        sun = clip_above(circle(u(.5), horizon, u(.18)), horizon - u(.045))
        beams = rays(u(.5), horizon, u(.25), u(.37), u(.022), up)
        if kind == "gunes":
            arrow = union(segment(u(.5), u(.96), u(.5), u(.80), u(.022)),
                          segment(u(.5), u(.80), u(.43), u(.87), u(.022)),
                          segment(u(.5), u(.80), u(.57), u(.87), u(.022)))
        else:
            arrow = union(segment(u(.5), u(.80), u(.5), u(.96), u(.022)),
                          segment(u(.5), u(.96), u(.43), u(.89), u(.022)),
                          segment(u(.5), u(.96), u(.57), u(.89), u(.022)))
        return union(line, sun, beams, arrow)
    if kind == "ogle":
        cx, cy = u(.5), u(.36)
        all8 = [math.radians(a) for a in range(0, 360, 45)]
        return union(line, clip_above(union(circle(cx, cy, u(.15)), rays(cx, cy, u(.22), u(.32), u(.022), all8)),
                                      horizon - u(.05)))
    if kind == "ikindi":
        cx, cy = u(.68), u(.46)
        all8 = [math.radians(a) for a in range(0, 360, 45)]
        return union(clip_above(union(circle(cx, cy, u(.12)), rays(cx, cy, u(.18), u(.26), u(.02), all8)),
                                horizon - u(.04)), line)
    if kind == "yatsi":
        moon = cut(circle(u(.46), u(.42), u(.24)), circle(u(.58), u(.34), u(.21)))
        stars = union(circle(u(.74), u(.62), u(.03)), circle(u(.80), u(.24), u(.025)))
        return union(moon, stars)
    raise ValueError(kind)

def _drawing(width, height, shape):
    """White PNG; alpha from the shape's signed distance (anti-aliased)."""
    def alpha(x, y):
        d = shape(x + 0.5, y + 0.5)
        return 0 if d >= 0.5 else 255 if d <= -0.5 else round(255 * (0.5 - d))
    return _png(width, height, alpha)


VAKITS = ("imsak", "gunes", "ogle", "ikindi", "aksam", "yatsi")


TEXTURES = {
    "panel.png": (lambda: _rounded(128, 128, 40), "40"),
    "pill.png": (lambda: _rounded(160, 100, 50), "50"),
    "dot.png": (lambda: _rounded(48, 48, 24), "0"),
    "key.png": (lambda: _rounded(64, 48, 14, outline=2), "16"),
    "line.png": (lambda: _png(4, 4, lambda x, y: 255), "0"),
    "mosque.png": (lambda: _drawing(600, 520, mosque(600, 520)), "0"),
    **{f"vakit-{kind}.png": ((lambda kind=kind: _drawing(160, 160, icon(kind, 160))), "0")
       for kind in VAKITS},
}


LOGO = Path(__file__).resolve().parent.parent / "assets" / "dede-tv-logo.png"


def write_textures(media: Path):
    target = media / "dede"
    target.mkdir(parents=True, exist_ok=True)
    for name, (make, _border) in TEXTURES.items():
        (target / name).write_bytes(make())
    # The lion (white on transparent, rendered from assets/dede-tv-logo.svg).
    (target / "logo.png").write_bytes(LOGO.read_bytes())


# Small lion at the top right of the channel panel, level with "Dede TV".
LOGO_IMAGE = f"""
            <control type="image">
                <left>712</left><top>40</top><width>46</width><height>54</height>
                <aspectratio>keep</aspectratio>
                <texture colordiffuse="{{color}}">dede/logo.png</texture>
            </control>"""


def _texture(name, color, extra=""):
    border = TEXTURES[name][1]
    return f'<texture border="{border}" colordiffuse="{color}"{extra}>dede/{name}</texture>'


# Texts shown on the TV, as Kodi string ids (skin range 32100+): English
# source text, German and Turkish translations.
STRINGS = {
    32100: ('Channels', 'Sender', 'Kanallar'),
    32101: ('Select', 'Auswählen', 'Seç'),
    32102: ('Watch', 'Ansehen', 'İzle'),
    32103: ('Back', 'Zurück', 'Geri'),
    32104: ('Close', 'Schließen', 'Kapat'),
    32105: ('Channel list', 'Senderliste', 'Kanal listesi'),
    32106: ('Now: ', 'Jetzt: ', 'Şimdi: '),
    32107: ('   ·   Next: ', '   ·   Danach: ', '   ·   Sonra: '),
    32108: ('Setup', 'Einrichtung', 'Kurulum'),
    32109: ('Open on a phone or PC:', 'Am Handy oder PC öffnen:', 'Telefonda veya bilgisayarda açın:'),
    32110: ('Code:', 'Code:', 'Kod:'),
    32111: ('Loading channel …', 'Sender wird geladen …', 'Kanal yükleniyor …'),
    32112: ('Connecting TV …', 'Fernsehen wird verbunden …', 'Televizyon bağlanıyor …'),
    32113: ('Please wait a moment, it retries automatically.[CR][CR]With ▲ ▼ and OK you can also choose another channel.', 'Bitte einen Moment Geduld, es wird automatisch erneut versucht.[CR][CR]Mit ▲ ▼ und OK können Sie auch einen anderen Sender wählen.', 'Lütfen biraz bekleyin, otomatik olarak yeniden deneniyor.[CR][CR]▲ ▼ ve OK ile başka bir kanal da seçebilirsiniz.'),
    32114: ('No channels yet', 'Noch keine Sender', 'Henüz kanal yok'),
    32115: ('The channel list is loading or not set up yet. Please contact the administrator if this stays.', 'Die Senderliste wird gerade geladen oder ist noch nicht eingerichtet. Bitte den Administrator kontaktieren, falls dies so bleibt.', 'Kanal listesi yükleniyor veya henüz kurulmadı. Bu durum sürerse lütfen yöneticiye başvurun.'),
    32116: ('No internet', 'Kein Internet', 'İnternet yok'),
    32117: ('Your own channels are playing', 'Ihre eigenen Sender laufen', 'Kendi kanallarınız açık'),
    32118: ('Internet is back', 'Internet wieder da', 'İnternet geri geldi'),
    32119: ('All channels are back', 'Alle Sender sind wieder da', 'Tüm kanallar tekrar açık'),
    32120: ('Call to prayer', 'Gebetsruf', 'Ezan'),
    32121: ('The channel continues afterwards.', 'Danach geht es mit dem Sender weiter.',
            'Ardından kanal devam eder.'),
}

LANGUAGES = {"resource.language.en_gb": 0, "resource.language.de_de": 1, "resource.language.tr_tr": 2}


def _po_quote(text):
    return text.replace("\\", "\\\\").replace('"', '\\"')


def write_strings(language_dir):
    """Append Dede TV's strings to the skin's en_gb, de_de and tr_tr catalogues."""
    for language, column in LANGUAGES.items():
        po = language_dir / language / "strings.po"
        text = po.read_text(encoding="utf-8")
        if 'msgctxt "#32100"' in text:
            raise ValueError(f"{po}: string id 32100 already used upstream")
        entries = []
        for number, texts in STRINGS.items():
            msgstr = "" if column == 0 else _po_quote(texts[column])
            entries.append(f'msgctxt "#{number}"\nmsgid "{_po_quote(texts[0])}"\nmsgstr "{msgstr}"\n')
        po.write_text(text.rstrip("\n") + "\n\n# Dede TV\n\n" + "\n".join(entries), encoding="utf-8")

def _key_hint(left, top, key, key_width, text):
    return f"""
            <control type="image">
                <left>{left}</left><top>{top}</top><width>{key_width}</width><height>48</height>
                {_texture("key.png", KEY_OUTLINE)}
            </control>
            <control type="label">
                <left>{left}</left><top>{top}</top><width>{key_width}</width><height>48</height>
                <font>font13</font><textcolor>{TEXT}</textcolor>
                <align>center</align><aligny>center</aligny>
                <label>{key}</label>
            </control>
            <control type="label">
                <left>{left + key_width + 14}</left><top>{top}</top><width>200</width><height>48</height>
                <font>font13</font><textcolor>{TEXT_DIM}</textcolor><aligny>center</aligny>
                <label>{text}</label>
            </control>"""


def _row(focused):
    pill = f"""
                <control type="image">
                    <left>0</left><top>6</top><width>760</width><height>100</height>
                    {_texture("pill.png", PILL)}
                </control>""" if focused else ""
    bold = ("[B]", "[/B]") if focused else ("", "")
    labels = ""
    for color, visible in ((PILL_TEXT if focused else TEXT, f"!{UNAVAILABLE}"),
                           (GREY_PILL_TEXT if focused else GREY_TEXT, UNAVAILABLE)):
        for left, width, info in ((48, 110, "ListItem.ChannelNumberLabel"), (170, 560, "ListItem.Label")):
            labels += f"""
                <control type="label">
                    <left>{left}</left><top>6</top><width>{width}</width><height>100</height>
                    <font>font45</font><textcolor>{color}</textcolor><selectedcolor>{color}</selectedcolor>
                    <aligny>center</aligny>
                    <label>{bold[0]}$INFO[{info}]{bold[1]}</label>
                    <visible>{visible}</visible>
                </control>"""
    return pill + labels


CHANNEL_LIST = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV channel list: overlay on the left, picture stays visible. -->
<window>
    <defaultcontrol always="true">11</defaultcontrol>
    <controls>
        <control type="group">
            <animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="120">WindowClose</animation>
            <left>36</left>
            <top>36</top>
            <control type="image">
                <left>0</left><top>0</top><width>820</width><height>1008</height>
                {_texture("panel.png", PANEL)}
            </control>
            <control type="label">
                <left>64</left><top>40</top><width>600</width><height>60</height>
                <font>font32</font><textcolor>{TEXT}</textcolor>
                <label>[B]Dede[/B] TV</label>
            </control>{LOGO_IMAGE.format(color=TEXT)}
            <control type="image">
                <left>66</left><top>98</top><width>104</width><height>4</height>
                {_texture("line.png", ACCENT)}
            </control>
            <control type="label">
                <left>64</left><top>118</top><width>700</width><height>110</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor>
                <label>$LOCALIZE[32100]</label>
            </control>
            <control type="list" id="11">
                <left>30</left><top>248</top><width>760</width><height>672</height>
                <onup>11</onup><ondown>11</ondown><onleft>11</onleft><onright>11</onright>
                <scrolltime tween="linear">120</scrolltime>
                <itemlayout height="112" width="760">{_row(False)}
                </itemlayout>
                <focusedlayout height="112" width="760">{_row(True)}
                </focusedlayout>
            </control>
            <control type="image">
                <left>40</left><top>928</top><width>740</width><height>2</height>
                {_texture("line.png", "33EDE6DC")}
            </control>{_key_hint(48, 944, "▲ ▼", 84, "$LOCALIZE[32101]")}{_key_hint(318, 944, "OK", 64, "$LOCALIZE[32102]")}{_key_hint(546, 944, "$LOCALIZE[32103]", 100, "$LOCALIZE[32104]")}
        </control>
        <include>PVRChannelNumberInput</include>
    </controls>
</window>
"""


# Kodi shows the auto-visible DialogSeekBar window on Player.ShowInfo
# (every channel switch), pause, seeking and channel-number entry. Estuary's
# version is a full media-player bar; ours is only the channel banner.
SEEKBAR = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV channel banner after switching: "03 | Kanal D" + OK hint. -->
<window>
    <visible>Window.IsActive(fullscreenvideo)</visible>
    <visible>!Window.IsActive(pvrosdchannels)</visible>
    <visible>Player.ShowInfo | !String.IsEmpty(PVR.ChannelNumberInput) | !String.IsEmpty(Window(Home).Property(dede.number))</visible>
    <controls>
        <control type="group">
            <visible>String.IsEmpty(PVR.ChannelNumberInput) + String.IsEmpty(Window(Home).Property(dede.number))</visible>
            <animation effect="fade" start="0" end="100" time="150">Visible</animation>
            <animation effect="fade" start="100" end="0" time="300">Hidden</animation>
            <control type="image">
                <left>120</left><top>800</top><width>640</width><height>116</height>
                {_texture("pill.png", "D91C1D20")}
            </control>
            <control type="label">
                <left>160</left><top>800</top><width>130</width><height>116</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor>
                <align>center</align><aligny>center</aligny>
                <label>$INFO[VideoPlayer.ChannelNumberLabel]</label>
            </control>
            <control type="image">
                <left>310</left><top>828</top><width>2</width><height>60</height>
                {_texture("line.png", "66EDE6DC")}
            </control>
            <control type="label">
                <left>340</left><top>800</top><width>400</width><height>116</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor><aligny>center</aligny>
                <label>$INFO[VideoPlayer.ChannelName]</label>
            </control>
            <control type="label">
                <visible>VideoPlayer.HasEpg</visible>
                <left>130</left><top>922</top><width>1400</width><height>56</height>
                <font>font32</font><textcolor>{TEXT_DIM}</textcolor><aligny>center</aligny>
                <label>$INFO[Player.Title,$LOCALIZE[32106]]$INFO[VideoPlayer.NextTitle,$LOCALIZE[32107]]</label>
            </control>{_key_hint(800, 990, "OK", 64, "$LOCALIZE[32105]")}
        </control>
        <control type="group">
            <!-- Digits typed through service.dede-setup show like Kodi's own. -->
            <visible>!String.IsEmpty(PVR.ChannelNumberInput) | !String.IsEmpty(Window(Home).Property(dede.number))</visible>
            <control type="image">
                <left>120</left><top>800</top><width>300</width><height>116</height>
                {_texture("pill.png", "D91C1D20")}
            </control>
            <control type="label">
                <left>120</left><top>800</top><width>300</width><height>116</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor>
                <align>center</align><aligny>center</aligny>
                <label>$INFO[PVR.ChannelNumberInput]$INFO[Window(Home).Property(dede.number)]</label>
            </control>
        </control>
    </controls>
</window>
"""


# Setup card while the administration has no password yet: address and
# one-time code, published by the service.dede-setup add-on. Kept clear of
# the picture's sample regions used by the QEMU tests (top right corner).
def _setup_card():
    return f"""
        <control type="group">
            <visible>!String.IsEmpty(Window(Home).Property(dede.setup.code))</visible>
            <left>920</left><top>40</top>
            <control type="image">
                <left>0</left><top>0</top><width>560</width><height>280</height>
                {_texture("panel.png", PANEL)}
            </control>
            <control type="label">
                <left>36</left><top>24</top><width>500</width><height>50</height>
                <font>font32</font><textcolor>{ACCENT}</textcolor>
                <label>[B]$LOCALIZE[32108][/B]</label>
            </control>
            <control type="label">
                <left>36</left><top>78</top><width>500</width><height>44</height>
                <font>font13</font><textcolor>{TEXT_DIM}</textcolor>
                <label>$LOCALIZE[32109]</label>
            </control>
            <control type="label">
                <left>36</left><top>118</top><width>500</width><height>56</height>
                <font>font32</font><textcolor>{TEXT}</textcolor>
                <label>$INFO[Window(Home).Property(dede.setup.url)]</label>
            </control>
            <control type="label">
                <left>36</left><top>186</top><width>500</width><height>70</height>
                <font>font45</font><textcolor>{TEXT}</textcolor>
                <label>$LOCALIZE[32110] [B]$INFO[Window(Home).Property(dede.setup.code)][/B]</label>
            </control>
        </control>"""


FULLSCREEN = """<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV full-screen TV: picture only. Controls placed here are not drawn
     over the picture; overlays live in auto-visible dialogs instead. -->
<window>
    <controls />
</window>
"""

# Loading indicator while a channel starts, as an auto-visible dialog so it
# is drawn over the (still black) picture.
LOADING_OVERLAY = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV: "loading" pill while a channel starts. -->
<window type="dialog" id="1150">
    <visible>Window.IsActive(fullscreenvideo) + [Player.Caching | [Player.HasMedia + !Player.HasVideo]]</visible>
    <controls>
        <control type="image">
            <left>660</left><top>480</top><width>600</width><height>120</height>
            {_texture("pill.png", "D91C1D20")}
        </control>
        <control type="label">
            <left>660</left><top>480</top><width>600</width><height>120</height>
            <font>font37</font><textcolor>{TEXT}</textcolor>
            <align>center</align><aligny>center</aligny>
            <label>$LOCALIZE[32111]</label>
        </control>
    </controls>
</window>
"""


def _notice(kind, dot, title, text):
    return f"""
        <control type="group">
            <visible>String.IsEqual(Window(Home).Property(dede.notice),{kind})</visible>
            <control type="image">
                <left>28</left><top>44</top><width>24</width><height>24</height>
                {_texture("dot.png", dot)}
            </control>
            <control type="label">
                <left>72</left><top>14</top><width>420</width><height>46</height>
                <font>font32</font><textcolor>{TEXT}</textcolor>
                <label>$LOCALIZE[{title}]</label>
            </control>
            <control type="label">
                <left>72</left><top>58</top><width>420</width><height>40</height>
                <font>font27</font><textcolor>{TEXT_DIM}</textcolor>
                <label>$LOCALIZE[{text}]</label>
            </control>
        </control>"""


# Short notice top right when the IPTV source is lost or back; set by
# service.dede-setup for a few seconds. Nothing in it can be focused.
NOTICE_OVERLAY = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV: "no internet" / "internet is back" notice, top right. -->
<window type="dialog" id="1151">
    <visible>!String.IsEmpty(Window(Home).Property(dede.notice))</visible>
    <controls>
        <control type="group">
            <left>1000</left><top>40</top>
            <control type="image">
                <left>0</left><top>0</top><width>520</width><height>112</height>
                {_texture("pill.png", PANEL)}
            </control>{_notice("offline", "FFD9822B", 32116, 32117)}{_notice("online", "FF6FB37A", 32118, 32119)}
        </control>
    </controls>
</window>
"""


# Clock top right, always (service.dede-setup sets the lines once a second):
# time, weekday and date, and the current prayer time. It stays
# above y 260 and right of the notice (x >= 1500), clear of the tests'
# picture probe (y 0.24-0.34) and splash corners.
CLOCK_OVERLAY = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV: clock, date and prayer time, top right. -->
<window type="dialog" id="1152">
    <visible>!String.IsEmpty(Window(Home).Property(dede.clock.time)) + String.IsEmpty(Window(Home).Property(dede.ezan))</visible>
    <controls>
        <control type="group">
            <left>1500</left><top>40</top>
            <control type="image">
                <left>0</left><top>0</top><width>380</width><height>196</height>
                {_texture("panel.png", "B31C1D20")}
            </control>
            <control type="label">
                <left>20</left><top>6</top><width>336</width><height>92</height>
                <font>font_clock</font><textcolor>{TEXT}</textcolor><align>right</align>
                <label>$INFO[Window(Home).Property(dede.clock.time)]</label>
            </control>
            <control type="image">
                <left>296</left><top>100</top><width>60</width><height>3</height>
                {_texture("line.png", ACCENT)}
            </control>
            <control type="label">
                <left>20</left><top>110</top><width>336</width><height>40</height>
                <font>font27</font><textcolor>{TEXT}</textcolor><align>right</align>
                <label>$INFO[Window(Home).Property(dede.clock.date)]</label>
            </control>
            <control type="label">
                <left>20</left><top>148</top><width>336</width><height>40</height>
                <font>font27</font><textcolor>{ACCENT}</textcolor><align>right</align>
                <label>$INFO[Window(Home).Property(dede.clock.vakit)]</label>
            </control>
        </control>
    </controls>
</window>
"""

# Full screen while the Ezan plays (service.dede-setup sets dede.ezan to the
# prayer's name, dede.ezan.key to its key for the sun-position picture and
# dede.ezan.time to its time); nothing in it can be focused, channel keys
# still work. Left a mosque, right the prayer, its time and the clock.
EZAN_OVERLAY = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV: call to prayer. -->
<window type="dialog" id="1153">
    <visible>!String.IsEmpty(Window(Home).Property(dede.ezan))</visible>
    <controls>
        <control type="image">
            <left>0</left><top>0</top><width>1920</width><height>1080</height>
            {_texture("line.png", "FF101114")}
        </control>
        <control type="image">
            <left>150</left><top>250</top><width>600</width><height>520</height>
            <aspectratio>keep</aspectratio>
            <texture colordiffuse="{ACCENT}">dede/mosque.png</texture>
        </control>
        <control type="image">
            <left>150</left><top>790</top><width>600</width><height>3</height>
            {_texture("line.png", "33EDE6DC")}
        </control>
        <control type="group">
            <left>900</left><top>170</top>
            <control type="label">
                <left>0</left><top>0</top><width>880</width><height>60</height>
                <font>font37</font><textcolor>{ACCENT}</textcolor>
                <label>$LOCALIZE[32120]</label>
            </control>
            <control type="label">
                <left>0</left><top>60</top><width>880</width><height>160</height>
                <font>dede_ezan_name</font><textcolor>{TEXT}</textcolor><aligny>center</aligny>
                <label>$INFO[Window(Home).Property(dede.ezan)]</label>
            </control>
            <control type="image">
                <visible>!String.IsEmpty(Window(Home).Property(dede.ezan.key))</visible>
                <left>0</left><top>240</top><width>140</width><height>140</height>
                <texture colordiffuse="{ACCENT}">dede/vakit-$INFO[Window(Home).Property(dede.ezan.key)].png</texture>
            </control>
            <control type="label">
                <left>170</left><top>240</top><width>710</width><height>140</height>
                <font>dede_ezan_vakit</font><textcolor>{ACCENT}</textcolor><aligny>center</aligny>
                <label>$INFO[Window(Home).Property(dede.ezan.time)]</label>
            </control>
            <control type="image">
                <left>0</left><top>420</top><width>120</width><height>4</height>
                {_texture("line.png", ACCENT)}
            </control>
            <control type="label">
                <left>-12</left><top>440</top><width>892</width><height>250</height>
                <font>dede_ezan_clock</font><textcolor>{TEXT}</textcolor><aligny>center</aligny>
                <label>$INFO[Window(Home).Property(dede.clock.time)]</label>
            </control>
            <control type="label">
                <left>0</left><top>690</top><width>880</width><height>60</height>
                <font>font37</font><textcolor>{TEXT_DIM}</textcolor>
                <label>$INFO[Window(Home).Property(dede.clock.date)]</label>
            </control>
        </control>
        <control type="label">
            <left>160</left><top>960</top><width>1600</width><height>50</height>
            <font>font30_title</font><textcolor>{TEXT_DIM}</textcolor><align>center</align>
            <label>$LOCALIZE[32121]</label>
        </control>
    </controls>
</window>
"""


# Home is the "no picture" screen: shown at power-on until the first channel
# plays and whenever a channel cannot be played. Kodi's channel-list dialog
# only fills while a channel plays, so Home carries its own channel list,
# filled from the PVR database. Clicking a channel plays it (PlayMedia).
HOME = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV home: channel list + reconnect message when no picture plays. -->
<window>
    <defaultcontrol always="true">50</defaultcontrol>
    <backgroundcolor>background</backgroundcolor>
    <controls>
        <control type="group">
            <left>36</left>
            <top>36</top>
            <control type="image">
                <left>0</left><top>0</top><width>820</width><height>1008</height>
                {_texture("panel.png", PANEL)}
            </control>
            <control type="label">
                <left>64</left><top>40</top><width>600</width><height>60</height>
                <font>font32</font><textcolor>{TEXT}</textcolor>
                <label>[B]Dede[/B] TV</label>
            </control>{LOGO_IMAGE.format(color=TEXT)}
            <control type="image">
                <left>66</left><top>98</top><width>104</width><height>4</height>
                {_texture("line.png", ACCENT)}
            </control>
            <control type="label">
                <left>64</left><top>118</top><width>700</width><height>110</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor>
                <label>$LOCALIZE[32100]</label>
            </control>
            <control type="list" id="50">
                <left>30</left><top>248</top><width>760</width><height>672</height>
                <onup>50</onup><ondown>50</ondown><onleft>50</onleft><onright>50</onright>
                <scrolltime tween="linear">120</scrolltime>
                <content target="pvr">pvr://channels/tv/*</content>
                <itemlayout height="112" width="760">{_row(False)}
                </itemlayout>
                <focusedlayout height="112" width="760">{_row(True)}
                </focusedlayout>
            </control>
            <control type="image">
                <left>40</left><top>928</top><width>740</width><height>2</height>
                {_texture("line.png", "33EDE6DC")}
            </control>{_key_hint(48, 944, "▲ ▼", 84, "$LOCALIZE[32101]")}{_key_hint(318, 944, "OK", 64, "$LOCALIZE[32102]")}
        </control>
        <control type="group">
            <visible>PVR.HasTVChannels</visible>
            <control type="label">
                <left>1000</left><top>380</top><width>860</width><height>100</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor>
                <label>$LOCALIZE[32112]</label>
            </control>
            <control type="textbox">
                <left>1004</left><top>500</top><width>820</width><height>240</height>
                <font>font30_title</font><textcolor>{TEXT_DIM}</textcolor>
                <label>$LOCALIZE[32113]</label>
            </control>
        </control>
        <control type="group">
            <visible>!PVR.HasTVChannels</visible>
            <control type="label">
                <left>1000</left><top>380</top><width>860</width><height>100</height>
                <font>font52_title</font><textcolor>{TEXT}</textcolor>
                <label>$LOCALIZE[32114]</label>
            </control>
            <control type="textbox">
                <left>1004</left><top>500</top><width>820</width><height>200</height>
                <font>font30_title</font><textcolor>{TEXT_DIM}</textcolor>
                <label>$LOCALIZE[32115]</label>
            </control>
        </control>
    </controls>
</window>
"""


# Estuary's clock/"ends at" bar over full-screen video.
# Estuary's top bar slot (custom dialog 1109) is reused for the setup card:
# Kodi shows such auto-visible dialogs over full-screen video and Home alike,
# while controls inside VideoFullScreen did not appear over the picture.
SETUP_OVERLAY = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV: setup card only; no media-center overlays over live TV.
     Custom windows need their id, or Kodi rejects the file. -->
<window type="dialog" id="1109">
    <visible>!String.IsEmpty(Window(Home).Property(dede.setup.code))</visible>
    <controls>{_setup_card()}
    </controls>
</window>
"""

# Kodi and add-on toasts ("Loaded 5 channels", update hints, PVR import
# notices) are technical messages for a TV viewer. The window stays defined
# so Kodi can open and close it, but renders nothing.
NOTIFICATION = """<?xml version="1.0" encoding="UTF-8"?>
<!-- Dede TV: technical Kodi/add-on toasts are never shown to viewers. -->
<window>
    <visible>false</visible>
    <controls />
</window>
"""


def write_windows(xml_dir: Path):
    (xml_dir / "DialogPVRChannelsOSD.xml").write_text(CHANNEL_LIST, encoding="utf-8")
    (xml_dir / "VideoFullScreen.xml").write_text(FULLSCREEN, encoding="utf-8")
    (xml_dir / "Home.xml").write_text(HOME, encoding="utf-8")
    (xml_dir / "DialogNotification.xml").write_text(NOTIFICATION, encoding="utf-8")
    (xml_dir / "DialogSeekBar.xml").write_text(SEEKBAR, encoding="utf-8")
    (xml_dir / "Custom_1109_TopBarOverlay.xml").write_text(SETUP_OVERLAY, encoding="utf-8")
    (xml_dir / "Custom_1150_DedeLoading.xml").write_text(LOADING_OVERLAY, encoding="utf-8")
    (xml_dir / "Custom_1151_DedeNotice.xml").write_text(NOTICE_OVERLAY, encoding="utf-8")
    (xml_dir / "Custom_1152_DedeClock.xml").write_text(CLOCK_OVERLAY, encoding="utf-8")
    (xml_dir / "Custom_1153_DedeEzan.xml").write_text(EZAN_OVERLAY, encoding="utf-8")
