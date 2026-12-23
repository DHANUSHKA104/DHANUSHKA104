import html
import json
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
SCRIPTS_DIR = Path(__file__).resolve().parent

FONT_SERIF = Path(r"C:\Windows\Fonts\BASKVILL.TTF")
FONT_SERIF_BOLD = Path(r"C:\Windows\Fonts\georgiab.ttf")
FONT_SANS = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")
FONT_MONO = Path(r"C:\Windows\Fonts\consola.ttf")
FONT_MONO_BOLD = Path(r"C:\Windows\Fonts\consolab.ttf")


class FontPack:
    def __init__(self) -> None:
        self.fonts = {
            "serif": TTFont(str(FONT_SERIF)),
            "serif_bold": TTFont(str(FONT_SERIF_BOLD)),
            "sans": TTFont(str(FONT_SANS)),
            "sans_bold": TTFont(str(FONT_SANS_BOLD)),
            "mono": TTFont(str(FONT_MONO)),
            "mono_bold": TTFont(str(FONT_MONO_BOLD)),
        }
        self.glyph_sets = {k: f.getGlyphSet() for k, f in self.fonts.items()}
        self.cmaps = {k: f.getBestCmap() for k, f in self.fonts.items()}
        self.hmtx = {k: f["hmtx"] for k, f in self.fonts.items()}
        self.upms = {k: f["head"].unitsPerEm for k, f in self.fonts.items()}
        self.cache: dict[tuple[str, str], tuple[str, int]] = {}

    def get_glyph(self, font_key: str, ch: str) -> tuple[str, int]:
        key = (font_key, ch)
        if key in self.cache:
            return self.cache[key]
        cmap = self.cmaps[font_key]
        code = ord(ch)
        if code not in cmap:
            # Fallback to sans if special symbol missing
            if code in self.cmaps["sans"]:
                font_key = "sans"
                cmap = self.cmaps["sans"]
            else:
                code = ord(" ")
        gname = cmap[code]
        pen = SVGPathPen(self.glyph_sets[font_key])
        self.glyph_sets[font_key][gname].draw(pen)
        d = pen.getCommands()
        adv, _ = self.hmtx[font_key][gname]
        self.cache[(font_key, ch)] = (d, adv)
        return d, adv

    def text_width(self, font_key: str, text: str, size: float, tracking: float = 0.0) -> float:
        upm = self.upms[font_key]
        scale = size / upm
        w = 0.0
        for i, ch in enumerate(text):
            _, adv = self.get_glyph(font_key, ch)
            w += adv * scale
            if i < len(text) - 1:
                w += tracking
        return w


class GlyphRegistry:
    """Deduplicates glyph <path> definitions inside a single SVG file."""

    def __init__(self, fp: FontPack) -> None:
        self.fp = fp
        self.defs: dict[tuple[str, str], str] = {}
        self.counter = 0

    def render_text(
        self,
        font_key: str,
        text: str,
        x: float,
        y: float,
        size: float,
        fill: str,
        align: str = "left",
        tracking: float = 0.0,
        opacity: float | None = None,
    ) -> str:
        total_w = self.fp.text_width(font_key, text, size, tracking=tracking)
        cx = x
        if align == "center":
            cx = x - total_w / 2.0
        elif align == "right":
            cx = x - total_w

        out = []
        upm_default = self.fp.upms[font_key]
        for ch in text:
            cmap = self.fp.cmaps[font_key]
            fk = font_key if ord(ch) in cmap else "sans"
            d, adv = self.fp.get_glyph(fk, ch)
            scale = size / self.fp.upms[fk]
            if d:
                k = (fk, ch)
                if k not in self.defs:
                    self.counter += 1
                    self.defs[k] = f"g{self.counter}"
                gid = self.defs[k]
                op = f' fill-opacity="{opacity}"' if opacity is not None else ""
                out.append(
                    f'<use href="#{gid}" fill="{fill}"{op} transform="translate({cx:.2f},{y:.2f}) scale({scale:.6f},-{scale:.6f})"/>'
                )
            cx += adv * scale + tracking
        return "".join(out)

    def defs_xml(self) -> str:
        items = []
        for (fk, ch), gid in self.defs.items():
            d, _ = self.fp.get_glyph(fk, ch)
            items.append(f'<path id="{gid}" d="{d}"/>')
        return "".join(items)


