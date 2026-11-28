"""Deterministic browser motion graphics → H.264/AAC, without remote services."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import wave

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
RENDERS = BASE / "renders"
RENDERS.mkdir(exist_ok=True)
DURATION, FPS, WIDTH, HEIGHT = 42, 30, 1920, 1080


def soundtrack():
    """Original D-minor ambient composition; no borrowed melody or audio samples."""
    rate = 44100
    audio = np.zeros((int(DURATION * rate), 2), dtype=np.float64)
    rng = np.random.default_rng(20261128)
    beat = 60 / 108
    chords = ((50, 57, 60, 65), (53, 60, 64, 69), (48, 55, 62, 64), (43, 50, 57, 62))

    def place(signal, start, volume=1, pan=0):
        begin = max(0, int(start * rate))
        end = min(len(audio), begin + len(signal))
        if end <= begin:
            return
        signal = signal[:end - begin] * volume
        audio[begin:end, 0] += signal * np.sqrt((1 - pan) / 2)
        audio[begin:end, 1] += signal * np.sqrt((1 + pan) / 2)

    def tone(midi, duration, pad=False):
        t = np.arange(int(duration * rate)) / rate
        frequency = 440 * 2 ** ((midi - 69) / 12)
        if pad:
            envelope = np.minimum(t / .8, 1) * np.minimum((duration - t) / 1.2, 1)
            return (np.sin(2*np.pi*frequency*t) + .28*np.sin(2*np.pi*frequency*2.003*t)
                    + .12*np.sin(2*np.pi*frequency*3*t)) * np.maximum(envelope, 0)
        envelope = (1 - np.exp(-t * 100)) * np.exp(-t * 3.1) * np.minimum((duration - t) / .2, 1)
        return (np.sin(2*np.pi*frequency*t) + .2*np.sin(2*np.pi*frequency*2*t)) * np.maximum(envelope, 0)

    for bar in range(int(DURATION / (beat * 4)) + 1):
        start = bar * beat * 4
        chord = chords[bar % len(chords)]
        for number, midi in enumerate(chord):
            place(tone(midi, beat * 4 + 1.2, pad=True), start, .029, (number - 1.5) / 3)
        for step in range(8):
            midi = chord[(0, 2, 1, 3, 1, 2, 3, 2)[step]] + 12
            place(tone(midi, 1.5), start + step * beat / 2, .033, (-1 if step % 2 else 1) * .3)
        # Minimal heartbeat-like percussion, restrained behind the typography.
        for step in (0, 2):
            t = np.arange(int(.25 * rate)) / rate
            kick = np.sin(2*np.pi*(48*t+2*(1-np.exp(-t*22))))*np.exp(-t*24)
            place(kick, start + step * beat, .05)
        for step in range(8):
            t = np.arange(int(.075 * rate)) / rate
            shaker = rng.normal(size=len(t)) * np.exp(-t*65)
            shaker = shaker - np.concatenate(([0], shaker[:-1])) * .8
            place(shaker, start + step * beat / 2, .0045, .4 if step % 2 else -.4)
    for at in (5, 9.5, 16, 22, 30, 36):
        t = np.arange(int(.55 * rate)) / rate
        noise = rng.normal(size=len(t))
        # Smooth transition swell, not a sampled effect.
        noise = np.convolve(noise, np.ones(25)/25, mode="same")
        place(noise * np.sin(np.pi*t/.55)**2, at-.25, .018, -.2)
        place(tone(81, 1.6), at+.15, .017, .2)
    fade = np.minimum(np.arange(len(audio)) / rate / .9, 1)
    fade *= np.minimum((DURATION - np.arange(len(audio)) / rate) / 1.8, 1)
    audio *= np.maximum(fade, 0)[:, None]
    audio *= .68 / max(np.max(np.abs(audio)), .001)
    path = RENDERS / "original_soundtrack.wav"
    with wave.open(str(path), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes((audio * 32767).astype("<i2").tobytes())
    return path


def contact_sheet(page):
    times = [2.8, 7.6, 13.8, 19.8, 26.6, 33.5, 39.7]
    sheet = Image.new("RGB", (1280, 4*390), "#e6ede5")
    draw = ImageDraw.Draw(sheet)
    for index, at in enumerate(times):
        page.evaluate("t=>window.seek(t)", at)
        path = RENDERS / f"scene_{index+1:02d}.png"
        page.screenshot(path=str(path))
        with Image.open(path) as image:
            image = image.resize((640, 360), Image.Resampling.LANCZOS)
            x, y = (index % 2)*640, (index // 2)*390
            sheet.paste(image, (x, y))
            draw.text((x+14, y+368), f"{index+1:02d} / {at:.1f} s", fill="#163d33")
    sheet.save(RENDERS / "storyboard.jpg", quality=94)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--output", type=Path, default=RENDERS / "NYAWANG_PENGANTAR_DEMO_FINAL.mp4")
    args = parser.parse_args()
    if not args.preview and args.output.exists():
        raise FileExistsError(f"Refusing to overwrite: {args.output}")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("NYAWANG_BROWSER_EXECUTABLE"), headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--hide-scrollbars",
                  "--force-color-profile=srgb", "--allow-file-access-from-files"])
        errors, external = [], []
        try:
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: external.append(request.url)
                    if request.url.startswith(("https://", "http://")) else None)
            page.goto((BASE / "index.html").as_uri())
            page.evaluate("window.ready")
            assert page.evaluate("document.fonts.check('600 80px Inter')")
            assert page.evaluate("Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)")
            contact_sheet(page)
            assert not errors and not external, (errors, external)
            if args.preview:
                print("Preview:", RENDERS / "storyboard.jpg", flush=True)
                return
            music = soundtrack()
            args.output.parent.mkdir(parents=True, exist_ok=True)
            log = RENDERS / "ffmpeg.log"
            command = [
                "ffmpeg", "-n", "-hide_banner", "-loglevel", "warning",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "pipe:0",
                "-i", str(music), "-map", "0:v:0", "-map", "1:a:0", "-t", str(DURATION),
                "-vf", "scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-threads", "4", "-movflags", "+faststart",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-af", "loudnorm=I=-18:TP=-1.5:LRA=9",
                "-metadata", "title=NYAWANG — Pengantar Demo",
                "-metadata", "artist=BAA — Institut Teknologi Bandung",
                "-metadata", "comment=Original motion graphics and synthesized soundtrack. Actual E7 inference. OEM imagery subject to source licensing.",
                str(args.output),
            ]
            started = time.monotonic()
            with log.open("w") as stderr:
                process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=stderr)
                try:
                    for frame in range(DURATION * FPS):
                        page.evaluate("t=>window.seek(t)", frame / FPS)
                        process.stdin.write(page.screenshot(type="jpeg", quality=96))
                        if frame % (FPS * 7) == 0:
                            print(f"Rendered {frame}/{DURATION*FPS} frames ({time.monotonic()-started:.0f}s)", flush=True)
                    process.stdin.close()
                    code = process.wait(timeout=120)
                    if code:
                        raise RuntimeError(log.read_text())
                except BaseException:
                    process.kill()
                    process.wait()
                    raise
            assert not errors and not external, (errors, external)
            with args.output.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            (RENDERS / "render_report.json").write_text(json.dumps({
                "output": str(args.output), "duration_seconds": DURATION, "fps": FPS,
                "resolution": [WIDTH, HEIGHT], "frames": DURATION*FPS,
                "sha256": digest, "bytes": args.output.stat().st_size,
                "browser_errors": errors, "external_requests": external,
                "music": "Original synthesized ambient instrumental, no borrowed audio samples",
                "voiceover": False, "real_e7_inference": True, "training": False,
            }, indent=2))
            print("Video ready:", args.output, flush=True)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
