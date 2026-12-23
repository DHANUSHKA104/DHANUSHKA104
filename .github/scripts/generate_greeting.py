import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse

ROOT = Path(__file__).resolve().parents[2]
GLYPHS_PATH = Path(__file__).resolve().parent / "greeting_glyphs.json"
OUT_PATH = ROOT / "assets" / "greeting.svg"


def select_ist_greeting(now_ist: datetime | None = None, override_period: str | None = None) -> tuple[str, str]:
    if override_period:
        period = override_period.lower()
    else:
        dt = now_ist or datetime.now(ZoneInfo("Asia/Kolkata"))
        hour = dt.hour
        if 5 <= hour < 12:
            period = "morning"
        elif 12 <= hour < 17:
            period = "afternoon"
        else:
            period = "evening"

    mapping = {
        "morning": ("Good morning, traveller.", "IST · DAWN WATCH"),
        "afternoon": ("Good afternoon, traveller.", "IST · SOLAR TRANSIT"),
        "evening": ("Good evening, traveller.", "IST · NIGHT WATCH"),
    }
    if period not in mapping:
        raise ValueError(f"Unsupported period: {period}")
    return mapping[period]


def render_greeting_svg(period: str | None = None) -> tuple[str, str]:
    data = json.loads(GLYPHS_PATH.read_text(encoding="utf-8"))
    upm = data["unitsPerEm"]
    glyphs = data["glyphs"]

    line1, watch_label = select_ist_greeting(override_period=period)
    lines = [
        line1,
        "I'm Dhanushka.",
        "Welcome to my observatory.",
    ]

    # Layout metrics inside viewBox="0 0 580 172" (large & crisp on desktop + mobile)
    w, h = 580, 172
    x0 = 32.0
    line_ys = [73.0, 109.0, 145.0]
    font_size = 24.0
    scale = font_size / upm
    dt = 0.08  # 80ms per letter
    pause_between = 1.50
    hold_end = 2.80
    reset_gap = 0.25

    # Compute exact timing schedule
    t = 0.16
    char_timings = []  # (line_idx, char_idx, x_before, x_after, t_appear)
    cursor_steps = []  # (t_at, x_px, y_px)

    for li, text in enumerate(lines):
        y_baseline = line_ys[li]
        y_cursor = y_baseline - 17.0
        cx = x0
        cursor_steps.append((t, cx, y_cursor))
        for ci, ch in enumerate(text):
            g = glyphs[ch]
            adv = g["advance"] * scale
            char_timings.append((li, ci, ch, cx, y_baseline, t))
            cx += adv
            t_next = t + dt
            cursor_steps.append((t_next, cx, y_cursor))
            t = t_next
        if li < len(lines) - 1:
            t += pause_between

    final_x = cursor_steps[-1][1]
    final_y = cursor_steps[-1][2]
    total_dur = t + hold_end + reset_gap
    p_reset = ((total_dur - reset_gap) / total_dur) * 100.0
    p_clear = min(99.8, p_reset + 0.05)

    # Deduplicate glyphs needed in <defs>
    used_chars = sorted(set("".join(lines) + watch_label + "OBSERVATORY TERMINAL"))
    defs_paths = []
    char_id_map = {}
    for idx, ch in enumerate(used_chars):
        cid = f"gc{idx}"
        char_id_map[ch] = cid
        d = glyphs[ch]["d"]
        if d:
            defs_paths.append(f'<path id="{cid}" d="{d}"/>')

    # Build CSS keyframes for each letter and cursor position
    css_rules = [
        f".ch {{ opacity: 0; animation-duration: {total_dur:.2f}s; animation-iteration-count: infinite; animation-timing-function: steps(1, end); }}",
        f".cpos {{ animation: curMove {total_dur:.2f}s steps(1, end) infinite; }}",
        ".cblink { animation: curBlink 0.9s steps(1, end) infinite; }",
        "@keyframes curBlink { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0.08; } }",
        "@keyframes pulseDot { 0%, 100% { opacity: 0.45; } 50% { opacity: 1; } }",
        ".pdot { animation: pulseDot 2.6s ease-in-out infinite; }",
    ]

    char_uses = []
    for li, ci, ch, cx, cy, t_app in char_timings:
        p_on = (t_app / total_dur) * 100.0
        cls = f"c_{li}_{ci}"
        kf = f"k_{li}_{ci}"
        css_rules.append(
            f"@keyframes {kf} {{ 0% {{ opacity: 0; }} {p_on:.2f}% {{ opacity: 1; }} {p_reset:.2f}% {{ opacity: 0; }} 100% {{ opacity: 0; }} }}"
        )
        css_rules.append(f".{cls} {{ animation-name: {kf}; }}")
        if glyphs[ch]["d"]:
            fill = "#fef3c7" if li != 1 else "#2dd4bf"
            if li == 2:
                fill = "#d9f9ec"
            char_uses.append(
                f'<use href="#{char_id_map[ch]}" class="ch {cls}" fill="{fill}" transform="translate({cx:.2f},{cy:.2f}) scale({scale:.6f},-{scale:.6f})"/>'
            )

    # Cursor keyframes
    cur_kf_parts = [f"0% {{ transform: translate({x0:.2f}px, {line_ys[0]-17.0:.2f}px); }}"]
    for t_at, cx, cy in cursor_steps:
        pct = (t_at / total_dur) * 100.0
        cur_kf_parts.append(f"{pct:.2f}% {{ transform: translate({cx:.2f}px, {cy:.2f}px); }}")
    cur_kf_parts.append(f"{p_clear:.2f}% {{ transform: translate({x0:.2f}px, {line_ys[0]-17.0:.2f}px); }}")
    cur_kf_parts.append(f"100% {{ transform: translate({x0:.2f}px, {line_ys[0]-17.0:.2f}px); }}")
    css_rules.append("@keyframes curMove {\n      " + "\n      ".join(cur_kf_parts) + "\n    }")

    # Reduced motion rule: immediately reveal entire 3-line greeting cleanly
    css_rules.append(
        "@media (prefers-reduced-motion: reduce) {\n"
        "      .ch { animation: none !important; opacity: 1 !important; }\n"
        f"      .cpos {{ animation: none !important; transform: translate({final_x:.2f}px, {final_y:.2f}px) !important; }}\n"
        "      .cblink, .pdot { animation: none !important; opacity: 0.75 !important; }\n"
        "    }"
    )

    # Render static small header label glyphs (non-animated, pure paths)
    label_uses = []
    label_scale = 11.5 / upm
    lx = w - 26.0
    for ch in reversed(watch_label):
        g = glyphs[ch]
        lx -= g["advance"] * label_scale
        if g["d"]:
            label_uses.append(
                f'<use href="#{char_id_map[ch]}" fill="#d4b47c" transform="translate({lx:.2f},31.00) scale({label_scale:.6f},-{label_scale:.6f})"/>'
            )

    prefix_uses = []
    px = 48.0
    prefix_scale = 11.5 / upm
    for ch in "OBSERVATORY TERMINAL":
        g = glyphs[ch]
        if g["d"]:
            prefix_uses.append(
                f'<use href="#{char_id_map[ch]}" fill="#86efac" fill-opacity="0.88" transform="translate({px:.2f},31.00) scale({prefix_scale:.6f},-{prefix_scale:.6f})"/>'
            )
        px += g["advance"] * prefix_scale

    aria = html.escape(f"{line1} I'm Dhanushka. Welcome to my observatory.", quote=True)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{aria}">
  <defs>
    <linearGradient id="termBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0b1324" />
      <stop offset="55%" stop-color="#0f172a" />
      <stop offset="100%" stop-color="#131d36" />
    </linearGradient>
    <linearGradient id="brassRim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#b08d57" />
      <stop offset="50%" stop-color="#e4c98e" />
      <stop offset="100%" stop-color="#8c6d3f" />
    </linearGradient>
    <radialGradient id="termGlow" cx="18%" cy="22%" r="75%">
      <stop offset="0%" stop-color="#2dd4bf" stop-opacity="0.12" />
      <stop offset="55%" stop-color="#8b7bd8" stop-opacity="0.06" />
      <stop offset="100%" stop-color="#0f172a" stop-opacity="0" />
    </radialGradient>
    {''.join(defs_paths)}
    <style>
    {chr(10).join("    " + r for r in css_rules)}
    </style>
  </defs>

  <!-- Softly glowing brass-framed card -->
  <rect width="{w}" height="{h}" rx="14" fill="url(#termBg)" />
  <rect width="{w}" height="{h}" rx="14" fill="url(#termGlow)" />
  <rect x="2" y="2" width="{w-4}" height="{h-4}" rx="12" fill="none" stroke="url(#brassRim)" stroke-width="1.6" />
  <rect x="7" y="7" width="{w-14}" height="{h-14}" rx="9" fill="none" stroke="#b08d57" stroke-opacity="0.32" stroke-width="0.9" />

  <!-- Brass corner finials -->
  <path d="M14 22 L14 14 L22 14 M{w-22} 14 L{w-14} 14 L{w-14} 22 M14 {h-22} L14 {h-14} L22 {h-14} M{w-22} {h-14} L{w-14} {h-14} L{w-14} {h-22}" fill="none" stroke="#fef3c7" stroke-opacity="0.5" stroke-width="1.2" />

  <!-- Subtle header rule & signal pulse -->
  <circle cx="34" cy="27.5" r="4" fill="#2dd4bf" class="pdot" />
  <g>{''.join(prefix_uses)}</g>
  <g>{''.join(label_uses)}</g>
  <line x1="22" y1="42" x2="{w-22}" y2="42" stroke="#b08d57" stroke-opacity="0.35" stroke-width="1" />

  <!-- Decorative right-side celestial compass & faint horizon waveform -->
  <g fill="none" stroke="#8b7bd8" stroke-opacity="0.22" stroke-width="1">
    <circle cx="{w-58}" cy="108" r="34" stroke-dasharray="3 5" />
    <circle cx="{w-58}" cy="108" r="20" stroke="#2dd4bf" stroke-opacity="0.24" />
    <polyline points="{w-82},108 {w-68},108 {w-62},96 {w-56},120 {w-50},102 {w-44},114 {w-34},108" stroke="#2dd4bf" stroke-opacity="0.36" stroke-width="1.2" />
  </g>
  <path d="M22 {h-15} Q 94 {h-21} 144 {h-15} T 266 {h-15} T 388 {h-15} T {w-22} {h-15}" fill="none" stroke="#2dd4bf" stroke-opacity="0.18" stroke-width="1.2" />

  <!-- Animated letter-by-letter greeting paths -->
  <g>{''.join(char_uses)}</g>

  <!-- Blinking stepping cursor -->
  <g class="cpos">
    <rect class="cblink" x="1" y="0" width="2.8" height="23" rx="1" fill="#2dd4bf" />
  </g>
</svg>
'''
    return svg, line1


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate IST observatory greeting SVG.")
    parser.add_argument("--period", choices=["morning", "afternoon", "evening"], default=None)
    args = parser.parse_args()
    svg, line1 = render_greeting_svg(period=args.period)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(svg)} bytes) -> {line1}")


if __name__ == "__main__":
    main()
