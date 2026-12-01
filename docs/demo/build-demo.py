#!/usr/bin/env python3
"""Build the local PayContext demo video (no voice, burned-in English subtitles).

From the repository root:

    python docs/demo/build-demo.py

Requires ffmpeg, a local Chrome or Chromium on PATH, and (for screenshots)
the optional packages in docs/demo/requirements-demo.txt. The mp4 is written
to docs/demo/paycontext-demo.mp4 and is gitignored. Intermediate frames go to
docs/demo/_build/, also gitignored.

On-screen text uses a relative prompt and never includes machine-absolute
paths or secrets.
"""

from __future__ import annotations

import html
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
DEMO = Path(__file__).resolve().parent
BUILD = DEMO / "_build"
FRAMES = BUILD / "frames"
OUTPUT = DEMO / "paycontext-demo.mp4"
SRT = DEMO / "paycontext.srt"
WIDTH, HEIGHT = 1280, 720

sys.path.insert(0, str(SRC))

from paycontext.store import reset_work_store  # noqa: E402
from paycontext.web import serve  # noqa: E402


def find_chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit("Chrome or Chromium not found on PATH (needed for screenshots)")


def find_font() -> Path:
    listed = subprocess.run(
        ["fc-list", ":family=DejaVu Sans", "file"],
        check=False,
        capture_output=True,
        text=True,
    )
    for line in listed.stdout.splitlines():
        path = line.split(":")[0].strip()
        if path.endswith(".ttf") or path.endswith(".otf"):
            return Path(path)
    raise SystemExit("DejaVu Sans not found via fc-list (needed for subtitles)")


def sanitize(text: str) -> str:
    cleaned = text.replace(str(ROOT), ".")
    home = str(Path.home())
    if home:
        cleaned = cleaned.replace(home, "~")
    return cleaned


def run_cli(args: list[str]) -> str:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    text = proc.stdout
    if proc.returncode not in {0, 2}:
        raise SystemExit(f"command failed ({proc.returncode}): {sanitize(proc.stderr or text)}")
    return sanitize(text)


