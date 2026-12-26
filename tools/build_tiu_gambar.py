#!/usr/bin/env python3
"""Bangun mentah/tiu_gambar.json (soal TIU bergambar dari folder tunda.md).

Semua gambar di-crop dari slide sumber asli di
/sdcard/app/soal/instagram/dibimbingadit/TIU/.

Pemakaian:
    python3 tools/build_tiu_gambar.py --jenis figural
    python3 tools/build_tiu_gambar.py --jenis tabel
    python3 tools/build_tiu_gambar.py --folder 120
    python3 tools/build_tiu_gambar.py --force --folder 120

Setiap soal langsung disimpan ke mentah/tiu_gambar.json agar progres terlihat.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path("/sdcard/app/soal/instagram/dibimbingadit/TIU")
OUT_JSON = ROOT / "mentah" / "tiu_gambar.json"
IMG_DIR = ROOT / "mentah" / "img"

FIGURAL_FOLDERS = [
    "120", "121", "123", "124", "125", "127", "128", "131", "132", "134",
    "135", "157", "159", "162", "163", "164", "165",
]

TABEL_FOLDERS = [
    "44", "45", "46", "48", "49", "51", "72", "74", "103", "149", "150",
    "153", "254", "255", "256", "258", "260", "262", "263", "264", "265",
    "266", "267", "268", "269",
]

FIGURAL_TEXT = "Perhatikan urutan gambar berikut!"
FIGURAL_QUESTION = "Gambar yang tepat untuk mengisi kotak (5) adalah ...."


# ── util umum ────────────────────────────────────────────────────────────────

def run(cmd, input_bytes=None):
    p = subprocess.run(cmd, input=input_bytes, capture_output=True)
    return p.stdout, p.stderr


def magick(args, input_bytes=None):
    out, err = run(["magick"] + [str(a) for a in args], input_bytes)
    return out


def tesseract_text(img_path, psm=6, whitelist=None, extra=None):
    cmd = ["tesseract", str(img_path), "-", "-l", "eng", "--psm", str(psm)]
    if whitelist:
        cmd += ["-c", "tessedit_char_whitelist=" + whitelist]
    if extra:
        cmd += extra
    out, err = run(cmd)
    return out.decode("utf-8", "ignore")


def tesseract_tsv(img_path, psm=6):
    cmd = ["tesseract", str(img_path), "-", "-l", "eng", "--psm", str(psm), "tsv"]
    out, err = run(cmd)
    rows = []
    for line in out.decode("utf-8", "ignore").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12:
            continue
        try:
            left, top, width, height = (int(parts[6]), int(parts[7]),
                                        int(parts[8]), int(parts[9]))
        except ValueError:
            continue
        text = parts[11].strip()
        if not text:
            continue
        rows.append({
            "left": left, "top": top, "width": width, "height": height,
            "text": text,
            "cx": left + width / 2, "cy": top + height / 2,
        })
    return rows


def cc_components(img_path, threshold=60, area=1500, crop=None, scale=1.0):
    """Kembalikan list komponen {x,y,w,h,area,color} dari connected-components."""
    cmd = ["magick", str(img_path)]
    if crop:
        cmd += ["-crop", crop, "+repage"]
    if scale != 1.0:
        cmd += ["-resize", f"{scale * 100:.0f}%"]
    cmd += [
        "-colorspace", "gray", "-threshold", f"{threshold}%", "-negate",
        "-define", "connected-components:verbose=true",
        "-define", f"connected-components:area-threshold={area}",
        "-connected-components", "8", "null:",
    ]
    out, err = run(cmd)
    comps = []
    inv = 1.0 / scale
    for line in out.decode("utf-8", "ignore").splitlines():
        m = re.match(
            r"\s*\d+:\s+(\d+)x(\d+)([+-]\d+)([+-]\d+)\s+[\d.,]+\s+([\d.e+]+)\s+(gray\(\d+\))",
            line,
        )
        if not m:
            continue
        w, h, x, y = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        comps.append({
            "x": int(round(x * inv)), "y": int(round(y * inv)),
            "w": int(round(w * inv)), "h": int(round(h * inv)),
            "area": float(m.group(5)) * inv * inv, "color": m.group(6),
        })
    return comps


def crop_png(src, geom, out_path, resize=None, border=None):
    args = [src, "-crop", geom, "+repage"]
    if border:
        args += ["-bordercolor", "white", "-border", str(border)]
    if resize:
        args += ["-resize", resize]
    args += ["PNG24:" + str(out_path)]
    magick(args)
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise RuntimeError(f"gagal crop {src} {geom} -> {out_path}")


def image_size(path):
    p = str(path)
    if p.lower().endswith((".jpg", ".jpeg")):
        try:
            data = Path(p).read_bytes()
            i = 2
            n = len(data)
            while i + 9 < n:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                              0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h = (data[i + 5] << 8) | data[i + 6]
                    w = (data[i + 7] << 8) | data[i + 8]
                    if w and h:
                        return w, h
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    i += 2
                else:
                    seg = (data[i + 2] << 8) | data[i + 3]
                    i += 2 + seg
        except OSError:
            pass
    out, err = run(["magick", "identify", "-format", "%w %h", str(path)])
    txt = out.decode("utf-8", "ignore").strip().split()
    if len(txt) >= 2:
        return int(txt[0]), int(txt[1])
    return 0, 0


def crop_many(src, jobs):
    """Crop beberapa gambar dari satu slide dalam satu proses magick."""
    args = [str(src), "-write", "mpr:img", "+delete"]
    for geom, resize, out_path in jobs:
        sub = ["mpr:img", "-crop", geom, "+repage"]
        if resize:
            sub += ["-resize", resize]
        sub += ["-write", "PNG24:" + str(out_path)]
        args += ["("] + sub + [")"]
    args += ["null:"]
    magick(args)
    for _, _, out_path in jobs:
        if not out_path.exists() or out_path.stat().st_size == 0:
            raise RuntimeError(f"gagal crop {src} -> {out_path}")


def clean_title(folder):
    md_path = SRC / folder / "metadata.json"
    if md_path.exists():
        title = json.loads(md_path.read_text(encoding="utf-8")).get("title", "")
    else:
        title = ""
    if not title:
        cap = SRC / folder / "caption.txt"
        title = cap.read_text(encoding="utf-8", errors="ignore").splitlines()[0] if cap.exists() else ""
    title = re.sub(r"[^\x00-\x7F]+", "", title).strip()
    return re.sub(r"\s+", " ", title)


def load_out():
    if OUT_JSON.exists():
        return json.loads(OUT_JSON.read_text(encoding="utf-8"))
    return {}


def save_entry(entry_id, entry):
    data = load_out()
    existing_key = None
    max_n = 0
    for k, v in data.items():
        if k.isdigit():
            max_n = max(max_n, int(k))
        if isinstance(v, dict) and v.get("id") == entry_id:
            existing_key = k
    if existing_key is not None:
        data[existing_key] = entry
    else:
        data[str(max_n + 1)] = entry
    tmp = OUT_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, OUT_JSON)


def existing_ids():
    data = load_out()
    return {v.get("id") for v in data.values() if isinstance(v, dict)}


def apply_keys(folder, keys):
    """Perbarui field jawaban entri lama sesuai kunci hasil ekstraksi terbaru."""
    data = load_out()
    changed = False
    for v in data.values():
        if not isinstance(v, dict) or str(v.get("paket")) != folder:
            continue
        no = v.get("no")
        if isinstance(no, int) and 1 <= no <= len(keys) and keys[no - 1]:
            if v.get("jawaban") != keys[no - 1]:
                v["jawaban"] = keys[no - 1]
                changed = True
    if changed:
        tmp = OUT_JSON.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, OUT_JSON)


# ── kunci jawaban dari kotak huruf di slide kunci ───────────────────────────

def ocr_box_interior(slide_path, c):
    """OCR huruf di dalam kotak kunci (c = bbox interior putih)."""
    gw, gh = c["w"], c["h"]
    if gw < 18 or gh < 18:
        return None
    variants = [(c["x"], c["y"], gw, gh)]
    if gw > 30 and gh > 26:
        variants.append((c["x"] - 2, c["y"] - 2, gw + 4, gh + 4))
        variants.append((c["x"] + 2, c["y"] + 2, gw - 4, gh - 4))
    for vx, vy, vw, vh in variants:
        png = magick([slide_path, "-crop", f"{vw}x{vh}+{vx}+{vy}", "+repage",
                      "-resize", "300%", "-colorspace", "gray", "png:-"])
        for psm in (6, 8, 10, 13):
            out, err = run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(psm),
                            "-c", "tessedit_char_whitelist=ABCDE"], png)
            txt = out.decode("utf-8", "ignore").strip().upper()
            for ch_ in txt:
                if ch_ in "ABCDE":
                    return ch_
    return None


def batch_ocr_boxes(items):
    """OCR semua kotak kunci dalam satu panggilan tesseract.

    items: list of (slide_path, box). Kembalikan list huruf (atau None).
    """
    if not items:
        return []
    work = IMG_DIR / "_work"
    work.mkdir(parents=True, exist_ok=True)
    combined = work / "kb_all.png"
    args = []
    for path, c in items:
        gw, gh = c["w"], c["h"]
        geom = f"{gw}x{gh}+{c['x']}+{c['y']}"
        args += ["(", str(path), "-crop", geom, "+repage",
                 "-resize", "150%", "-colorspace", "gray", ")"]
    args += ["-bordercolor", "white", "-border", "10", "+append",
             "PNG24:" + str(combined)]
    magick(args)
    chars = []
    for psm in (6, 7):
        txt = tesseract_text(combined, psm=psm, whitelist="ABCDE")
        chars = [ch for ch in txt.upper() if ch in "ABCDE"]
        if len(chars) == len(items):
            break
    try:
        os.remove(combined)
    except OSError:
        pass
    if len(chars) == len(items):
        return chars
    # fallback: OCR per kotak
    return [ocr_box_interior(path, c) for path, c in items]


def extract_keys(folder, key_slides, jenis="figural"):
    """Deteksi kotak huruf kunci lewat connected-components lalu OCR isinya."""
    keys = {}
    all_items = []
    per_slide = []
    for s in key_slides:
        path = SRC / folder / f"{s:02d}.jpg"
        if jenis == "figural":
            W, H = image_size(path)
            ss = W / 2160.0
            comps = cc_components(path, threshold=60, area=150, scale=734.0 / W)
            boxes = [c for c in comps if c["color"] == "gray(0)"
                     and 50 * ss <= c["w"] <= 78 * ss
                     and 38 * ss <= c["h"] <= 64 * ss
                     and c["x"] >= 450 * ss and c["area"] >= 1800 * ss * ss]
        else:
            comps = cc_components(path, threshold=60, area=800, scale=1.0)
            boxes = [c for c in comps if c["color"] == "gray(0)"
                     and 32 <= c["w"] <= 75 and 36 <= c["h"] <= 75
                     and c["area"] >= 1500
                     and 0.65 <= c["w"] / c["h"] <= 1.5
                     and c["x"] >= 380 and 80 <= c["y"] <= 1250]
        # dedupe & urutkan atas->bawah, kiri->kanan
        boxes.sort(key=lambda c: (c["y"], c["x"]))
        uniq = []
        for c in boxes:
            if uniq and abs(c["y"] - uniq[-1]["y"]) < 10 and abs(c["x"] - uniq[-1]["x"]) < 10:
                continue
            uniq.append(c)
        per_slide.append((s, len(uniq)))
        all_items.extend((path, c) for c in uniq)
    all_letters = batch_ocr_boxes(all_items)
    idx = 0
    for s, cnt in per_slide:
        keys[s] = all_letters[idx:idx + cnt]
        idx += cnt
    return keys


# ── TABEL: deteksi tabel, blok soal, prompt + opsi ─────────────────────────

def slide_profile(slide_path):
    W, H = image_size(slide_path)
    sw, sh = W // 2, H // 2
    raw = magick([slide_path, "-resize", "50%", "-colorspace", "gray",
                  "-depth", "8", "gray:-"])
    if len(raw) < sw * sh:
        sw = W // 2
        sh = len(raw) // sw if sw else 0
    counts = []
    for y in range(sh):
        row = raw[y * sw:(y + 1) * sw]
        dl = sum(1 for v in row[:sw // 2] if v < 120)
        dr = sum(1 for v in row[sw // 2:] if v < 120)
        counts.append((dl, dr))
    return W, H, sw, sh, counts


def heading_up(counts, sw, table_top, col, gap_max=10, y_min=0):
    """Cari blok teks heading di atas tabel. Kembalikan (top, bottom) px asli."""
    sh = len(counts)
    start = max(0, min(sh - 1, table_top // 2 - 2))
    limit = max(0, min(sh - 1, y_min // 2))

    def dark(y):
        dl, dr = counts[y]
        if col == "L":
            return dl
        if col == "R":
            return dr
        return dl + dr

    top = None
    last = None
    for y in range(start, limit - 1, -1):
        dl, dr = counts[y]
        if dl + dr > 0.55 * sw:
            break
        if dark(y) >= 2:
            top = y
            last = y
        elif top is not None and (last - y) > gap_max:
            break
    if top is None:
        return None
    bottom = top
    gap = 0
    y = top + 1
    while y <= start:
        dl, dr = counts[y]
        if dl + dr > 0.55 * sw:
            break
        if dark(y) >= 2:
            bottom = y
            gap = 0
        else:
            gap += 1
            if gap > 2:
                break
        y += 1
    return top * 2, bottom * 2 + 1


def slide_questions(slide_path):
    """Deteksi tabel dan bagi menjadi blok soal (5 soal per slide)."""
    W, H, sw, sh, counts = slide_profile(slide_path)
    comps = cc_components(slide_path, threshold=80, area=500)
    tables = [c for c in comps if c["color"] == "gray(255)"
              and 120 <= c["w"] <= 600 and 70 <= c["h"] <= 600
              and c["area"] >= 500]
    if not tables:
        return [], (W, H)
    two_col = any((t["x"] + t["w"] / 2) > 520 for t in tables)
    qs = []
    if two_col:
        rows = []
        for t in sorted(tables, key=lambda t: (t["y"], t["x"])):
            if rows and abs(t["y"] - rows[-1][0]["y"]) < 80:
                rows[-1].append(t)
            else:
                rows.append([t])
        for ri, row in enumerate(rows):
            row.sort(key=lambda t: t["x"])
            for t in row:
                col = "L" if (t["x"] + t["w"] / 2) < 540 else "R"
                # batas atas scan = dasar tabel soal sebelumnya di kolom yang sama
                prev_bottom = 150
                for pq in qs:
                    if pq["col"] == col:
                        pt = pq["tables"][0]
                        if pt["y"] < t["y"]:
                            prev_bottom = max(prev_bottom, pt["y"] + pt["h"])
                hd = heading_up(counts, sw, t["y"], col, gap_max=10, y_min=prev_bottom)
                qs.append({
                    "tables": [t], "kind": "2col", "col": col,
                    "heading_top": hd[0] if hd else max(0, t["y"] - 80),
                    "heading_bottom": hd[1] if hd else max(0, t["y"] - 50),
                })
        # urutan baca: baris atas->bawah, kiri->kanan sudah terjaga dari rows
        # tentukan batas bawah region tiap soal = heading soal berikutnya di kolom sama
        for i, q in enumerate(qs):
            t = q["tables"][0]
            col = q["col"]
            next_tops = [q2["heading_top"] for q2 in qs[i + 1:]
                         if q2["col"] == col and q2["heading_top"] > q["heading_top"]]
            y0 = t["y"] + t["h"] + 3
            y1 = (min(next_tops) - 5) if next_tops else min(t["y"] + t["h"] + 185, 1278)
            if y1 < y0 + 25:
                y1 = y0 + 80
            if col == "L":
                x0 = max(0, t["x"] - 22)
                x1 = 535
            else:
                x0 = 545
                x1 = 1078
            q["region"] = (x0, y0, x1 - x0, y1 - y0)
    else:
        groups = []
        for t in sorted(tables, key=lambda t: (t["y"], t["x"])):
            placed = False
            for g in groups:
                if abs(t["y"] - g[0]["y"]) < 50:
                    g.append(t)
                    placed = True
                    break
            if not placed:
                groups.append([t])
        prev_bottom = 150
        for gi, g in enumerate(groups):
            g.sort(key=lambda t: t["x"])
            ty = min(t["y"] for t in g)
            gap = 17 if len(g) >= 2 else 11
            hd = heading_up(counts, sw, ty, "all", gap_max=gap, y_min=prev_bottom)
            qs.append({
                "tables": g, "kind": "1col", "col": "all",
                "heading_top": hd[0] if hd else max(0, ty - 80),
                "heading_bottom": hd[1] if hd else max(0, ty - 50),
            })
            prev_bottom = max(t["y"] + t["h"] for t in g)
        for i, q in enumerate(qs):
            g = q["tables"]
            tr = max(t["x"] + t["w"] for t in g)
            tb = max(t["y"] + t["h"] for t in g)
            next_tops = [q2["heading_top"] for q2 in qs[i + 1:]]
            x0 = tr + 8
            y0 = q["heading_bottom"] + 6
            y1 = (min(next_tops) - 5) if next_tops else min(tb + 150, 1285)
            if y1 < y0 + 25:
                y1 = y0 + 80
            q["region"] = (x0, y0, 1078 - x0, y1 - y0)
    return qs, (W, H)


def ocr_region(slide_path, rect, psm=6, resize=None):
    x, y, w, h = rect
    args = [slide_path, "-crop", f"{w}x{h}+{x}+{y}", "+repage",
            "-trim", "+repage"]
    if resize:
        args += ["-resize", resize]
    args += ["-colorspace", "gray", "png:-"]
    png = magick(args)
    if not png:
        return ""
    out, err = run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(psm)], png)
    return out.decode("utf-8", "ignore").strip()


def normalize_opt_text(text):
    """Perbaiki label opsi yang salah baca (4. -> A., R. -> B., dst.)."""
    t = text
    t = re.sub(r"(^|\s)[4N1]\s*[.,]\s*(?=-?\d)", r"\1A. ", t)
    t = re.sub(r"(^|\s)[R8]\s*[.,]\s*(?=-?\d)", r"\1B. ", t)
    t = re.sub(r"(^|\s)[€£(]\s*[.,]\s*(?=-?\d)", r"\1C. ", t)
    t = re.sub(r"(^|\s)F\s*[.,]\s*(?=-?\d)", r"\1E. ", t)
    return t


STOP_RE = re.compile(
    r"^(?:\d+[.)]\s*\(|\(Tabel|\(Deret|Perhatikan\b)"
    r"|dibimbingadit|JadiASN|Pembahasan lengkap",
    re.I,
)


def _clean_lines(text):
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if not re.search(r"[A-Za-z0-9]", s):
            continue
        if not re.search(r"\d", s) and len(re.findall(r"[A-Za-z]", s)) <= 1:
            continue
        out.append(s)
    return out


def split_opt_block(text):
    """Pisahkan prompt dan blok opsi dari teks OCR. Kembalikan (prompt, opt, raw)."""
    lines = _clean_lines(text)
    opt_re = re.compile(r"(?:^|\s)[A-Ea-e4N1R8€£&(F]\s*[.,]\s*-?\d")
    opt_start = None
    for i, ln in enumerate(lines):
        if opt_re.search(ln):
            opt_start = i
            break
    if opt_start is None:
        for i, ln in enumerate(lines):
            if len(re.findall(r"-?\d+", ln)) >= 4:
                opt_start = i
                break
    if opt_start is None:
        return None, None, text
    prompt_lines = [re.sub(r"^[)\]}|,.;:]+\s*", "", ln) for ln in lines[:opt_start]]
    prompt = " ".join(prompt_lines).strip()
    opt_lines = []
    for ln in lines[opt_start:]:
        if STOP_RE.search(ln):
            break
        opt_lines.append(ln)
    opt_text = normalize_opt_text(" ".join(opt_lines))
    return prompt, opt_text, text


def parse_prompt_options(text):
    prompt, opt_text, raw = split_opt_block(text)
    if opt_text is None:
        return None, None, text
    nums = re.findall(r"-?\d+", opt_text)
    return prompt, nums, text


def clean_prompt(p):
    p = re.sub(r"\s+", " ", p or "").strip()
    p = re.sub(r"\s+([.,;:?!])", r"\1", p)
    p = re.sub(r"\s*[.…]{2,}\s*$", " ...", p)
    # perbaiki kata yang terpotong di tepi crop / salah baca umum
    for bad, good in ((r"\byada\b", "pada"), (r"\bika\b", "jika"),
                      (r"\belisih\b", "selisih"), (r"\bumlah\b", "jumlah"),
                      (r"\buku\b", "suku"), (r"\bola\b", "pola")):
        p = re.sub(bad, good, p)
    p = re.sub(r"\s*[.…]{2,}\s*$", " ...", p)
    return p.strip()


def options_valid(text):
    prompt, opt_text, raw = split_opt_block(text)
    if opt_text is None:
        return False
    if len(re.findall(r"-?\d+", opt_text)) != 5:
        return False
    # tolak token angka yang bercampur huruf (mis. '1ll')
    for tok in re.findall(r"\S+", opt_text):
        core = tok.strip(".,;:()[]{}")
        core = re.sub(r"^[A-Za-z€£&]+[.,:]?", "", core)
        if re.search(r"\d+[A-Za-z]", core):
            return False
    return True


def fix_options(slide_path, rect, text):
    """Kembalikan (prompt, [5 angka], raw_text)."""
    candidates = [text]
    prompt, nums, raw = parse_prompt_options(text)
    if options_valid(text):
        return clean_prompt(prompt), nums, raw
    W, H = image_size(slide_path)
    x, y, w, h = rect
    rects = [rect]
    for lx, ty, rx, by in ((30, 10, 40, 60), (0, 10, 30, 60),
                           (50, 10, 60, 60), (30, 10, 40, 16)):
        x0, y0 = max(0, x - lx), max(0, y - ty)
        x1, y1 = min(W, x + w + rx), min(H, y + h + by)
        rects.append((x0, y0, x1 - x0, y1 - y0))
    # coba ulang beberapa mode OCR pada region (termasuk crop diperluas)
    for r in rects:
        for resize, psm in ((None, 6), ("200%", 6), (None, 11),
                            ("200%", 11), (None, 4)):
            txt = ocr_region(slide_path, r, psm=psm, resize=resize)
            if options_valid(txt):
                prompt2, nums2, raw2 = parse_prompt_options(txt)
                return clean_prompt(prompt2), nums2, raw2
            if txt:
                candidates.append(txt)
    for c in candidates:
        if options_valid(c):
            prompt2, nums2, raw2 = parse_prompt_options(c)
            return clean_prompt(prompt2), nums2, raw2
    return clean_prompt(prompt), nums, raw


# ── FIGURAL SERIAL ───────────────────────────────────────────────────────────

def build_figural(folder, force=False, verbose=True):
    done_ids = existing_ids()
    if not force and all(f"tiu-{folder}-{q:02d}" in done_ids for q in range(1, 16)):
        if verbose:
            print(f"[{folder}] sudah lengkap, lewati", flush=True)
        return
    title = clean_title(folder)
    keys = extract_keys(folder, [17, 18, 19], jenis="figural")
    all_keys = []
    for s in (17, 18, 19):
        all_keys.extend(keys.get(s, []))
    if verbose:
        print(f"[{folder}] kunci: {all_keys}", flush=True)
    if len(all_keys) != 15 or any(k is None for k in all_keys):
        print(f"[{folder}] PERINGATAN: kunci tidak lengkap ({all_keys})", flush=True)

    for q in range(1, 16):
        eid = f"tiu-{folder}-{q:02d}"
        if not force and eid in done_ids:
            continue
        slide = SRC / folder / f"{q:02d}.jpg"
        W, H = image_size(slide)
        ss = W / 2160.0
        comps = cc_components(slide, threshold=60, area=2000, scale=734.0 / W)
        cands = [c for c in comps if c["color"] == "gray(0)"
                 and c["w"] >= 0.08 * W and c["h"] >= 0.06 * H
                 and c["w"] < 0.6 * W and c["h"] < 0.6 * H]
        rows = []
        for c in sorted(cands, key=lambda c: (c["y"], c["x"])):
            placed = False
            for r in rows:
                if abs(c["y"] - r[0]["y"]) < 0.035 * W:
                    r.append(c)
                    placed = True
                    break
            if not placed:
                rows.append([c])

        def similar(boxes):
            ws = [c["w"] for c in boxes]
            hs = [c["h"] for c in boxes]
            return max(ws) / min(ws) <= 1.15 and max(hs) / min(hs) <= 1.15

        strip = None
        for r in rows:
            big = sorted(r, key=lambda c: c["area"], reverse=True)[:5]
            if len(big) == 5 and similar(big):
                strip = big
                break
        if strip is None:
            print(f"[{folder}] {q:02d} GAGAL deteksi kotak: baris strip tidak ditemukan", flush=True)
            continue
        sy = max(c["y"] + c["h"] for c in strip)
        below = [sorted(r, key=lambda c: c["area"], reverse=True)
                 for r in rows if min(c["y"] for c in r) > sy - 20]
        row1 = None
        row2 = None
        for r in below:
            if len(r) >= 3:
                big = r[:3]
                if similar(big):
                    row1 = big
                    break
        if row1 is not None:
            row1_bottom = max(c["y"] for c in row1)
            for r in below:
                if min(c["y"] for c in r) > row1_bottom + 50 and len(r) >= 2:
                    big = r[:2]
                    if similar(big):
                        row2 = big
                        break
        if row1 is None or row2 is None:
            print(f"[{folder}] {q:02d} GAGAL deteksi kotak: opsi tidak lengkap", flush=True)
            continue
        strip.sort(key=lambda c: c["x"])
        opts = sorted(row1, key=lambda c: c["x"]) + sorted(row2, key=lambda c: c["x"])
        rows = []
        for c in opts:
            if rows and abs(c["y"] - rows[-1][0]["y"]) < 120:
                rows[-1].append(c)
            else:
                rows.append([c])
        opts = [c for row in rows for c in sorted(row, key=lambda c: c["x"])]

        # strip soal (5 kotak + label nomor di bawahnya)
        mg = int(round(12 * ss))
        mb = int(round(78 * ss))
        x0 = min(c["x"] for c in strip) - mg
        y0 = min(c["y"] for c in strip) - mg
        x1 = max(c["x"] + c["w"] for c in strip) + mg
        y1 = max(c["y"] + c["h"] for c in strip) + mb
        soal_name = f"{folder}_{q:02d}_soal.png"
        soal_rel = f"mentah/img/{soal_name}"
        jobs = [(f"{x1 - x0}x{y1 - y0}+{x0}+{y0}", "1400x>", IMG_DIR / soal_name)]
        pilihan = {}
        for letter, c in zip("ABCDE", opts):
            opt_name = f"{folder}_{q:02d}_{letter}.png"
            opt_rel = f"mentah/img/{opt_name}"
            jobs.append((f"{c['w'] + 2 * mg}x{c['h'] + 2 * mg}+{c['x'] - mg}+{c['y'] - mg}",
                         "x420", IMG_DIR / opt_name))
            pilihan[letter] = opt_rel
        crop_many(slide, jobs)

        entry = {
            "id": eid,
            "soal": f"(TIU · Figural Serial) {FIGURAL_TEXT}",
            "pertanyaan": FIGURAL_QUESTION,
            "pilihan": pilihan,
            "gambar": soal_rel,
            "jawaban": all_keys[q - 1] if q - 1 < len(all_keys) else None,
            "paket": folder,
            "no": q,
            "materi": "FIGURAL SERIAL",
            "judul_paket": title,
            "tipe": "paket",
        }
        save_entry(eid, entry)
        if verbose:
            print(f"[{folder}] {q:02d} ok kunci={entry['jawaban']}", flush=True)


# ── TABEL: bangun entri ──────────────────────────────────────────────────────

def build_tabel(folder, force=False, verbose=True):
    done_ids = existing_ids()
    if not force and all(f"tiu-{folder}-{q:02d}" in done_ids for q in range(1, 51)):
        if verbose:
            print(f"[{folder}] sudah lengkap, lewati", flush=True)
        return
    title = clean_title(folder)
    label = "Tabel Urutan" if "TABEL URUTAN" in title.upper() else "Deret Tabel"
    materi = label.upper()
    keys_map = extract_keys(folder, list(range(11, 20)), jenis="tabel")
    keys = []
    for s in range(11, 20):
        keys.extend(keys_map.get(s, []))
    if verbose:
        print(f"[{folder}] {label} kunci {len(keys)}: {''.join(k or '?' for k in keys)}", flush=True)
    if len(keys) != 50 or any(k is None for k in keys):
        print(f"[{folder}] PERINGATAN: kunci tidak lengkap ({len(keys)})", flush=True)
    if not force:
        apply_keys(folder, keys)

    for slide_no in range(1, 11):
        slide = SRC / folder / f"{slide_no:02d}.jpg"
        if not force:
            base = (slide_no - 1) * 5 + 1
            if all(f"tiu-{folder}-{base + i:02d}" in done_ids for i in range(5)):
                continue
        qs, (W, H) = slide_questions(slide)
        if len(qs) != 5:
            print(f"[{folder}] slide {slide_no:02d} GAGAL: {len(qs)} soal terdeteksi", flush=True)
            continue
        jobs = []
        for i, q in enumerate(qs):
            no = (slide_no - 1) * 5 + i + 1
            g = q["tables"]
            tx = min(t["x"] for t in g)
            ty = min(t["y"] for t in g)
            tr = max(t["x"] + t["w"] for t in g)
            tb = max(t["y"] + t["h"] for t in g)
            pad_top = 44 if len(g) >= 2 else 6
            x0 = max(0, tx - 8)
            y0 = max(0, ty - pad_top)
            x1 = min(W, tr + 8)
            y1 = min(H, tb + 8)
            jobs.append((f"{x1 - x0}x{y1 - y0}+{x0}+{y0}", "200%",
                         IMG_DIR / f"{folder}_{no:02d}_tabel.png"))
        crop_many(slide, jobs)
        for i, q in enumerate(qs):
            no = (slide_no - 1) * 5 + i + 1
            eid = f"tiu-{folder}-{no:02d}"
            if not force and eid in done_ids:
                continue
            text = ocr_region(slide, q["region"], psm=6)
            prompt, nums, raw = fix_options(slide, q["region"], text)
            if nums is None or len(nums) != 5:
                print(f"[{folder}] {no:02d} GAGAL opsi: prompt={prompt!r} raw={raw!r}", flush=True)
                continue
            if not prompt:
                print(f"[{folder}] {no:02d} GAGAL prompt kosong: raw={raw!r}", flush=True)
                continue
            if not prompt.endswith("..."):
                prompt = prompt.rstrip(". ") + " ..."
            narrative = "Perhatikan tabel berikut!"
            if label == "Deret Tabel" and len(q["tables"]) >= 2:
                narrative = "Perhatikan pola kotak berikut!"
            entry = {
                "id": eid,
                "soal": f"(TIU · {label}) {narrative}",
                "pertanyaan": prompt,
                "pilihan": dict(zip("ABCDE", nums)),
                "gambar": f"mentah/img/{folder}_{no:02d}_tabel.png",
                "jawaban": keys[no - 1] if no - 1 < len(keys) else None,
                "paket": folder,
                "no": no,
                "materi": materi,
                "judul_paket": title,
                "tipe": "paket",
            }
            save_entry(eid, entry)
            if verbose:
                print(f"[{folder}] {no:02d} ok kunci={entry['jawaban']}", flush=True)


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jenis", choices=["figural", "tabel", "semua"], default="semua")
    ap.add_argument("--folder", action="append", default=None)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    IMG_DIR.mkdir(parents=True, exist_ok=True)

    folders = []
    if args.folder:
        folders = args.folder
    else:
        if args.jenis in ("figural", "semua"):
            folders += FIGURAL_FOLDERS
        if args.jenis in ("tabel", "semua"):
            folders += TABEL_FOLDERS

    for f in folders:
        if f in FIGURAL_FOLDERS:
            build_figural(f, force=args.force)
        else:
            build_tabel(f, force=args.force)


if __name__ == "__main__":
    main()
