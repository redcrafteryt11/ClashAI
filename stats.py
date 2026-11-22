import json
import time
import webbrowser
from datetime import datetime
from html import escape
from pathlib import Path
from crki.deck import NAME, file
from crki.vision.card_names import readable

TARGET = Path("data/stats.html").resolve()
B, H = 560, 170
L, R, O, U = 40, 10, 14, 26
COLORS = {"blue": "#5b9cf5", "green": "#3ecf8e", "red": "#f0645a", "yellow": "#f2b33d", "purple": "#a78bfa", "gray": "#5b6270"}

STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#0a0c10;color:#e7e9ee;font:14px/1.45 Inter,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
.page{max-width:1320px;margin:0 auto;padding:28px 28px 40px}
.head{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px}.brand h1{margin:0;font-size:22px;font-weight:700;letter-spacing:-.01em}
.pill{font-size:12px;color:#f2b33d;background:rgba(242,179,61,.1);border:1px solid rgba(242,179,61,.25);padding:3px 10px;border-radius:99px}
.live{color:#8a93a3;font-size:12px;display:flex;align-items:center;gap:8px}.live i{width:8px;height:8px;border-radius:50%;background:#3ecf8e;box-shadow:0 0 0 4px rgba(62,207,142,.15)}
.tabs{display:inline-flex;gap:4px;margin:22px 0 18px;padding:4px;background:#12151b;border:1px solid #1e232c;border-radius:12px}
.tabs a{color:#8a93a3;text-decoration:none;font-size:13px;font-weight:500;padding:7px 16px;border-radius:9px;transition:.15s}
.tabs a:hover{color:#e7e9ee}.tabs a.on{color:#0a0c10;background:#f2b33d}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:12px}
.tile{position:relative;background:#12151b;border:1px solid #1e232c;border-radius:14px;padding:14px 16px;overflow:hidden}
.tile:before{content:"";position:absolute;left:0;top:14px;bottom:14px;width:3px;border-radius:0 3px 3px 0;background:var(--c,#f2b33d)}
.tile span{display:block;color:#8a93a3;font-size:12px}.tile b{display:block;font-size:24px;font-weight:700;margin-top:4px;letter-spacing:-.02em}
.tile small{color:#6b7381;font-size:11px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:12px;align-items:start}
.card{background:#12151b;border:1px solid #1e232c;border-radius:14px;padding:16px 18px}
.card h2{margin:0;font-size:15px;font-weight:600}.card .info{color:#8a93a3;font-size:12px;margin:3px 0 12px}
.wide{grid-column:1/-1}
.legend{margin-bottom:6px}.legend span{font-size:12px;color:#aab2bf;margin-right:14px}.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.empty{color:#6b7381;font-size:13px;padding:28px 0;text-align:center}
.row{display:grid;grid-template-columns:170px 1fr 64px;align-items:center;gap:12px;font-size:13px;margin:7px 0}
.row span{color:#c3c9d3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.row em{font-style:normal;text-align:right;font-variant-numeric:tabular-nums;color:#e7e9ee}
.bar{height:10px;background:#1b1f27;border-radius:99px;overflow:hidden}.bar i{display:block;height:100%;border-radius:99px}
.sub{color:#8a93a3;font-size:11px;margin:14px 0 4px;text-transform:uppercase;letter-spacing:.06em}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:7px 8px;border-bottom:1px solid #1b1f27;text-align:left}th{color:#8a93a3;font-weight:500;font-size:12px}
tr:last-child td{border-bottom:0}
.scroll{max-height:560px;overflow:auto}.scroll th{position:sticky;top:0;background:#12151b;z-index:1}
.heat td{text-align:center}.heat td:first-child,.heat th:first-child{text-align:left}.heat th{text-align:center}
.chip{display:inline-block;min-width:48px;padding:3px 8px;border-radius:7px;font-variant-numeric:tabular-nums;font-size:12px;font-weight:600}
svg text{fill:#8a93a3;font-size:11px;font-family:Inter,"Segoe UI",sans-serif}
"""
SCRIPT = """<script>
var K='crki-tab';
function show(t){document.querySelectorAll('.tab').forEach(function(e){e.style.display=e.id=='tab-'+t?'':'none'});document.querySelectorAll('.tabs a').forEach(function(a){a.classList.toggle('on',a.dataset.tab==t)})}
var t=location.hash.slice(1);if(!t){try{t=localStorage.getItem(K)}catch(e){}}if(!document.getElementById('tab-'+t))t='overview';show(t);
document.querySelectorAll('.tabs a').forEach(function(a){a.onclick=function(e){e.preventDefault();t=a.dataset.tab;history.replaceState(null,'','#'+t);try{localStorage.setItem(K,t)}catch(x){}show(t)}});
try{var y=sessionStorage.getItem('crki-y');if(y)scrollTo(0,+y)}catch(e){}
setTimeout(function(){try{sessionStorage.setItem('crki-y',scrollY)}catch(e){}location.reload()},10000);
</script>"""


def heat(w):
    return f'<td><span class="chip" style="background:hsla({w * 120:.0f},70%,45%,.16);color:hsl({w * 120:.0f},75%,68%)">{w:.0%}</span></td>' if w is not None else '<td style="color:#4b5260">–</td>'


def tiles(items):
    return '<div class="tiles">' + "".join(f'<div class="tile" style="--c:{COLORS[c]}"><span>{escape(n)}</span><b>{escape(w)}</b><small>{escape(d)}</small></div>' for n, w, d, c in items) + "</div>"


def benchmarks(models):
    bench = load_one("data/model/benchmarks.json", [])
    if not bench:
        return '<div class="grid"><div class="card wide"><div class="empty">No benchmarks yet. Run py benchmark.py</div></div></div>'
    named = [(m["name"], m["arena50"]) for m in models if m["name"] not in {e["name"] for e in bench}]
    score = hbars(named + [(e["name"], e["map50"]) for e in bench], "yellow", scale=1)
    found = bars([e["short"] for e in bench], [("Finds units", "green", [e["recall"] for e in bench]), ("Boxes are real", "blue", [e["precision"] for e in bench])])
    speed = hbars([(e["name"], e["ms"]) for e in bench], "purple", lambda w: f"{w:.0f} ms")
    best = max(bench, key=lambda e: e["map50"])
    hardest = hbars(sorted(best["classes"].items(), key=lambda c: c[1])[:12], "red", scale=1)
    top = tiles([
        ("Best detection", f"{best['map50']:.0%}", best["name"], "yellow"),
        ("Finds most units", f"{max(e['recall'] for e in bench):.0%}", max(bench, key=lambda e: e["recall"])["name"], "green"),
        ("Fewest ghosts", f"{max(e['precision'] for e in bench):.0%}", max(bench, key=lambda e: e["precision"])["name"], "blue"),
        ("Fastest", f"{min(e['ms'] for e in bench):.0f} ms", min(bench, key=lambda e: e["ms"])["name"], "purple"),
    ])
    classes = sorted({k for e in bench for k in e["classes"]}, key=lambda k: best["classes"].get(k, 0))
    head = "".join(f"<th>{escape(e['short'])}</th>" for e in bench)
    rows = "".join(f"<tr><td>{escape(k)}</td>{''.join(heat(e['classes'].get(k)) for e in bench)}</tr>" for k in classes)
    key = "".join(f"<tr><td>{escape(e['short'])}</td><td>{escape(e['name'])}</td><td>{e['size']}</td><td>{'yes' if e['tta'] else 'no'}</td><td>{e['images']}</td><td>{e['date']}</td></tr>" for e in bench)
    parts = [
        card("Detection score (mAP50)", "All models on the same arena test images. Higher is better", score),
        card("Finds units vs. ghosts", "Green: how many real units it finds. Blue: how many of its boxes are really there (fewer ghosts)", found, legend([("Finds units", "green"), ("Boxes are real", "blue")])),
        card("Speed per image", "Only matters for the bot, the teacher may be slow", speed),
        card(f"Hardest units for {best['name']}", "These get missed or confused most often", hardest),
        f'<div class="card wide"><h2>Every unit, every model</h2><p class="info">Score per unit (mAP50), worst first. Red = often missed or confused</p><div class="scroll"><table class="heat"><tr><th>Unit</th>{head}</tr>{rows}</table></div></div>',
        f'<div class="card wide"><h2>Benchmark runs</h2><p class="info">TTA = looks at each image several times (mirrored, scaled)</p><table><tr><th>Short</th><th>Model</th><th>Size</th><th>TTA</th><th>Images</th><th>Date</th></tr>{key}</table></div>',
    ]
    return f'{top}<div class="grid">{"".join(parts)}</div>'



def legend(entries):
    return '<div class="legend">' + "".join(f'<span><i style="background:{COLORS[f]}"></i>{escape(n)}</span>' for n, f in entries) + "</div>"


def axes(maximum, percent=True):
    parts = []
    for i in range(5):
        worth = maximum * i / 4
        y = H - U - (H - O - U) * i / 4
        text = f"{worth:.0%}" if percent else f"{worth:.0f}"
        parts.append(f'<line x1="{L}" x2="{B - R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#1b1f27"/><text x="{L - 8}" y="{y + 4:.1f}" text-anchor="end">{text}</text>')
    return "".join(parts)


def pos_x(i, n):
    return L + (B - L - R) * (i / max(n - 1, 1)) if n > 1 else (L + B - R) / 2


def pos_y(worth, maximum):
    return H - U - (H - O - U) * min(worth / maximum, 1)


def lines(rows, caption_text, maximum=1.0, percent=True, points=None):
    n = max((len(w) for _, _, w in rows), default=0)
    if n == 0:
        return '<div class="empty">No data yet</div>'
    svg = [axes(maximum, percent)]
    step_i = max(1, n // 8)
    for i in range(0, n, step_i):
        svg.append(f'<text x="{pos_x(i, n):.1f}" y="{H - 12}" text-anchor="middle">{escape(caption_text(i))}</text>')
    for name, color, scores in rows:
        p = [(pos_x(i, n), pos_y(w, maximum), w) for i, w in enumerate(scores) if w is not None]
        if len(p) > 1:
            svg.append(f'<polyline fill="none" stroke="{COLORS[color]}" stroke-width="2.5" stroke-linejoin="round" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in p)}"/>')
        for x, y, w in p:
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{COLORS[color]}"><title>{escape(name)}: {w:.0%}</title></circle>' if percent else f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{COLORS[color]}"><title>{escape(name)}: {w:.0f}</title></circle>')
    if points:
        svg.append(points(n))
    return f'<svg viewBox="0 0 {B} {H}" width="100%">{"".join(svg)}</svg>'


def bars(groups, rows):
    n = len(groups)
    if n == 0:
        return '<div class="empty">No data yet</div>'
    svg = [axes(1.0)]
    width_px = (B - L - R) / n
    bar_w = min(28, width_px * 0.7 / len(rows))
    for i, name in enumerate(groups):
        center = L + width_px * (i + 0.5)
        svg.append(f'<text x="{center:.1f}" y="{H - 12}" text-anchor="middle">{escape(name)}</text>')
        for j, (rname, color, scores) in enumerate(rows):
            w = scores[i]
            if w is None:
                continue
            x = center - bar_w * len(rows) / 2 + j * bar_w
            y = pos_y(w, 1.0)
            svg.append(f'<rect x="{x + 2:.1f}" y="{y:.1f}" width="{bar_w - 4:.1f}" height="{H - U - y:.1f}" rx="3" fill="{COLORS[color]}"><title>{escape(rname)}: {w:.0%}</title></rect><text x="{x + bar_w / 2:.1f}" y="{y - 5:.1f}" text-anchor="middle" style="fill:#e6e8eb">{w:.0%}</text>')
    return f'<svg viewBox="0 0 {B} {H}" width="100%">{"".join(svg)}</svg>'


def hbars(items, color, text=lambda w: f"{w:.0%}", scale=None):
    top = scale or max((w for _, w in items), default=0) or 1
    return "".join(f'<div class="row"><span title="{escape(n)}">{escape(n)}</span><div class="bar"><i style="width:{w / top * 100:.1f}%;background:linear-gradient(90deg,{COLORS[color]}99,{COLORS[color]})"></i></div><em>{escape(text(w))}</em></div>' for n, w in items)


def card(caption, info, content, put=""):
    return f'<div class="card"><h2>{escape(caption)}</h2><p class="info">{escape(info)}</p>{put}{content}</div>'


def load_one(fpath, standard):
    try:
        return json.loads(Path(fpath).read_text())
    except (OSError, ValueError):
        return standard


def raw(session):
    return session.get("total") or sum(session["tokens"].values())


def weighted(session):
    t = session["tokens"]
    return t["input"] + t["cacheRead"] * 0.1 + t["cacheWrite"] * 2 + t["output"] * 5


def create():
    bot = file("bot")
    games = [json.loads(z) for z in open(bot)] if bot.exists() else []
    brain = load_one(file("brain").with_name(f"history_{NAME}.json"), [])
    models = load_one("data/model/model_history.json", [])
    timings = load_one("data/model/timings.json", {})
    wins = sum(s["win"] is True for s in games)
    losses = sum(s["win"] is False for s in games)
    rated = wins + losses
    win_rate = []
    for i in range(len(games)):
        f = [s["win"] for s in games[max(0, i - 9):i + 1] if s["win"] is not None]
        win_rate.append(sum(f) / len(f) if f else None)
    game_color = {True: COLORS["green"], False: COLORS["red"], None: COLORS["gray"]}

    def play_points(n):
        return "".join(f'<rect x="{pos_x(i, n) - 4:.1f}" y="{O - 12}" width="8" height="8" rx="2" fill="{game_color[s["win"]]}"><title>Game {i + 1}: {"win" if s["win"] else "loss" if s["win"] is False else "unclear"}</title></rect>' for i, s in enumerate(games))

    numbers = [
        ("Bot games", str(len(games))),
        ("Win rate", f"{wins / rated:.0%}" if rated else "–"),
        ("Wins / losses", f"{wins} / {losses}"),
        ("Detection your arena", f"{models[-1]['arena50']:.0%}" if models else "–"),
        ("Brain: correct card", f"{brain[-1]['card']:.0%}" if brain else "–"),
    ]
    head = f'<header class="head"><div class="brand"><h1>ClashRoyaleKI</h1><span class="pill">{escape(NAME)}</span></div><div class="live"><i></i>Live · updated {datetime.now():%H:%M:%S}</div></header>'
    tiles_html = tiles([(n, w, "", c) for (n, w), c in zip(numbers, ("blue", "green", "gray", "yellow", "purple"))])
    parts = [
        card("Win rate", "Rolling over the last 10 games, one square per game on top", lines([("Win rate", "blue", win_rate)], lambda i: str(i + 1), points=play_points),
              legend([("Win rate", "blue"), ("Win", "green"), ("Loss", "red"), ("Unclear", "gray")])),
        card("Detection models", "Share of correctly detected units (mAP50). Green arena from Kaggle 2 on with a stricter test set", bars([m["name"] for m in models], [("Your arena", "yellow", [m["arena50"] for m in models]), ("Green arena", "green", [m.get("green50") for m in models])]),
              legend([("Your arena", "yellow"), ("Green arena", "green")])),
        card("Own moves per game", "How active the bot plays", lines([("Moves", "green", [sum(z["side"] == 0 for z in s["moves"]) for s in games])], lambda i: str(i + 1), maximum=max([40] + [sum(z["side"] == 0 for z in s["moves"]) for s in games]), percent=False)),
        card("Brain after each training", "How often it matches the card or position of a real player", lines([("correct card", "blue", [v["card"] for v in brain]), ("position within 1 tile", "purple", [v["pos"] for v in brain])], lambda i: f"T{i + 1}"),
              legend([("correct card", "blue"), ("position within 1 tile", "purple")])) if len(brain) > 1 else
        card("Brain", "How often it matches a real player, after the last training", hbars([("Correct card", brain[-1]["card"]), ("Position ±1 tile", brain[-1]["pos"])], "blue") if brain else '<div class="empty">No data yet</div>'),
    ]
    tokens = load_one("data/tokens.json", [])
    if tokens:
        last = next((t for t in reversed(tokens) if t.get("groups")), None)
        share = f'<div class="sub">Last Claude session</div>{hbars(list(last["groups"].items()), "purple")}' if last else ""
        rows = [(f"{t.get('source', 'Claude')} {t['date'][5:]}", raw(t) / 1e6) for t in tokens]
        rows.append(("Total", sum(raw(t) for t in tokens) / 1e6))
        sessions = hbars(rows, "blue", lambda w: f"{w:.1f} M")
        parts.append(card("AI tokens", "Raw tokens per chat. Claude counts only since the last summary of each chat", f'{share}<div class="sub">Per chat</div>{sessions}'))
    if timings:
        text_lines = "".join(f"<tr><td>{escape(readable(k))}</td><td>{v['median']:.2f} s</td><td>{v['p10']:.2f} – {v['p90']:.2f} s</td><td>{v['count']}</td></tr>" for k, v in sorted(timings.items()))
        parts.append(card("Measured deploy times", "From calibrate.py", f"<table><tr><th>Card</th><th>Median</th><th>Range</th><th>Samples</th></tr>{text_lines}</table>"))
    TARGET.write_text(f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>ClashRoyaleKI Stats</title><style>{STYLE}</style></head><body><div class="page">{head}<nav class="tabs"><a href="#overview" data-tab="overview">Overview</a><a href="#benchmarks" data-tab="benchmarks">Benchmarks</a></nav><section class="tab" id="tab-overview">{tiles_html}<div class="grid">{"".join(parts)}</div></section><section class="tab" id="tab-benchmarks">{benchmarks(models)}</section></div>{SCRIPT}</body></html>', encoding="utf-8")


def main():
    create()
    webbrowser.open(TARGET.as_uri())
    print("Stats run live, the page refreshes every 10 seconds. Ctrl+C to quit")
    try:
        while True:
            time.sleep(10)
            create()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