def terminal_html(body: str, title: str) -> str:
    shown = html.escape(body)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
  html, body {{ margin: 0; background: #0e141b; color: #e8edf2;
    font-family: "DejaVu Sans Mono", ui-monospace, monospace; }}
  .bar {{ background: #1b2530; color: #9ab; padding: 10px 20px; font-size: 14px; }}
  pre {{ margin: 0; padding: 14px 24px 230px; font-size: 14px; line-height: 1.36;
        white-space: pre-wrap; word-break: break-word; }}
  .prompt {{ color: #7fd99b; }}
</style>
</head>
<body>
  <div class="bar">{html.escape(title)}</div>
  <pre>{shown}</pre>
</body>
</html>
"""


def card_html(kicker: str, title: str, sub: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
  html, body {{ margin: 0; height: 100%; background: #102033; color: #f4f7fb;
    font-family: "DejaVu Sans", "Noto Sans", sans-serif; }}
  .wrap {{ min-height: 720px; display: flex; flex-direction: column;
           justify-content: flex-start; padding: 88px 90px 220px; box-sizing: border-box; }}
  .kicker {{ letter-spacing: 0.14em; text-transform: uppercase; color: #8eb4d4;
             font-size: 16px; margin-bottom: 18px; }}
  h1 {{ font-size: 52px; line-height: 1.15; margin: 0 0 22px; font-weight: 700; }}
  p {{ font-size: 24px; line-height: 1.4; margin: 0; color: #d5deea; max-width: 58ch; }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="kicker">{html.escape(kicker)}</div>
    <h1>{html.escape(title)}</h1>
    <p>{html.escape(sub)}</p>
  </div>
</body>
</html>
"""


def slim_cli(text: str) -> str:
    """Drop policy footnotes and wrap long lines so the path stays on-screen."""
    keep = []
    for line in text.splitlines():
        if line.startswith("Policy:") or line.startswith("Awaiting a human"):
            continue
        while len(line) > 108:
            cut = line.rfind(" ", 80, 108)
            if cut < 80:
                cut = 108
            keep.append(line[:cut])
            line = "  " + line[cut:].lstrip()
        keep.append(line)
    return "\n".join(keep)


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def capture_pages(pages: list[tuple[str, Path]], chrome: str) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chrome,
            headless=True,
            args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars"],
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        try:
            for url, dest in pages:
                page.goto(url, wait_until="networkidle")
                page.screenshot(path=str(dest), type="png")
        finally:
            browser.close()


def capture_web_flow(base: str, chrome: str, first: Path, second: Path) -> None:
    from playwright.sync_api import sync_playwright

    compact = (
        "form, .warn { display: none !important; }"
        "pre { max-height: 28px; overflow: hidden; font-size: 14px; line-height: 1.3; }"
        "h1 { margin: 0.35rem 0 0.2rem; }"
        "h2 { margin: 0.35rem 0 0.25rem; }"
        "p.sub, p.msg { margin: 0.25rem 0; }"
        ".svg { margin: 4px 0 240px !important; transform: scale(0.92);"
        " transform-origin: top left; }"
        "body { padding: 8px 24px 0 !important; }"
    )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chrome,
            headless=True,
            args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars"],
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        try:
            page.goto(base + "/", wait_until="networkidle")
            page.locator('input[name="payee"]').fill("acme-learn")
            page.locator('input[name="amount"]').fill("42")
            page.locator('button[name="decision"][value="approve"]').click()
            page.wait_for_selector("svg")
            page.add_style_tag(content=compact)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(first), type="png")

            # Reload so the form is visible again; the working store already
            # holds the first recorded decision.
            page.goto(base + "/", wait_until="networkidle")
            page.locator('input[name="payee"]').fill("acme-learn")
            page.locator('input[name="amount"]').fill("45")
            page.locator('button[name="decision"][value=""]').click()
            page.wait_for_selector("svg")
            page.add_style_tag(content=compact)
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(second), type="png")
        finally:
            browser.close()


def encode_video(scenes: list[tuple[Path, float]], font: Path) -> None:
    cmd = ["ffmpeg", "-y"]
    filters = []
    for index, (image, duration) in enumerate(scenes):
        cmd.extend(["-loop", "1", "-t", f"{duration:.3f}", "-i", str(image)])
        filters.append(
            f"[{index}:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
            f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v{index}]"
        )
    concat_in = "".join(f"[v{i}]" for i in range(len(scenes)))
    # Burn subtitles in a second pass so the SRT file can stay UTF-8 and
    # relative. First write a raw concat, then subtitle it.
    raw = BUILD / "raw.mp4"
    filters.append(f"{concat_in}concat=n={len(scenes)}:v=1:a=0[out]")
    cmd.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[out]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            "-movflags",
            "+faststart",
            str(raw),
        ]
    )
    subprocess.run(cmd, check=True, cwd=ROOT)

    style = (
        "FontName=DejaVu Sans,FontSize=20,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00101010,BorderStyle=3,Outline=1,Shadow=0,"
        "MarginV=28,MarginL=48,MarginR=48"
    )
    # Relative SRT path so the command does not depend on a machine prefix.
    srt_rel = SRT.relative_to(ROOT).as_posix()
    out_rel = OUTPUT.relative_to(ROOT).as_posix()
    raw_rel = raw.relative_to(ROOT).as_posix()
    vf = f"subtitles={srt_rel}:fontsdir={font.parent.as_posix()}:force_style='{style}'"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            raw_rel,
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            "-movflags",
            "+faststart",
            out_rel,
        ],
        check=True,
        cwd=ROOT,
    )


def extract_review_frames(times: list[str]) -> list[Path]:
    paths = []
    for index, stamp in enumerate(times, start=1):
        dest = BUILD / f"review-{index}.png"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                stamp,
                "-i",
                str(OUTPUT.relative_to(ROOT)),
                "-frames:v",
                "1",
                "-update",
                "1",
                str(dest.relative_to(ROOT)),
            ],
            check=True,
            cwd=ROOT,
        )
        paths.append(dest)
    return paths