def export_greeting_glyphs(fp: FontPack) -> None:
    chars = (
        "Good morning, afternoon, evening, traveller. "
        "I'm Dhanushka. Welcome to my observatory. "
        "IST · DAWN WATCH SOLAR TRANSIT NIGHT OBSERVATORY TERMINAL"
    )
    unique = sorted(set(chars))
    glyphs = {}
    for ch in unique:
        fk = "mono" if ord(ch) in fp.cmaps["mono"] else "sans"
        d, adv = fp.get_glyph(fk, ch)
        # Normalize advance to mono upm (2048)
        if fp.upms[fk] != fp.upms["mono"]:
            adv = int(adv * (fp.upms["mono"] / fp.upms[fk]))
        glyphs[ch] = {"d": d, "advance": adv}

    payload = {
        "font": "Consolas + Segoe UI fallback vector paths",
        "unitsPerEm": fp.upms["mono"],
        "glyphs": glyphs,
    }
    (SCRIPTS_DIR / "greeting_glyphs.json").write_text(
        json.dumps(payload, separators=(",", ":")), encoding="utf-8"
    )


def brass_card_shell(w: int, h: int, bg_id: str, glow_id: str, glow_color: str = "#2dd4bf") -> str:
    return f'''  <defs>
    <linearGradient id="{bg_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0b1324" />
      <stop offset="58%" stop-color="#0f172a" />
      <stop offset="100%" stop-color="#15203b" />
    </linearGradient>
    <linearGradient id="{bg_id}_rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#b08d57" />
      <stop offset="50%" stop-color="#e5cb90" />
      <stop offset="100%" stop-color="#8b6b3c" />
    </linearGradient>
    <radialGradient id="{glow_id}" cx="85%" cy="15%" r="70%">
      <stop offset="0%" stop-color="{glow_color}" stop-opacity="0.14" />
      <stop offset="60%" stop-color="#8b7bd8" stop-opacity="0.06" />
      <stop offset="100%" stop-color="#0f172a" stop-opacity="0" />
    </radialGradient>'''


def brass_frame_rects(w: int, h: int, bg_id: str, glow_id: str) -> str:
    return f'''  <rect width="{w}" height="{h}" rx="14" fill="url(#{bg_id})" />
  <rect width="{w}" height="{h}" rx="14" fill="url(#{glow_id})" />
  <rect x="1.8" y="1.8" width="{w-3.6:.1f}" height="{h-3.6:.1f}" rx="12.5" fill="none" stroke="url(#{bg_id}_rim)" stroke-width="1.6" />
  <rect x="6.5" y="6.5" width="{w-13:.1f}" height="{h-13:.1f}" rx="9.5" fill="none" stroke="#b08d57" stroke-opacity="0.28" stroke-width="0.9" />
  <path d="M13 21 L13 13 L21 13 M{w-21} 13 L{w-13} 13 L{w-13} 21 M13 {h-21} L13 {h-13} L21 {h-13} M{w-21} {h-13} L{w-13} {h-13} L{w-13} {h-21}" fill="none" stroke="#fef3c7" stroke-opacity="0.52" stroke-width="1.2" />'''


