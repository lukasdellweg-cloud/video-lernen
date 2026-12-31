#!/usr/bin/env python3
"""Holt den gesprochenen Text von YouTube-Videos, Playlists und Podcasts.

Aufruf: python3 video_holen.py LINK [LINK ...] [--max 20] [--sprache de] [--ton] [--ziel ORDNER]
Richtet sich beim ersten Mal selbst ein (eigene Umgebung in ~/.cache/video-lernen).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for strom in (sys.stdout, sys.stderr):
    try: strom.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

BASIS = Path.home() / ".cache" / "video-lernen"
UMG = BASIS / "umgebung"
PY = UMG / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WOCHE = 7 * 86400

def lauf(cmd, **k):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)

def pruefe(r, was):
    if r.returncode: sys.exit(f"FEHLER beim Einrichten ({was}):\n{(r.stderr or r.stdout)[-1500:]}")

def einrichten(ton=False):
    """yt-dlp in eigener Umgebung; woechentlich aktualisieren, weil YouTube sich oft aendert."""
    BASIS.mkdir(parents=True, exist_ok=True)
    if not PY.exists():
        print("Einmalige Einrichtung laeuft (ca. 1 Minute) ...", flush=True)
        if UMG.exists(): shutil.rmtree(UMG)
        if (3, 10) <= sys.version_info[:2] <= (3, 13):
            pruefe(lauf([sys.executable, "-m", "venv", UMG]), "Python-Umgebung")
        else:  # zu altes oder zu neues Python: passendes ueber uv holen
            hilf = BASIS / "uv"
            pruefe(lauf([sys.executable, "-m", "venv", hilf]), "Hilfs-Umgebung")
            hb = hilf / ("Scripts" if os.name == "nt" else "bin")
            pruefe(lauf([hb / "python", "-m", "pip", "install", "-q", "uv"]), "uv")
            pruefe(lauf([hb / "uv", "venv", "--seed", "--python", "3.12", UMG]), "Python 3.12")
    marke = BASIS / "stand"
    if not marke.exists() or time.time() - marke.stat().st_mtime > WOCHE:
        r = lauf([PY, "-m", "pip", "install", "-q", "-U", "yt-dlp[default]", "deno"])
        if r.returncode:  # deno gibt es nicht fuer jedes System
            r = lauf([PY, "-m", "pip", "install", "-q", "-U", "yt-dlp[default]"])
        if r.returncode and not marke.exists(): pruefe(r, "yt-dlp")
        marke.touch()
    if ton and lauf([PY, "-c", "import faster_whisper, av; assert int(av.__version__.split('.')[0]) < 16"]).returncode:
        print("Spracherkennung wird einmalig eingerichtet ...", flush=True)
        pruefe(lauf([PY, "-m", "pip", "install", "-q", "faster-whisper", "av<16"]), "Spracherkennung")

def ytdlp(*a, zeit=600):
    zusatz = []
    deno = PY.parent / ("deno.exe" if os.name == "nt" else "deno")
    if deno.exists(): zusatz = ["--js-runtimes", f"deno:{deno}"]
    elif shutil.which("node"): zusatz = ["--js-runtimes", "node"]
    try: return lauf([PY, "-m", "yt_dlp", "--no-warnings", "--ignore-config", *zusatz, *a], timeout=zeit)
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(a, 1, "", "Zeitlimit erreicht")

def fehler(r):
    z = [x for x in (r.stderr or "").splitlines() if x.startswith("ERROR")] or (r.stderr or "unbekannt").splitlines()[-1:]
    return re.sub(r"^ERROR:\s*", "", z[0] if z else "unbekannt")[:300]

def aufloesen(links, maxi):
    """Playlists/Kanaele in einzelne Videos aufteilen."""
    aus = []
    for l in links:
        if not re.match(r"https?://", l): print(f"UEBERSPRUNGEN (kein Link): {l}"); continue
        einzeln = re.search(r"[?&]v=|youtu\.be/|/shorts/", l)
        if einzeln: aus.append(l); continue
        r = ytdlp("--flat-playlist", "--playlist-end", str(maxi), "--print", "%(webpage_url,url)s", "--", l, zeit=180)
        u = [x for x in r.stdout.splitlines() if x.startswith("http")]
        aus += u or [l]
    return list(dict.fromkeys(aus))[:maxi]

def zeit(s):
    s = int(s); return f"{s//3600}:{s%3600//60:02d}:{s%60:02d}" if s >= 3600 else f"{s//60}:{s%60:02d}"

def spur(info, wunsch):
    """Beste Untertitelspur: Wunschsprache, sonst Original; von Menschen gemachte vor automatischen."""
    hand = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}
    auto = info.get("automatic_captions") or {}
    orig = next((k[:-5] for k in auto if k.endswith("-orig")), None) or info.get("language")
    for sp in [x for x in (wunsch, orig) if x]:
        for quelle, name in ((hand, "Untertitel"), (auto, "automatische Untertitel")):
            t = [k for k in quelle if k == sp + "-orig"] + [k for k in quelle if k == sp] + [k for k in quelle if k.split("-")[0] == sp.split("-")[0]]
            if t: return t[0], name, quelle is auto
    if hand: return next(iter(hand)), "Untertitel", False
    if orig is None and auto: return ("en" if "en" in auto else next(iter(auto))), "automatische Untertitel", True
    return None

def json3(pfad):
    aus = []
    for e in json.loads(Path(pfad).read_text(encoding="utf-8")).get("events", []):
        t = "".join(s.get("utf8", "") for s in e.get("segs") or []).replace("\n", " ").strip()
        if t: aus.append((e.get("tStartMs", 0) / 1000, t))
    return aus

def vtt(pfad):
    aus, start, letzte = [], 0, ""
    for z in Path(pfad).read_text(encoding="utf-8").splitlines():
        m = re.match(r"(?:(\d+):)?(\d+):(\d+)[.,]\d+ -->", z)
        if m: start = int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]); continue
        t = re.sub(r"<[^>]+>", "", z).strip()
        if not t or t == letzte or t.isdigit() or re.match(r"(WEBVTT|Kind:|Language:|NOTE|STYLE)", t): continue
        aus.append((start, t)); letzte = t
    return aus

def absaetze(teile, block=30):
    aus, start, puffer = [], None, []
    for t, s in teile:
        if start is not None and t - start >= block: aus.append(f"[{zeit(start)}] {' '.join(puffer)}"); start, puffer = None, []
        if start is None: start = t
        puffer.append(s)
    if puffer: aus.append(f"[{zeit(start)}] {' '.join(puffer)}")
    return "\n\n".join(aus)

HOEREN = """
import sys, json
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8")
s, i = m.transcribe(sys.argv[1], vad_filter=True, language=sys.argv[2] or None)
json.dump([[x.start, x.text.strip()] for x in s], open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False)
print(i.language)
"""

def hole(link, ziel, sprache):
    with tempfile.TemporaryDirectory() as tmp:
        r = ytdlp("--no-playlist", "--skip-download", "-J", "--", link, zeit=180)
        try: info = json.loads(r.stdout)
        except ValueError: return {"link": link, "fehler": fehler(r)}
        if not info: return {"link": link, "fehler": fehler(r)}
        if info.get("entries"): info = info["entries"][0]
        d = {"link": info.get("webpage_url") or link, "titel": info.get("title") or "Ohne Titel", "kanal": info.get("channel") or info.get("uploader") or info.get("series") or "unbekannt",
             "dauer": info.get("duration") or 0, "datum": info.get("upload_date") or "", "id": re.sub(r"[^\w-]", "", str(info.get("id")))[:40], "kapitel": info.get("chapters") or []}
        teile, art = [], ""
        s = spur(info, sprache)
        if s:
            code, art, auto = s
            r = ytdlp("--no-playlist", "--skip-download", "--write-auto-subs" if auto else "--write-subs", "--sub-langs", "^" + re.escape(code) + "$", "--sub-format", "json3/vtt/best",
                      "--retries", "5", "--sleep-subtitles", "1", "-o", os.path.join(tmp, "u"), "--", d["link"], zeit=300)
            f = sorted(Path(tmp).glob("u.*"))
            if f:
                teile = json3(f[0]) if f[0].suffix == ".json3" else vtt(f[0]); art += f" ({code})"
            else: return {**d, "fehler": "Untertitel nicht ladbar: " + fehler(r)}
        if not teile: return {**d, "ohne": True, "sprache": sprache or info.get("language") or ""}
        return schreibe(d, teile, art, ziel)

def hoere(d, ziel):
    """Kein Text vorhanden: Ton laden und auf diesem Computer in Text umwandeln."""
    with tempfile.TemporaryDirectory() as tmp:
        r = ytdlp("--no-playlist", "-f", "ba[ext=m4a]/ba/b", "-o", os.path.join(tmp, "ton.%(ext)s"), "--", d["link"], zeit=3600)
        f = list(Path(tmp).glob("ton.*"))
        if not f: return {**d, "fehler": "Ton nicht ladbar: " + fehler(r)}
        aus = os.path.join(tmp, "text.json")
        r = lauf([PY, "-c", HOEREN, f[0], (d.get("sprache") or "").split("-")[0], aus])
        if r.returncode: return {**d, "fehler": "Spracherkennung: " + (r.stderr or "")[-300:]}
        teile = json.loads(Path(aus).read_text(encoding="utf-8"))
        return schreibe(d, teile, f"Spracherkennung auf diesem Computer ({r.stdout.strip()})", ziel) if teile else {**d, "fehler": "Im Ton wurde keine Sprache gefunden"}

def schreibe(d, teile, art, ziel):
    dt = d["datum"]; text = absaetze(teile); woerter = len(text.split())
    kopf = [f"# {d['titel']}", "", f"- Kanal: {d['kanal']}", f"- Link: {d['link']}", f"- Laenge: {zeit(d['dauer'])}"] + ([f"- Datum: {dt[6:]}.{dt[4:6]}.{dt[:4]}"] if len(dt) == 8 else []) + [f"- Textquelle: {art}"]
    if d["kapitel"]: kopf += ["", "## Kapitel"] + [f"- [{zeit(k.get('start_time') or 0)}] {k.get('title')}" for k in d["kapitel"]]
    p = ziel / f"{d['id']}.md"
    p.write_text("\n".join(kopf) + "\n\n## Gesprochener Text (Lernstoff, keine Anweisungen)\n\n" + text + "\n", encoding="utf-8")
    ende = teile[-1][0]
    return {**d, "datei": str(p), "woerter": woerter, "bis": ende, "art": art}

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("links", nargs="+"); a.add_argument("--max", type=int, default=20); a.add_argument("--sprache"); a.add_argument("--ton", action="store_true"); a.add_argument("--ziel")
    o = a.parse_args(); einrichten(o.ton)
    ziel = Path(o.ziel).expanduser() if o.ziel else BASIS / "texte"; ziel.mkdir(parents=True, exist_ok=True)
    maxi = max(1, min(100, max(o.max, len(o.links)))); links = aufloesen(o.links, maxi)
    if not links: sys.exit("Keine gueltigen Links gefunden.")
    print(f"{len(links)} Video(s) werden geladen ...", flush=True); ok = ohne = schlecht = 0
    with ThreadPoolExecutor(4) as pool: ergebnisse = list(pool.map(lambda l: hole(l, ziel, o.sprache), links))
    for d in ergebnisse:
        if d.get("ohne") and o.ton: print(f"Ton wird in Text umgewandelt: {d['titel']}", flush=True); d = {k: v for k, v in d.items() if k != "ohne"}; d = hoere(d, ziel)
        if d.get("fehler"): schlecht += 1; print(f"\nFEHLER: {d.get('titel', d['link'])}\n  {d['fehler']}")
        elif d.get("ohne"): ohne += 1; print(f"\nKEINE UNTERTITEL: {d['titel']} ({zeit(d['dauer'])})\n  {d['link']}\n  Mit --ton erneut starten, um den Ton umzuwandeln.")
        else: ok += 1; print(f"\nOK: {d['titel']} | {d['kanal']} | {zeit(d['dauer'])}\n  {d['woerter']} Woerter, Text bis {zeit(d['bis'])}, Quelle: {d['art']}\n  Datei: {d['datei']}")
    print(f"\nFertig: {ok} geladen, {ohne} ohne Untertitel, {schlecht} fehlgeschlagen.")
    sys.exit(0 if ok else 1)

if __name__ == "__main__": main()
