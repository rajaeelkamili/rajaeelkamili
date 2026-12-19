#!/usr/bin/env python3
"""Build the visual assets (SVG) for the GitHub profile README.

Everything is generated from code: no external image service, no badge farm.
Each SVG embeds only the font subsets it needs and comes in dark and light
variants, selected in the README with <picture>.
"""
from __future__ import annotations

import base64
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"

FONT_SPECS = {
    "sg": ("Space Grotesk", 600, "space-grotesk-latin-600-normal.woff2"),
    "in": ("Inter", 400, "inter-latin-400-normal.woff2"),
    "im": ("Inter", 500, "inter-latin-500-normal.woff2"),
    "dm": ("DM Mono", 400, "dm-mono-latin-400-normal.woff2"),
    "db": ("DM Mono", 500, "dm-mono-latin-500-normal.woff2"),
}

URLS = {
    "portfolio": "https://rajaeelkamili.github.io/portfolio/",
    "linkedin": "https://linkedin.com/in/rajae-elkamili",
    "email": "mailto:elkamilirajae@gmail.com",
    "cv": "https://rajaeelkamili.github.io/portfolio/cv/CV_Rajae_Elkamili_EN.pdf",
    "soundscope_repo": "https://github.com/rajaeelkamili/detection-bruit",
    "soundscope_video": "https://github.com/rajaeelkamili/detection-bruit/releases/download/demo-video-2026-12-19/SoundScope_demo_5min.mp4",
}

DARK = {
    "bg": "#090b0a", "panel": "#0e130f", "panel2": "#131b15",
    "stroke": "#1f2b22", "stroke2": "#2d3e31",
    "text": "#f4f5f2", "muted": "#a4b0a7", "dim": "#75837a",
    "accent": "#a3e635", "accent_soft": "#15210e", "accent_line": "#3b5a1e",
    "accent_fill": "#a3e635", "accent_on": "#0a1206",
    "glow": "#a3e635", "glow_op": "0.16",
    "frame_sw": "1.5",
}

LIGHT = {
    "bg": "#f8faf4", "panel": "#ffffff", "panel2": "#f1f5ea",
    "stroke": "#dde6d4", "stroke2": "#c3d2b6",
    "text": "#0c130d", "muted": "#4e5c52", "dim": "#7e8c82",
    "accent": "#4d7c0f", "accent_soft": "#edf5e0", "accent_line": "#b7d089",
    "accent_fill": "#3f6212", "accent_on": "#f8faf4",
    "glow": "#84cc16", "glow_op": "0.14",
    "frame_sw": "1.5",
}

THEMES = (("dark", DARK), ("light", LIGHT))