def build_hero(fp: FontPack) -> None:
    reg = GlyphRegistry(fp)
    w, h = 900, 296
    title = reg.render_text("serif", "DHANUSHKA K. S.", w / 2, 130, 52, "#fef3c7", align="center", tracking=2.4)
    role = reg.render_text(
        "sans_bold",
        "ECE UNDERGRADUATE  ·  AI AGENTS, FULL-STACK & EMBEDDED SYSTEMS",
        w / 2,
        173,
        16.6,
        "#2dd4bf",
        align="center",
        tracking=0.6,
    )
    pill_txt = reg.render_text(
        "mono",
        "V.S.B. Engineering College · Karur, Tamil Nadu · B.E. ECE (2024–2028)",
        w / 2,
        220,
        13.8,
        "#fef3c7",
        align="center",
        opacity=0.94,
    )
    pill_w = fp.text_width("mono", "V.S.B. Engineering College · Karur, Tamil Nadu · B.E. ECE (2024–2028)", 13.8) + 38
    pill_x = w / 2 - pill_w / 2

    aria_hero = html.escape("Dhanushka K S — ECE Undergraduate building AI Agents, Full-Stack & Embedded Systems", quote=True)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria_hero}">
  <defs>
    <linearGradient id="sky" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#070c18" />
      <stop offset="55%" stop-color="#0f172a" />
      <stop offset="100%" stop-color="#141e38" />
    </linearGradient>
    <linearGradient id="auroraA" x1="0%" y1="0%" x2="100%" y2="25%">
      <stop offset="0%" stop-color="#2dd4bf" stop-opacity="0" />
      <stop offset="30%" stop-color="#2dd4bf" stop-opacity="0.34" />
      <stop offset="65%" stop-color="#86efac" stop-opacity="0.24" />
      <stop offset="100%" stop-color="#8b7bd8" stop-opacity="0" />
    </linearGradient>
    <linearGradient id="auroraB" x1="0%" y1="15%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#8b7bd8" stop-opacity="0" />
      <stop offset="45%" stop-color="#8b7bd8" stop-opacity="0.28" />
      <stop offset="75%" stop-color="#2dd4bf" stop-opacity="0.22" />
      <stop offset="100%" stop-color="#86efac" stop-opacity="0" />
    </linearGradient>
    <linearGradient id="brassGold" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#8b6b3c" />
      <stop offset="50%" stop-color="#e8ce95" />
      <stop offset="100%" stop-color="#8b6b3c" />
    </linearGradient>
    <radialGradient id="domeGlow" cx="50%" cy="65%" r="55%">
      <stop offset="0%" stop-color="#fef3c7" stop-opacity="0.45" />
      <stop offset="100%" stop-color="#fef3c7" stop-opacity="0" />
    </radialGradient>
    <filter id="softBlur" x="-10%" y="-20%" width="120%" height="140%">
      <feGaussianBlur stdDeviation="12" />
    </filter>
    {reg.defs_xml()}
    <style>
      .tw1 {{ animation: tw 4.4s ease-in-out infinite; }}
      .tw2 {{ animation: tw 6.1s ease-in-out 1.3s infinite; }}
      .aur {{ animation: drift 11s ease-in-out infinite alternate; }}
      .wave {{ stroke-dasharray: 12 6; animation: flow 9s linear infinite; }}
      @keyframes tw {{ 0%, 100% {{ opacity: 0.35; }} 50% {{ opacity: 1; }} }}
      @keyframes drift {{ 0% {{ transform: translateX(-14px) scaleY(1); }} 100% {{ transform: translateX(14px) scaleY(1.06); }} }}
      @keyframes flow {{ from {{ stroke-dashoffset: 0; }} to {{ stroke-dashoffset: -144; }} }}
      @media (prefers-reduced-motion: reduce) {{
        .tw1, .tw2, .aur, .wave {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Night sky background -->
  <rect width="{w}" height="{h}" rx="16" fill="url(#sky)" />

  <!-- Aurora borealis curtains -->
  <g filter="url(#softBlur)" class="aur">
    <path d="M-40 120 C140 28, 320 148, 520 52 C700 -20, 820 112, 1000 38 L1000 170 L-40 170 Z" fill="url(#auroraA)" />
    <path d="M-20 75 C190 145, 410 15, 620 92 C780 146, 890 42, 1000 84 L1000 190 L-20 190 Z" fill="url(#auroraB)" />
  </g>

  <!-- Constellations (left & right sky) -->
  <g stroke="#8b7bd8" stroke-opacity="0.48" stroke-width="1" fill="none">
    <polyline points="175,64 212,46 256,58 282,34 322,48" />
    <polyline points="598,44 638,62 680,41 718,66 755,48" />
    <circle cx="450" cy="130" r="142" stroke="#b08d57" stroke-opacity="0.16" stroke-dasharray="3 6" />
    <circle cx="450" cy="130" r="196" stroke="#2dd4bf" stroke-opacity="0.10" stroke-dasharray="2 8" />
  </g>
  <g fill="#fef3c7">
    <circle cx="175" cy="64" r="2.2" class="tw1"/><circle cx="212" cy="46" r="1.8"/><circle cx="256" cy="58" r="2.4" class="tw2"/>
    <circle cx="282" cy="34" r="1.7"/><circle cx="322" cy="48" r="2.1" class="tw1"/>
    <circle cx="598" cy="44" r="2.0" class="tw2"/><circle cx="638" cy="62" r="2.3"/><circle cx="680" cy="41" r="1.9" class="tw1"/>
    <circle cx="718" cy="66" r="2.2" class="tw2"/><circle cx="755" cy="48" r="1.8"/>
    <circle cx="92" cy="42" r="1.4" opacity="0.7"/><circle cx="136" cy="96" r="1.2" opacity="0.55" class="tw2"/>
    <circle cx="382" cy="28" r="1.5" opacity="0.75" class="tw1"/><circle cx="518" cy="24" r="1.6" opacity="0.7" class="tw2"/>
    <circle cx="808" cy="86" r="1.4" opacity="0.65"/><circle cx="858" cy="46" r="1.7" opacity="0.75" class="tw1"/>
    <circle cx="52" cy="118" r="1.2" opacity="0.5"/><circle cx="838" cy="132" r="1.3" opacity="0.55"/>
  </g>

  <!-- Left Observatory Dome Silhouette & Warm Lantern -->
  <g transform="translate(18,178) scale(0.84)">
    <path d="M22 106 L22 58 C22 24, 98 24, 98 58 L98 106 Z" fill="#09101f" stroke="#b08d57" stroke-opacity="0.55" stroke-width="1.3" />
    <path d="M20 58 Q60 49 100 58" fill="none" stroke="#b08d57" stroke-opacity="0.5" stroke-width="1.1" />
    <!-- Telescope barrel pointing at stars -->
    <line x1="78" y1="34" x2="112" y2="10" stroke="#b08d57" stroke-width="4.5" stroke-linecap="round" />
    <line x1="78" y1="34" x2="112" y2="10" stroke="#fef3c7" stroke-opacity="0.5" stroke-width="1.2" stroke-linecap="round" />
    <!-- Warm arched window -->
    <circle cx="60" cy="84" r="22" fill="url(#domeGlow)" />
    <path d="M53 106 L53 84 A7 7 0 0 1 67 84 L67 106 Z" fill="#fef3c7" fill-opacity="0.78" />
  </g>

  <!-- Right ECE Workbench / Dish Antenna & Oscilloscope Monitor Silhouette -->
  <g transform="translate(780,180) scale(0.84)">
    <rect x="34" y="42" width="76" height="44" rx="5" fill="#09101f" stroke="#b08d57" stroke-opacity="0.55" stroke-width="1.3" />
    <polyline points="42,64 52,64 57,50 63,78 69,56 75,70 81,64 102,64" fill="none" stroke="#2dd4bf" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
    <!-- Dish antenna -->
    <path d="M12 52 Q2 32 22 18" fill="none" stroke="#b08d57" stroke-width="2.2" stroke-linecap="round" />
    <line x1="12" y1="38" x2="26" y2="28" stroke="#2dd4bf" stroke-width="1.2" />
    <circle cx="27" cy="27" r="2" fill="#86efac" class="tw1" />
    <path d="M6 102 L14 48 M20 102 L14 48 M54 102 L72 86 L90 102" fill="none" stroke="#b08d57" stroke-opacity="0.5" stroke-width="1.3" />
  </g>

  <!-- Distant mountain silhouette & ECE Signal Waveform Horizon -->
  <path d="M0 270 Q130 242 260 264 T520 258 T740 266 T900 252 L900 296 L0 296 Z" fill="#080d1a" fill-opacity="0.92" />
  <path d="M16 272 C120 272, 175 254, 235 272 C295 290, 345 250, 415 272 C485 292, 540 250, 605 272 C670 292, 725 256, 780 272 C825 284, 860 264, 884 272" fill="none" stroke="#2dd4bf" stroke-opacity="0.48" stroke-width="1.6" class="wave" />

  <!-- Outer & inner brass frame -->
  <rect x="2" y="2" width="{w-4}" height="{h-4}" rx="15" fill="none" stroke="url(#brassGold)" stroke-width="1.8" />
  <rect x="8" y="8" width="{w-16}" height="{h-16}" rx="11" fill="none" stroke="#b08d57" stroke-opacity="0.28" stroke-width="0.9" />

  <!-- Center serif lettering & brass ornament -->
  <g>{title}</g>
  <!-- Left & right waveform tick ornaments flanking the name -->
  <polyline points="148,118 168,118 174,108 180,128 186,112 192,122 198,118 218,118" fill="none" stroke="#b08d57" stroke-opacity="0.65" stroke-width="1.3" />
  <polyline points="682,118 702,118 708,108 714,128 720,112 726,122 732,118 752,118" fill="none" stroke="#b08d57" stroke-opacity="0.65" stroke-width="1.3" />
  <line x1="225" y1="150" x2="675" y2="150" stroke="url(#brassGold)" stroke-opacity="0.65" stroke-width="1.2" />
  <g>{role}</g>

  <!-- Location / degree pill -->
  <rect x="{pill_x:.1f}" y="197" width="{pill_w:.1f}" height="34" rx="17" fill="#0b1529" fill-opacity="0.9" stroke="#b08d57" stroke-opacity="0.72" stroke-width="1.1" />
  <g>{pill_txt}</g>
</svg>
'''
    (ASSETS / "hero.svg").write_text(svg, encoding="utf-8")


def build_section_divider(fp: FontPack, filename: str, number: str, title: str, subtitle: str) -> None:
    reg = GlyphRegistry(fp)
    w, h = 680, 56
    num_p = reg.render_text("mono_bold", number, 18, 29, 14.5, "#2dd4bf", tracking=0.8)
    title_p = reg.render_text("serif", title, 64, 32, 26.5, "#fef3c7", tracking=0.8)
    sub_p = reg.render_text("sans", subtitle, w - 18, 31, 15.2, "#d4b47c", align="right")
    title_end = 64 + fp.text_width("serif", title, 26.5, tracking=0.8) + 16
    sub_start = w - 18 - fp.text_width("sans", subtitle, 15.2) - 16
    line_svg = ""
    if sub_start > title_end + 18:
        line_svg = f'<line x1="{title_end:.1f}" y1="25" x2="{sub_start:.1f}" y2="25" stroke="#b08d57" stroke-opacity="0.52" stroke-width="1.1" />'

    aria_sec = html.escape(title, quote=True)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria_sec}">
  <defs>{reg.defs_xml()}</defs>
  <rect width="{w}" height="{h}" rx="10" fill="#0b1324" fill-opacity="0.88" />
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="9" fill="none" stroke="#b08d57" stroke-opacity="0.38" stroke-width="1" />
  <circle cx="50" cy="25" r="3" fill="#86efac" />
  <g>{num_p}{title_p}{sub_p}</g>
  {line_svg}
  <line x1="18" y1="46" x2="{w-18}" y2="46" stroke="#2dd4bf" stroke-opacity="0.22" stroke-width="1" />
</svg>
'''
    (ASSETS / filename).write_text(svg, encoding="utf-8")


def build_about_and_focus(fp: FontPack) -> None:
    # Card 1: About Me (440x254 -> renders huge & crisp on mobile!)
    w, h = 440, 254
    reg = GlyphRegistry(fp)
    ey = reg.render_text("mono_bold", "01 // THE OBSERVER", 26, 36, 13.0, "#d4b47c", tracking=1.0)
    hd = reg.render_text("serif", "About Me", 26, 67, 25.0, "#fef3c7", tracking=0.5)
    b1 = reg.render_text("sans", "3rd-year B.E. ECE student at V.S.B. Engineering", 26, 108, 15.4, "#f1ede0")
    b2 = reg.render_text("sans", "College, Karur (CGPA 8.11/10).", 26, 130, 15.4, "#f1ede0")
    b3 = reg.render_text("sans", "Building AI agents, full-stack systems, and", 26, 162, 15.4, "#d7e2ee")
    b4 = reg.render_text("sans", "embedded hardware — solo and zero budget.", 26, 184, 15.4, "#d7e2ee")

    pills = [("ECE · 2024–2028", "#2dd4bf"), ("AI · Web · Embedded", "#86efac"), ("Solo Builder", "#fef3c7")]
    pill_svg = []
    px = 26.0
    for label, col in pills:
        pw = fp.text_width("mono", label, 12.2) + 22
        pill_svg.append(
            f'<rect x="{px:.1f}" y="206" width="{pw:.1f}" height="27" rx="13.5" fill="#131f3b" stroke="{col}" stroke-opacity="0.55" stroke-width="1"/>'
        )
        pill_svg.append(reg.render_text("mono", label, px + pw / 2, 223.5, 12.2, col, align="center"))
        px += pw + 10

    about_svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="About Me">
{brass_card_shell(w, h, "abBg", "abGlow", "#2dd4bf")}
    {reg.defs_xml()}
  </defs>
{brass_frame_rects(w, h, "abBg", "abGlow")}
  <g fill="none" stroke="#8b7bd8" stroke-opacity="0.16" stroke-width="1.1">
    <circle cx="385" cy="48" r="52" /><circle cx="385" cy="48" r="88" />
  </g>
  <line x1="26" y1="80" x2="112" y2="80" stroke="#b08d57" stroke-width="2" stroke-linecap="round" />
  <g>{ey}{hd}{b1}{b2}{b3}{b4}</g>
  {''.join(pill_svg)}
</svg>
'''
    (ASSETS / "about.svg").write_text(about_svg, encoding="utf-8")

    # Card 2: Currently Working On (440x254)
    reg2 = GlyphRegistry(fp)
    ey2 = reg2.render_text("mono_bold", "02 // LIVE TELEMETRY", 26, 36, 13.0, "#2dd4bf", tracking=1.0)
    hd2 = reg2.render_text("serif", "Working On Now", 26, 67, 25.0, "#fef3c7", tracking=0.5)

    items = [
        ("Autonomous Agents & Crash Testing", "Built PowerCut (Night Shift) & Twiggy Genie MCP", "#2dd4bf", 107),
        ("CloudSec Monitor · Infosys 7.0", "Team Lead · Completed (Java, Spring Boot, React)", "#86efac", 155),
        ("Java, Systems & IEEE Prep", "Advancing backend reliability, DSA & paper writing", "#fef3c7", 203),
    ]
    item_svg = []
    for title, sub, dot_col, y in items:
        item_svg.append(f'<circle cx="33" cy="{y-4}" r="4.5" fill="{dot_col}" />')
        item_svg.append(reg2.render_text("sans_bold", title, 48, y, 15.6, "#fef3c7"))
        item_svg.append(reg2.render_text("sans", sub, 48, y + 20, 13.8, "#cbd5e1"))

    focus_svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Working On Now">
{brass_card_shell(w, h, "fcBg", "fcGlow", "#8b7bd8")}
    {reg2.defs_xml()}
  </defs>
{brass_frame_rects(w, h, "fcBg", "fcGlow")}
  <path d="M270 238 Q305 224 335 238 T395 238 T425 234" fill="none" stroke="#2dd4bf" stroke-opacity="0.28" stroke-width="1.4" />
  <line x1="26" y1="80" x2="112" y2="80" stroke="#2dd4bf" stroke-width="2" stroke-linecap="round" />
  <g>{ey2}{hd2}</g>
  {''.join(item_svg)}
</svg>
'''
    (ASSETS / "focus.svg").write_text(focus_svg, encoding="utf-8")


def build_project_card(
    fp: FontPack,
    filename: str,
    idx_label: str,
    name: str,
    tagline: str,
    tags: list[str],
    accent: str,
) -> None:
    w, h = 440, 146
    reg = GlyphRegistry(fp)
    idx_p = reg.render_text("mono_bold", idx_label, 24, 33, 12.2, accent, tracking=0.8)
    arrow_p = reg.render_text("mono", "REPO ->", w - 24, 33, 11.8, "#d4b47c", align="right")
    title_p = reg.render_text("serif", name, 24, 66, 23.0, "#fef3c7", tracking=0.4)
    sub_p = reg.render_text("sans", tagline, 24, 91, 14.5, "#cbd5e1")

    tag_svg = []
    tx = 24.0
    for tag in tags:
        tw = fp.text_width("mono", tag, 11.8) + 18
        if tx + tw > w - 20:
            break
        tag_svg.append(
            f'<rect x="{tx:.1f}" y="106" width="{tw:.1f}" height="24" rx="6" fill="#131f3b" stroke="#b08d57" stroke-opacity="0.48" stroke-width="0.9"/>'
        )
        tag_svg.append(reg.render_text("mono", tag, tx + tw / 2, 122, 11.8, "#86efac", align="center"))
        tx += tw + 7

    aria = html.escape(f"{name} — {', '.join(tags)}", quote=True)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria}">
{brass_card_shell(w, h, "pjBg", "pjGlow", accent)}
    {reg.defs_xml()}
  </defs>
{brass_frame_rects(w, h, "pjBg", "pjGlow")}
  <!-- Small constellation icon top-right -->
  <g stroke="{accent}" stroke-opacity="0.45" stroke-width="1" fill="none">
    <polyline points="352,25 368,18 380,29" />
    <circle cx="352" cy="25" r="1.8" fill="{accent}" />
    <circle cx="368" cy="18" r="1.8" fill="#fef3c7" />
    <circle cx="380" cy="29" r="1.8" fill="{accent}" />
  </g>
  <g>{idx_p}{arrow_p}{title_p}{sub_p}</g>
  {''.join(tag_svg)}
</svg>
'''
    (ASSETS / filename).write_text(svg, encoding="utf-8")


def build_skill_card(
    fp: FontPack,
    filename: str,
    eyebrow: str,
    heading: str,
    pills_rows: list[list[str]],
    accent: str,
) -> None:
    w, h = 440, 174
    reg = GlyphRegistry(fp)
    ey = reg.render_text("mono_bold", eyebrow, 24, 34, 12.2, "#d4b47c", tracking=0.8)
    hd = reg.render_text("serif", heading, 24, 65, 22.0, "#fef3c7", tracking=0.4)

    pill_svg = []
    ry = 86.0
    for row in pills_rows:
        tx = 24.0
        for tag in row:
            tw = fp.text_width("mono", tag, 12.4) + 20
            pill_svg.append(
                f'<rect x="{tx:.1f}" y="{ry:.1f}" width="{tw:.1f}" height="27" rx="7" fill="#13203d" stroke="{accent}" stroke-opacity="0.52" stroke-width="1"/>'
            )
            pill_svg.append(reg.render_text("mono", tag, tx + tw / 2, ry + 18.0, 12.4, "#fef3c7", align="center"))
            tx += tw + 8
        ry += 35.0

    aria = html.escape(heading, quote=True)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria}">
{brass_card_shell(w, h, "skBg", "skGlow", accent)}
    {reg.defs_xml()}
  </defs>
{brass_frame_rects(w, h, "skBg", "skGlow")}
  <line x1="24" y1="75" x2="96" y2="75" stroke="{accent}" stroke-opacity="0.7" stroke-width="1.8" stroke-linecap="round" />
  <g>{ey}{hd}</g>
  {''.join(pill_svg)}
</svg>
'''
    (ASSETS / filename).write_text(svg, encoding="utf-8")


def build_achievement_cards(fp: FontPack) -> None:
    w, h = 440, 232

    def make_ach(filename: str, eyebrow: str, heading: str, entries: list[tuple[str, str, str]], accent: str) -> None:
        reg = GlyphRegistry(fp)
        ey = reg.render_text("mono_bold", eyebrow, 24, 34, 12.2, accent, tracking=0.8)
        hd = reg.render_text("serif", heading, 24, 65, 22.0, "#fef3c7", tracking=0.4)
        rows = []
        y = 102
        for title, sub, star_col in entries:
            rows.append(
                f'<polygon points="31,{y-10} 33,{y-5} 38,{y-5} 34,{y-2} 35.5,{y+3} 31,{y} 26.5,{y+3} 28,{y-2} 24,{y-5} 29,{y-5}" fill="{star_col}" />'
            )
            rows.append(reg.render_text("sans_bold", title, 46, y, 15.0, "#fef3c7"))
            rows.append(reg.render_text("sans", sub, 46, y + 18, 13.4, "#cbd5e1"))
            y += 42
        aria = html.escape(heading, quote=True)
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria}">
{brass_card_shell(w, h, "acBg", "acGlow", accent)}
    {reg.defs_xml()}
  </defs>
{brass_frame_rects(w, h, "acBg", "acGlow")}
  <line x1="24" y1="76" x2="96" y2="76" stroke="#b08d57" stroke-width="1.8" stroke-linecap="round" />
  <g>{ey}{hd}</g>
  {''.join(rows)}
</svg>
'''
        (ASSETS / filename).write_text(svg, encoding="utf-8")

    make_ach(
        "ach-competitions.svg",
        "HONORS // NATIONAL & CAMPUS",
        "Competitions & Research",
        [
            ("Top 108 of 7,500+ Teams", "Tata Technologies InnoVent-27 (EdgeSafe AI PoC)", "#86efac"),
            ("3rd Place — Paper Presentation", "INNOVISION 2026 · V.S.B. Engineering College", "#fef3c7"),
            ("Selected · Internal Round", "Smart India Hackathon 2026", "#2dd4bf"),
        ],
        "#fef3c7",
    )
    make_ach(
        "ach-internships.svg",
        "EXPERIENCE // FIELD SIGNALS",
        "Internships & Hackathons",
        [
            ("Zonal Round Participant", "Women Who Master 2026 · Logitech × Aspire For Her", "#8b7bd8"),
            ("Team Lead · Completed", "Infosys Springboard 7.0 (CloudSec Monitor · Java)", "#2dd4bf"),
            ("Pega (60h) & Krish Tec Intern", "Enterprise Automation & IoT Design (Coimbatore)", "#86efac"),
        ],
        "#2dd4bf",
    )


def build_contact_buttons_and_footer(fp: FontPack) -> None:
    buttons = [
        ("btn-github.svg", "GITHUB", "DHANUSHKA104", "#2dd4bf"),
        ("btn-linkedin.svg", "LINKEDIN", "dhanushka-k-s", "#8b7bd8"),
        ("btn-email.svg", "EMAIL", "dhanushka1042007@gmail.com", "#86efac"),
    ]
    for fn, label, value, accent in buttons:
        w = 278 if fn == "btn-email.svg" else 224
        h = 72
        reg = GlyphRegistry(fp)
        lp = reg.render_text("mono_bold", label, 26, 27, 11.4, "#d4b47c", tracking=1.1)
        vp = reg.render_text("sans_bold", value, 26, 51, 14.8, "#fef3c7")
        aria = html.escape(f"{label}: {value}", quote=True)
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria}">
{brass_card_shell(w, h, "btBg", "btGlow", accent)}
    {reg.defs_xml()}
  </defs>
{brass_frame_rects(w, h, "btBg", "btGlow")}
  <circle cx="{w-22}" cy="22" r="3.8" fill="{accent}" />
  <g>{lp}{vp}</g>
</svg>
'''
        (ASSETS / fn).write_text(svg, encoding="utf-8")

    # Footer wave banner
    w, h = 680, 68
    reg = GlyphRegistry(fp)
    ft = reg.render_text(
        "serif",
        "Ship small. Measure honestly. Keep tuning the signal.",
        w / 2,
        35,
        20.0,
        "#fef3c7",
        align="center",
        opacity=0.92,
    )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Observatory Footer">
  <defs>{reg.defs_xml()}</defs>
  <rect width="{w}" height="{h}" rx="12" fill="#0b1324" />
  <rect x="1.2" y="1.2" width="{w-2.4:.1f}" height="{h-2.4:.1f}" rx="11" fill="none" stroke="#b08d57" stroke-opacity="0.4" stroke-width="1.2" />
  <path d="M24 52 C110 52, 165 40, 210 52 C255 64, 300 40, 345 52 C390 64, 445 40, 490 52 C535 64, 590 40, 656 52" fill="none" stroke="#2dd4bf" stroke-opacity="0.34" stroke-width="1.4" />
  <g>{ft}</g>
</svg>
'''
    (ASSETS / "footer.svg").write_text(svg, encoding="utf-8")


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    fp = FontPack()
    export_greeting_glyphs(fp)
    build_hero(fp)
    build_about_and_focus(fp)

    build_section_divider(fp, "sec-projects.svg", "03", "Observatory Builds", "Selected public repositories")
    build_section_divider(fp, "sec-skills.svg", "04", "The Instrument Bay", "Verified skills across work & repos")
    build_section_divider(fp, "sec-achievements.svg", "05", "Signals & Honors", "Strongest milestones")
    build_section_divider(fp, "sec-contact.svg", "06", "Transmit Signal", "Connect & collaborate")

    projects = [
        ("proj-powercut.svg", "01 // CRASH CONSISTENCY", "PowerCut", "Autonomous SIGKILL crash-testing & repair crew", ["Node.js", "SQLite", "Omega", "Tirion", "SonarQube"], "#2dd4bf"),
        ("proj-twiggy.svg", "02 // MCP AI AGENT", "Twiggy Genie", "Guardrail-enforced food ordering over MCP", ["Python", "FastAPI", "MCP", "Gemini", "React", "SQLite"], "#86efac"),
        ("proj-cloudsec.svg", "03 // INFOSYS 7.0 · COMPLETED", "CloudSec Monitor", "Security telemetry, RBAC & incident response", ["Java 17", "Spring Boot", "React", "TypeScript", "PostgreSQL"], "#8b7bd8"),
        ("proj-memoryverse.svg", "04 // KNOWLEDGE GRAPH", "MemoryVerse AI", "AI personal career knowledge graph system", ["React", "FastAPI", "Gemini", "ChromaDB", "SQLite"], "#fef3c7"),
        ("proj-classorbit.svg", "05 // ACADEMIC UI", "ClassOrbit", "AI-powered academic resource & timetable planner", ["React 19", "Vite", "JavaScript", "Tailwind CSS"], "#2dd4bf"),
        ("proj-careermind.svg", "06 // GUIDANCE AGENT", "DKS-CareerMind-AI", "Student career guidance & resume matching", ["Python", "Streamlit", "AI"], "#86efac"),
        ("proj-gmire.svg", "07 // PREDICTIVE ML", "GMIRE", "Infrastructure pipeline failure prediction", ["Python", "Machine Learning"], "#8b7bd8"),
    ]
    for fn, idx_l, nm, tagl, tgs, acc in projects:
        build_project_card(fp, fn, idx_l, nm, tagl, tgs, acc)

    build_skill_card(
        fp,
        "skill-ece.svg",
        "BAY 01 // EMBEDDED & ECE",
        "Hardware & IoT",
        [["Arduino", "ESP32", "C", "IoT Testing"], ["MQ-2 · Flame · SIM800L", "Sensors"]],
        "#2dd4bf",
    )
    build_skill_card(
        fp,
        "skill-backend.svg",
        "BAY 02 // BACKEND & AGENTS",
        "Servers & Protocols",
        [["Java", "Spring Boot", "Python", "FastAPI"], ["Node.js", "MCP", "Omega", "Tirion", "REST"]],
        "#8b7bd8",
    )
    build_skill_card(
        fp,
        "skill-frontend.svg",
        "BAY 03 // FRONTEND & UI",
        "Interfaces",
        [["React", "TypeScript", "JavaScript", "Vite"], ["Tailwind CSS", "Streamlit", "HTML5 / CSS3"]],
        "#86efac",
    )
    build_skill_card(
        fp,
        "skill-data.svg",
        "BAY 04 // AI, DATA & QUALITY",
        "Storage & Reliability",
        [["Gemini API", "ChromaDB", "SQLite", "PostgreSQL"], ["Docker", "SonarQube Cloud", "Git / Actions"]],
        "#fef3c7",
    )

    build_achievement_cards(fp)
    build_contact_buttons_and_footer(fp)
    print(f"Generated observatory SVG assets in {ASSETS}")


if __name__ == "__main__":
    main()