def main() -> int:
    chrome = find_chrome()
    font = find_font()
    if BUILD.exists():
        shutil.rmtree(BUILD)
    FRAMES.mkdir(parents=True)
    OUTPUT.unlink(missing_ok=True)

    reset_work_store(root=ROOT)
    first_out = run_cli(
        ["scripts/loop.py", "propose", "--payee", "acme-learn", "--amount", "42", "--approve"]
    )
    second_out = run_cli(
        ["scripts/loop.py", "propose", "--payee", "acme-learn", "--amount", "45"]
    )

    first_term = (
        "paycontext $ python scripts/reset.py\n"
        "reset demo/work/store.rl from demo/store.rl\n\n"
        "paycontext $ python scripts/loop.py propose --payee acme-learn --amount 42 --approve\n"
        + slim_cli(first_out).strip()
        + "\n"
    )
    second_term = (
        "paycontext $ python scripts/loop.py propose --payee acme-learn --amount 45\n"
        + slim_cli(second_out).strip()
        + "\n"
    )

    pages_html = {
        "title": card_html(
            "Relate by Neo4j Hackathon",
            "PayContext",
            "An agent that will not pay until it can show, in a Relate graph, which similar payouts, policies, and human decisions led it there.",
        ),
        "setup": card_html(
            "Local demo",
            "Mock rail only",
            "Fictional payees. No payment accounts, no API keys, and nothing is deployed. The working graph is a copy of the committed seed.",
        ),
        "cli1": terminal_html(first_term, "PayContext CLI  ·  first payout"),
        "cli2": terminal_html(second_term, "PayContext CLI  ·  the graph learns"),
        "close": card_html(
            "PayContext",
            "Decisions stay in a Relate file you can inspect.",
            "Thank you.",
        ),
    }
    for name, body in pages_html.items():
        write(BUILD / f"{name}.html", body)

    # Tiny localhost static server for title/CLI cards (never file://).
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(BUILD), **kwargs)

        def log_message(self, format, *args):  # noqa: A003
            return

    static = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=static.serve_forever, daemon=True).start()
    static_base = f"http://127.0.0.1:{static.server_address[1]}"

    web = serve(host="127.0.0.1", port=0, store="demo/work/store.rl", root=ROOT)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    web_base = f"http://127.0.0.1:{web.server_address[1]}"

    try:
        # Fresh working copy for the web half of the demo.
        reset_work_store(root=ROOT)
        capture_pages(
            [
                (f"{static_base}/title.html", FRAMES / "title.png"),
                (f"{static_base}/setup.html", FRAMES / "setup.png"),
                (f"{static_base}/cli1.html", FRAMES / "cli1.png"),
                (f"{static_base}/cli2.html", FRAMES / "cli2.png"),
                (f"{static_base}/close.html", FRAMES / "close.png"),
            ],
            chrome,
        )
        capture_web_flow(
            web_base,
            chrome,
            FRAMES / "web1.png",
            FRAMES / "web2.png",
        )
    finally:
        web.shutdown()
        web.server_close()
        static.shutdown()
        static.server_close()

    # Durations match paycontext.srt.
    scenes = [
        (FRAMES / "title.png", 8.0),
        (FRAMES / "setup.png", 10.0),
        (FRAMES / "cli1.png", 30.0),
        (FRAMES / "cli2.png", 27.0),
        (FRAMES / "web1.png", 10.0),
        (FRAMES / "web2.png", 15.0),
        (FRAMES / "close.png", 8.0),
    ]
    encode_video(scenes, font)
    reviews = extract_review_frames(["00:00:04", "00:00:36", "00:01:08", "00:01:26"])

    size = OUTPUT.stat().st_size
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,duration",
            "-show_entries",
            "format=duration,size",
            "-of",
            "default=noprint_wrappers=1",
            str(OUTPUT.relative_to(ROOT)),
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    print(probe.stdout.strip())
    print(f"output docs/demo/paycontext-demo.mp4 ({size} bytes)")
    print("review frames:")
    for path in reviews:
        print(f"  {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