BASE_CSS = """
.sg{font-family:'Space Grotesk';font-weight:600}
.in{font-family:'Inter';font-weight:400}
.im{font-family:'Inter';font-weight:500}
.dm{font-family:'DM Mono';font-weight:400}
.db{font-family:'DM Mono';font-weight:500}
.pulse{animation:pulse 1.9s ease-in-out infinite}
.flow{animation:dash 2.8s linear infinite}
.flowr{animation:dashr 2.8s linear infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.22}}
@keyframes dash{to{stroke-dashoffset:-24}}
@keyframes dashr{to{stroke-dashoffset:24}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

_font_cache: dict[str, str] = {}


def font_face(key: str) -> str:
    if key not in _font_cache:
        family, weight, filename = FONT_SPECS[key]
        data = base64.b64encode((FONTS / filename).read_bytes()).decode("ascii")
        _font_cache[key] = (
            "@font-face{font-family:'%s';font-style:normal;font-weight:%d;"
            "src:url(data:font/woff2;base64,%s) format('woff2');}"
            % (family, weight, data)
        )
    return _font_cache[key]


def style_block(keys: list[str]) -> str:
    seen: list[str] = []
    for k in keys:
        if k not in seen:
            seen.append(k)
    return "<style>" + "".join(font_face(k) for k in seen) + BASE_CSS + "</style>"


def t(x, y, s, cls, size, fill, anchor="start", ls=None, opacity=None):
    attrs = [
        f'x="{x}"', f'y="{y}"', f'class="{cls}"', f'font-size="{size}"',
        f'fill="{fill}"',
    ]
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if ls is not None:
        attrs.append(f'letter-spacing="{ls}"')
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    return "<text " + " ".join(attrs) + ">" + html.escape(s) + "</text>"


def shell(w, h, body, defs, fonts):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}">'
        + style_block(fonts)
        + f"<defs>{defs}</defs>"
        + body
        + "</svg>"
    )


def arrow_right(x, y, color, scale=1.0):
    """Small drawn arrow, baseline aligned on y (vertical centre)."""
    s = scale
    return (
        f'<g stroke="{color}" stroke-width="{2.2 * s:.2f}" stroke-linecap="round" '
        f'stroke-linejoin="round" fill="none">'
        f'<path d="M{x} {y} h{11 * s:.1f}"/>'
        f'<path d="M{x + 7 * s:.1f} {y - 4.2 * s:.1f} l{4.2 * s:.1f} {4.2 * s:.1f} '
        f'l{-4.2 * s:.1f} {4.2 * s:.1f}"/>'
        f"</g>"
    )


def play_triangle(x, y, size, fill):
    return (
        f'<path d="M{x} {y - size * 0.55:.1f} L{x + size:.1f} {y} '
        f'L{x} {y + size * 0.55:.1f} Z" fill="{fill}"/>'
    )


# --------------------------------------------------------------------------- #
# 1. Hero                                                                     #
# --------------------------------------------------------------------------- #
def build_hero(p):
    W, H = 1600, 620
    defs = f"""
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{p['glow']}" stop-opacity="{p['glow_op']}"/>
      <stop offset="100%" stop-color="{p['glow']}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dots" width="30" height="30" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1.25" fill="{p['stroke2']}" opacity="0.55"/>
    </pattern>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
    """
    b = ['<g clip-path="url(#card)">']
    b.append(f'<rect width="{W}" height="{H}" fill="{p["bg"]}"/>')
    b.append(f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity="0.5"/>')
    b.append(f'<circle cx="1330" cy="300" r="480" fill="url(#glow)"/>')
    b.append("</g>")
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="27.25" '
        f'fill="none" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # ---- top bar
    b.append(f'<rect x="64" y="38" width="34" height="34" rx="9" fill="{p["accent_fill"]}"/>')
    b.append(t(81, 62, "R", "sg", 21, p["accent_on"], "middle"))
    b.append(t(112, 62, "RAJAE ELKAMILI", "sg", 21, p["text"], ls=2.6))
    b.append(t(362, 62, "/ AI · ML ENGINEERING", "dm", 17, p["dim"], ls=1.6))

    pill_label = "OPEN TO PFE · FROM FEB 2027"
    pill_w = round(len(pill_label) * 10.5 + 66)
    pill_x = 1536 - pill_w
    b.append(
        f'<rect x="{pill_x}" y="35" width="{pill_w}" height="42" rx="21" '
        f'fill="{p["accent_soft"]}" stroke="{p["accent_line"]}" stroke-width="1.5"/>'
    )
    b.append(
        f'<circle cx="{pill_x + 25}" cy="56" r="4.5" fill="{p["accent"]}" class="pulse"/>'
    )
    b.append(t(pill_x + 40, 62, pill_label, "dm", 16.5, p["accent"], ls=1.1))

    # ---- headline
    b.append(t(62, 214, "I build AI systems", "sg", 98, p["text"], ls=-2.6))
    b.append(t(62, 316, "that work in the", "sg", 98, p["text"], ls=-2.6))
    b.append(t(62, 418, "real world.", "sg", 98, p["accent"], ls=-2.6))

    # ---- subline
    b.append(
        t(64, 482, "Final-year engineering student — agentic AI, RAG & applied machine learning.",
          "in", 26, p["muted"])
    )
    b.append(
        t(64, 518, "From a notebook idea to a deployed, tested system. Based in El Jadida, Morocco.",
          "in", 26, p["muted"])
    )

    # ---- diagram panel
    b.append(
        f'<rect x="1112" y="104" width="424" height="456" rx="22" '
        f'fill="{p["panel2"]}" stroke="{p["stroke"]}" stroke-width="1.5"/>'
    )
    b.append(t(1140, 146, "FIG. 01 / AGENT LOOP", "dm", 15, p["dim"], ls=1.2))
    b.append(t(1508, 146, "LOCAL · TESTED", "db", 15, p["accent"], "end", ls=0.8))
    b.append(f'<line x1="1140" y1="166" x2="1508" y2="166" stroke="{p["stroke"]}" stroke-width="1.5"/>')

    # agent node
    b.append(
        f'<rect x="1210" y="184" width="228" height="78" rx="14" '
        f'fill="{p["panel"]}" stroke="{p["stroke2"]}" stroke-width="1.5"/>'
    )
    b.append(t(1324, 219, "AGENT", "sg", 27, p["text"], "middle", ls=1.8))
    b.append(t(1324, 244, "plans · calls tools", "dm", 16, p["muted"], "middle"))

    # three satellites
    boxes = [(1140, "RETRIEVE", 1196), (1268, "ACT", 1324), (1396, "VERIFY", 1452)]
    for bx, label, cx in boxes:
        b.append(
            f'<rect x="{bx}" y="304" width="112" height="58" rx="12" '
            f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="1.5"/>'
        )
        b.append(t(cx, 339, label, "db", 17, p["text"], "middle", ls=0.8))

    # connectors agent -> satellites
    con = (
        'fill="none" stroke="{}" stroke-width="2" stroke-dasharray="6 6" class="flow" opacity="0.8"'
    ).format(p["accent"])
    b.append(f'<path d="M1324 262 V282 H1196 V304" {con}/>')
    b.append(f'<path d="M1324 262 V304" {con}/>')
    b.append(f'<path d="M1324 262 V282 H1452 V304" {con}/>')

    # satellites -> ship
    b.append(
        f'<rect x="1196" y="414" width="256" height="58" rx="14" fill="{p["accent_fill"]}"/>'
    )
    b.append(t(1324, 450, "SHIP · TESTED", "sg", 21, p["accent_on"], "middle", ls=1.6))
    con2 = (
        'fill="none" stroke="{}" stroke-width="2" stroke-dasharray="6 6" class="flowr" opacity="0.55"'
    ).format(p["accent"])
    b.append(f'<path d="M1196 362 V388 H1324 V414" {con2}/>')
    b.append(f'<path d="M1324 362 V414" {con2}/>')
    b.append(f'<path d="M1452 362 V388 H1324 V414" {con2}/>')

    b.append(t(1324, 528, "EVALUATE · SHIP · LEARN", "dm", 15, p["dim"], "middle", ls=2.0))

    return shell(W, H, "".join(b), defs, ["sg", "in", "dm", "db"])


# --------------------------------------------------------------------------- #
# 2. Stats band                                                               #
# --------------------------------------------------------------------------- #
def build_stats(p):
    W, H = 1600, 158
    defs = ""
    b = [
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="24" '
        f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    ]
    stats = [
        ("26", "PROJECTS BUILT"),
        ("2", "INDUSTRY INTERNSHIPS"),
        ("196", "TESTS ON FLAGSHIP · 5 CI JOBS"),
        ("13", "AWS · GOOGLE CLOUD · CISCO CERTS"),
    ]
    cw = W / 4
    for i, (num, label) in enumerate(stats):
        cx = cw * i + cw / 2
        if i:
            x = round(cw * i)
            b.append(
                f'<line x1="{x}" y1="40" x2="{x}" y2="118" stroke="{p["stroke"]}" stroke-width="1.5"/>'
            )
        b.append(t(round(cx), 88, num, "sg", 54, p["text"], "middle", ls=-1.2))
        b.append(t(round(cx), 122, label, "dm", 15.5, p["muted"], "middle", ls=1.4))
    return shell(W, H, "".join(b), defs, ["sg", "dm"])


# --------------------------------------------------------------------------- #
# 3. Link buttons                                                             #
# --------------------------------------------------------------------------- #
BUTTONS = [
    ("portfolio", "PORTFOLIO", URLS["portfolio"], True),
    ("linkedin", "LINKEDIN", URLS["linkedin"], False),
    ("email", "EMAIL", URLS["email"], False),
    ("cv", "CV · PDF", URLS["cv"], False),
]


def button_width(label):
    text_w = len(label) * 12.0 - 1.2
    return round(26 + text_w + 10 + 14 + 24)


def build_button(p, label, primary):
    H = 50
    W = button_width(label)
    fill = p["accent_fill"] if primary else p["panel2"]
    stroke = p["accent_fill"] if primary else p["stroke"]
    ink = p["accent_on"] if primary else p["text"]
    b = [
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="24.25" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>',
        t(26, 31, label, "db", 18, ink, ls=1.2),
        arrow_right(W - 38, 25, ink, 1.0),
    ]
    return shell(W, H, "".join(b), "", ["db"]), W


# --------------------------------------------------------------------------- #
# 4. SoundScope demo banner                                                   #
# --------------------------------------------------------------------------- #
def build_demo(p):
    W, H = 1600, 620
    frame_b64 = base64.b64encode((ASSETS / "source" / "soundscope-frame.jpg").read_bytes()).decode("ascii")
    defs = f"""
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{p['glow']}" stop-opacity="{p['glow_op']}"/>
      <stop offset="100%" stop-color="{p['glow']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
    <clipPath id="frame"><rect x="808" y="104" width="728" height="410" rx="18"/></clipPath>
    """
    b = ['<g clip-path="url(#card)">']
    b.append(f'<rect width="{W}" height="{H}" fill="{p["panel"]}"/>')
    b.append(f'<circle cx="230" cy="420" r="430" fill="url(#glow)"/>')
    b.append("</g>")
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="27.25" '
        f'fill="none" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # left column
    b.append(t(64, 96, "FEATURED BUILD · SOUNDSCOPE · 2026", "db", 18, p["accent"], ls=1.8))
    b.append(t(62, 186, "SoundScope", "sg", 82, p["text"], ls=-2.0))
    b.append(t(64, 236, "Classroom audio analytics, in real time.", "im", 30, p["text"]))
    b.append(t(64, 304, "Which voices? How much noise? Who is really", "in", 25, p["muted"]))
    b.append(t(64, 341, "contributing? One local engine turns raw room", "in", 25, p["muted"]))
    b.append(t(64, 378, "sound into indicators the whole class can read.", "in", 25, p["muted"]))
    b.append(t(64, 438, "196 TESTS · 5 CI JOBS · WHISPER + GMM + FASTAPI", "dm", 18, p["dim"], ls=1.0))
    b.append(t(64, 470, "REACT DASHBOARD · STREAMLIT LAB · ANDROID APK", "dm", 18, p["dim"], ls=1.0))

    # CTA pill
    b.append(f'<rect x="64" y="506" width="372" height="58" rx="29" fill="{p["accent_fill"]}"/>')
    b.append(play_triangle(96, 535, 19, p["accent_on"]))
    b.append(t(128, 542, "WATCH THE 5-MIN DEMO", "db", 19, p["accent_on"], ls=1.4))
    b.append(
        t(64, 596, "github.com/rajaeelkamili/detection-bruit — French voice-over + subtitles",
          "dm", 15.5, p["dim"])
    )

    # right: video frame
    b.append(
        f'<image x="808" y="104" width="728" height="410" preserveAspectRatio="xMidYMid slice" '
        f'clip-path="url(#frame)" href="data:image/jpeg;base64,{frame_b64}"/>'
    )
    b.append(
        f'<rect x="808" y="104" width="728" height="410" rx="18" fill="none" '
        f'stroke="{p["stroke2"]}" stroke-width="1.5"/>'
    )
    # play button overlay
    b.append(
        '<circle cx="1172" cy="309" r="55" fill="#090b0a" opacity="0.74"/>'
        '<circle cx="1172" cy="309" r="55" fill="none" stroke="#a3e635" stroke-width="2.2" opacity="0.95"/>'
    )
    b.append(play_triangle(1160, 309, 24, "#f4f5f2"))
    # caption under frame
    b.append(t(808, 556, "LIVE SESSION · STAGE MODE · 47 dB SPL", "dm", 16.5, p["dim"], ls=1.4))
    b.append(t(1536, 556, "5:00 · FR SUBTITLES", "db", 16.5, p["accent"], "end", ls=1.2))

    return shell(W, H, "".join(b), defs, ["sg", "in", "im", "dm", "db"])


# --------------------------------------------------------------------------- #
# 5. Project cards                                                            #
# --------------------------------------------------------------------------- #
CARDS = [
    {
        "slug": "skab",
        "n": "01",
        "kind": "UNSUPERVISED ML · PYTORCH",
        "title": "Sensor Anomaly Detection",
        "metric": "AUROC 0.88",
        "metric_sub": "false-alarm rate 0.34",
        "body": [
            "Three detectors — autoencoder, Isolation Forest,",
            "ECOD — compared on 16 runs of industrial sensor",
            "data. A failed transfer test is reported, not hidden.",
        ],
        "chips": "PYTORCH · PYOD · RUPTURES · FASTAPI",
        "label": "VIEW REPO",
    },
    {
        "slug": "rag",
        "n": "02",
        "kind": "GENAI · AGENTS · LOCAL LLM",
        "title": "RAG & Agentic AI",
        "metric": "BM25 + FAISS",
        "metric_sub": "tool-calling agent on Qwen2.5",
        "body": [
            "Hybrid retrieval plus an agent that picks its own",
            "tools, running fully on a local model with Ollama —",
            "benchmarked against a custom-built pipeline.",
        ],
        "chips": "LANGCHAIN · OLLAMA · FAISS · BM25",
        "label": "VIEW REPO",
    },
    {
        "slug": "pfe",
        "n": "03",
        "kind": "AGENTIC PRODUCT · FASTAPI",
        "title": "PFE Search Assistant",
        "metric": "3 tools, 1 goal",
        "metric_sub": "match · retrieve · draft",
        "body": [
            "Built to solve my own PFE search: TF-IDF job",
            "matching, RAG over my portfolio, cover-letter drafts",
            "and honest gap analysis for every offer.",
        ],
        "chips": "LANGCHAIN · OLLAMA · FASTAPI",
        "label": "VIEW REPO",
    },
    {
        "slug": "traffic",
        "n": "04",
        "kind": "RL · DIGITAL TWIN · GROUP",
        "title": "Adaptive Traffic Light",
        "metric": "10.1 s vs 11.2 s",
        "metric_sub": "avg. wait · Double DQN",
        "body": [
            "A digital twin of a real El Jadida intersection: ESP32",
            "traffic head, SUMO simulation, and a Double DQN in",
            "NumPy compared with a fixed cycle and a rule.",
        ],
        "chips": "ESP32 · SUMO · TRACI · NUMPY",
        "label": "GROUP REPO",
    },
]

SG_W = 0.575  # rough advance width factor for Space Grotesk 600


def build_card(p, c):
    W, H = 780, 400
    b = [
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22" '
        f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    ]
    # top row: square + index / kind
    b.append(f'<rect x="44" y="50" width="11" height="11" rx="2.5" fill="{p["accent"]}"/>')
    b.append(t(65, 62, c["n"], "dm", 19, p["accent"], ls=1.2))
    b.append(t(736, 62, c["kind"], "dm", 17, p["dim"], "end", ls=1.1))

    # title
    b.append(t(44, 132, c["title"], "sg", 44, p["text"], ls=-0.8))

    # metric line
    b.append(t(44, 196, c["metric"], "sg", 42, p["accent"], ls=-0.6))
    mw = len(c["metric"]) * 42 * SG_W
    b.append(t(round(44 + mw + 16), 196, c["metric_sub"], "im", 23, p["muted"]))

    # body
    y = 262
    for line in c["body"]:
        b.append(t(44, y, line, "in", 24.5, p["muted"]))
        y += 32

    # footer
    b.append(t(44, 370, c["chips"], "dm", 18, p["dim"], ls=0.8))
    label = c["label"]
    lw = len(label) * 12.0 - 1.2
    b.append(t(736 - 22, 370, label, "db", 18, p["accent"], "end", ls=1.1))
    b.append(arrow_right(736 - 14, 363.5, p["accent"], 1.0))

    return shell(W, H, "".join(b), "", ["sg", "in", "im", "dm", "db"])


# --------------------------------------------------------------------------- #
# 6. Operating loop                                                           #
# --------------------------------------------------------------------------- #
def build_how(p):
    W, H = 1600, 404
    b = [
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="28" '
        f'fill="{p["bg"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    ]
    b.append(t(60, 63, "THE OPERATING LOOP", "dm", 17, p["accent"], ls=2.0))
    tagline = "Less hype. More building."
    b.append(t(1540, 65, tagline, "sg", 25, p["text"], "end", ls=-0.3))
    b.append(f'<line x1="60" y1="88" x2="1540" y2="88" stroke="{p["stroke"]}" stroke-width="1.5"/>')

    steps = [
        ("01", "Frame", ["Start from the decision", "the system must make —", "and how it will fail."]),
        ("02", "Build", ["Local-first. Hybrid RAG,", "small models that fit,", "one engine, any client."]),
        ("03", "Evaluate", ["Per-run protocols, false", "alarms, ablations — and", "the negative results."]),
        ("04", "Ship", ["FastAPI, Docker, React,", "Android APK — 196 tests", "and 5 CI jobs in green."]),
    ]
    xs = [60, 445, 830, 1215]
    for i, (num, title, lines) in enumerate(steps):
        x = xs[i]
        if i:
            dx = x - 28
            b.append(
                f'<line x1="{dx}" y1="122" x2="{dx}" y2="346" stroke="{p["stroke"]}" stroke-width="1.5"/>'
            )
        b.append(t(x, 158, num, "dm", 21, p["accent"], ls=1.6))
        b.append(t(x - 1, 212, title, "sg", 38, p["text"], ls=-0.6))
        y = 264
        for line in lines:
            b.append(t(x, y, line, "in", 24, p["muted"]))
            y += 32
    return shell(W, H, "".join(b), "", ["sg", "in", "dm"])


# --------------------------------------------------------------------------- #
# 7. Toolbox                                                                  #
# --------------------------------------------------------------------------- #
STACK = [
    ("AI / ML", ["PyTorch", "TensorFlow", "scikit-learn", "OpenCV", "NumPy", "pandas", "Whisper", "Vosk", "MLflow"]),
    ("GENAI & AGENTS", ["LangChain", "LangGraph", "LlamaIndex", "Ollama · Qwen2.5", "RAG", "ChromaDB", "FAISS", "BM25", "tool-calling"]),
    ("BACKEND & DATA", ["FastAPI", "Docker", "SQLAlchemy", "Spring Boot", "PostgreSQL", "MySQL", "MongoDB", "SQLite", "Oracle", "OpenAPI"]),
    ("FRONTEND & MOBILE", ["React", "React Native", "Streamlit", "Flutter", "Android · Java", "Tailwind CSS"]),
    ("LANGUAGES", ["Python", "Java", "C / C++", "JavaScript", "SQL", "PHP", "Dart"]),
    ("SECURITY & NETWORKS", ["Linux", "Git", "GitHub Actions", "Wireshark", "iPerf", "incident response", "ransomware analysis"]),
]


def build_stack(p):
    W = 1600
    pad = 48
    chip_x = 344
    max_x = W - pad
    chip_h = 42
    gap = 9
    line_gap = 10
    font_size = 20
    char_w = 10.75
    chip_pad = 28
    top = 42
    row_gap = 26
    rows = []
    y = top
    for label, chips in STACK:
        x = chip_x
        cy = y
        placed = []
        for chip in chips:
            cw = round(len(chip) * char_w + chip_pad)
            if x + cw > max_x and x > chip_x:
                x = chip_x
                cy += chip_h + line_gap
            placed.append((x, cy, cw, chip))
            x += cw + gap
        rows.append((label, y, placed))
        y = cy + chip_h + row_gap
    H = y - row_gap + 38

    b = [
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="28" '
        f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    ]
    for label, first_y, placed in rows:
        b.append(t(pad, first_y + 27, label, "db", 16.5, p["accent"], ls=1.3))
        for x, cy, cw, chip in placed:
            b.append(
                f'<rect x="{x}" y="{cy}" width="{cw}" height="{chip_h}" rx="21" '
                f'fill="{p["panel2"]}" stroke="{p["stroke"]}" stroke-width="1.5"/>'
            )
            b.append(t(round(x + cw / 2), cy + 27, chip, "im", font_size, p["text"], "middle"))
    return shell(W, H, "".join(b), "", ["im", "db"])


# --------------------------------------------------------------------------- #
# 8. Now panel                                                                 #
# --------------------------------------------------------------------------- #
NOW_ROWS = [
    ("01", "NEXUS", "Industrial digital twin for plant equipment: anomalies & RUL.", "FASTAPI · MQTT · KAFKA · REACT"),
    ("02", "AgentForge", "Turns a spec into tested code and ready-to-run deployment files.", "FASTAPI · LANGGRAPH · DOCKER"),
    ("03", "Agent Reliability & Cost Platform", "Traces, evaluates and routes LLM agent calls by quality, latency and cost.", "OPENTELEMETRY · FASTAPI"),
]


def build_now(p):
    W, H = 1600, 330
    defs = f"""
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{p['glow']}" stop-opacity="{p['glow_op']}"/>
      <stop offset="100%" stop-color="{p['glow']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
    """
    b = ['<g clip-path="url(#card)">']
    b.append(f'<rect width="{W}" height="{H}" fill="{p["panel"]}"/>')
    b.append('<circle cx="250" cy="340" r="320" fill="url(#glow)"/>')
    b.append("</g>")
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="27.25" '
        f'fill="none" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # left column
    b.append(t(64, 62, "NOW · DECEMBER 2026", "dm", 17, p["accent"], ls=2.0))
    b.append(
        f'<text x="62" y="134" class="sg" font-size="54" fill="{p["text"]}" '
        f'letter-spacing="-1.4">In the <tspan fill="{p["accent"]}">lab.</tspan></text>'
    )
    b.append(t(64, 176, "Three builds in motion, in public.", "in", 21, p["muted"]))
    pill_label = "OPEN TO PFE · FEB 2027"
    pill_w = round(len(pill_label) * 9.9 + 62)
    b.append(
        f'<rect x="64" y="230" width="{pill_w}" height="42" rx="21" '
        f'fill="{p["accent_soft"]}" stroke="{p["accent_line"]}" stroke-width="1.5"/>'
    )
    b.append(f'<circle cx="89" cy="251" r="4.5" fill="{p["accent"]}" class="pulse"/>')
    b.append(t(106, 256.5, pill_label, "db", 15.5, p["accent"], ls=1.2))
    b.append(t(64, 306, "EL JADIDA, MOROCCO · UTC+1", "dm", 14, p["dim"], ls=1.2))

    # right column: live work rows
    top, rh, gap = 46, 74, 8
    for i, (idx, name, desc, tags) in enumerate(NOW_ROWS):
        y = top + i * (rh + gap)
        b.append(
            f'<rect x="628" y="{y}" width="908" height="{rh}" rx="16" '
            f'fill="{p["panel2"]}" stroke="{p["stroke"]}" stroke-width="1.5"/>'
        )
        b.append(t(652, y + 31, idx, "dm", 15.5, p["accent"], ls=1.2))
        b.append(t(690, y + 31, name, "sg", 25, p["text"], ls=-0.3))
        b.append(t(1512, y + 30, tags, "dm", 14, p["dim"], "end", ls=0.9))
        b.append(t(690, y + 56, desc, "in", 18.5, p["muted"]))

    return shell(W, H, "".join(b), defs, ["sg", "in", "dm", "db"])


# --------------------------------------------------------------------------- #
# 9. Journey timeline                                                         #
# --------------------------------------------------------------------------- #
JOURNEY = [
    ("2021–2022", ["Baccalaureate"], ["Physical Sciences", "Lycée Annajd"], "edu"),
    ("2022–2024", ["Preparatory cycle"], ["ENSA El Jadida"], "edu"),
    ("2024–2027", ["Engineering degree"], ["Information & Communication", "Systems · ENSA El Jadida"], "edu"),
    ("JUL–AUG 2025", ["Cybersecurity Intern"], ["SONASID · El Jadida"], "work"),
    ("JUN–AUG 2026", ["Generative AI &", "SWE Intern"], ["OCP Group · Jorf Lasfar"], "work"),
    ("FEB 2027 +", ["What's next: PFE"], ["Applied AI · agentic", "systems · ML engineering"], "next"),
]


def build_journey(p):
    W, H = 1600, 392
    b = [
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="28" '
        f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    ]
    b.append(t(64, 62, "THE JOURNEY · 2021 — 2027", "dm", 17, p["accent"], ls=2.0))
    b.append(
        f'<text x="62" y="134" class="sg" font-size="52" fill="{p["text"]}" '
        f'letter-spacing="-1.3">From bac to <tspan fill="{p["accent"]}">PFE.</tspan></text>'
    )
    b.append(t(1536, 68, "EDUCATION · INTERNSHIPS · WHAT'S NEXT", "dm", 15, p["dim"], "end", ls=1.2))

    line_y = 238
    b.append(
        f'<line x1="182" y1="{line_y}" x2="1418" y2="{line_y}" stroke="{p["stroke2"]}" stroke-width="2"/>'
    )
    b.append(
        f'<line x1="182" y1="{line_y}" x2="1418" y2="{line_y}" stroke="{p["accent"]}" '
        f'stroke-width="2" stroke-dasharray="5 7" class="flow" opacity="0.75"/>'
    )

    xs = [182, 429, 676, 924, 1171, 1418]
    for i, (when, titles, lines, kind) in enumerate(JOURNEY):
        cx = xs[i]
        b.append(t(cx, 200, when, "db", 15.5, p["accent"], "middle", ls=1.2))
        if kind == "edu":
            b.append(
                f'<circle cx="{cx}" cy="{line_y}" r="8" fill="{p["panel"]}" '
                f'stroke="{p["accent"]}" stroke-width="2.5"/>'
            )
        elif kind == "work":
            b.append(f'<circle cx="{cx}" cy="{line_y}" r="15" fill="{p["accent"]}" opacity="0.12"/>')
            b.append(f'<circle cx="{cx}" cy="{line_y}" r="8" fill="{p["accent"]}"/>')
        else:
            b.append(
                f'<circle cx="{cx}" cy="{line_y}" r="16" fill="none" '
                f'stroke="{p["accent"]}" stroke-width="2" class="pulse"/>'
            )
            b.append(f'<circle cx="{cx}" cy="{line_y}" r="8.5" fill="{p["accent"]}"/>')
        y = 286
        for line in titles:
            b.append(t(cx, y, line, "sg", 23, p["text"], "middle", ls=-0.4))
            y += 25
        y += 4
        for line in lines:
            b.append(t(cx, y, line, "in", 18.5, p["muted"], "middle"))
            y += 22

    return shell(W, H, "".join(b), "", ["sg", "in", "dm", "db"])


# --------------------------------------------------------------------------- #
# Main                                                                        #
# --------------------------------------------------------------------------- #
def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    manifest = {"buttons": {}}
    for theme, palette in THEMES:
        (ASSETS / f"hero-{theme}.svg").write_text(build_hero(palette), encoding="utf-8")
        (ASSETS / f"stats-{theme}.svg").write_text(build_stats(palette), encoding="utf-8")
        (ASSETS / f"demo-{theme}.svg").write_text(build_demo(palette), encoding="utf-8")
        (ASSETS / f"how-{theme}.svg").write_text(build_how(palette), encoding="utf-8")
        (ASSETS / f"stack-{theme}.svg").write_text(build_stack(palette), encoding="utf-8")
        (ASSETS / f"now-{theme}.svg").write_text(build_now(palette), encoding="utf-8")
        (ASSETS / f"journey-{theme}.svg").write_text(build_journey(palette), encoding="utf-8")
        for c in CARDS:
            (ASSETS / f"card-{c['slug']}-{theme}.svg").write_text(build_card(palette, c), encoding="utf-8")
        for key, label, _url, primary in BUTTONS:
            svg, w = build_button(palette, label, primary)
            (ASSETS / f"btn-{key}-{theme}.svg").write_text(svg, encoding="utf-8")
            manifest["buttons"][key] = {"w": w, "h": 50, "label": label}
    import json
    (ASSETS / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("built assets:", len(list(ASSETS.glob("*.svg"))), "svg files")
    print("buttons:", manifest["buttons"])
    print("stack height:", build_stack(DARK).split('height="', 1)[1].split('"', 1)[0])


if __name__ == "__main__":
    main()
