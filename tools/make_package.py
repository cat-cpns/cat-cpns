#!/usr/bin/env python3
"""Seleksi dan konversi bank soal mentah menjadi paket baru (baru/paket_N).

Pemakaian:
    python3 tools/make_package.py --paket 1
    python3 tools/make_package.py            # otomatis paket berikutnya
    python3 tools/make_package.py --paket 2 --skor tools/tkp_skor.json

Skor TKP dibaca dari file JSON {kode: {A:1..5, ..., E:1..5}} hasil penilaian AI.
Script tidak mengubah teks soal/opsi mentah yang sudah lengkap.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFIX_RE = re.compile(r"\s+")

TWK_COMPOSITION = {
    "Kesimpulan Paragraf": 6,
    "Ide Pokok / Gagasan Utama": 6,
    "Kalimat Efektif": 6,
    "Tanda Baca (EYD)": 6,
    "Kata Baku": 6,
}

TIU_COMPOSITION = {
    "Kecukupan Data": 5,
    "Penalaran Analitis": 5,
    "Kesetaraan Perkalian": 3,
    "Kesetaraan Pembagian": 2,
    "Memperkuat / Memperlemah Argumen": 5,
    "Hitung Cepat": 5,
    "Figural Serial": 5,
    "Tabel": 5,
}

# Soal bergambar (figural/tabel) diambil dari mentah/tiu_gambar.json.
IMAGE_TOPICS = {"Figural Serial", "Tabel"}

TKP_COMPOSITION = {
    "Profesionalisme": 8,
    "Pelayanan Publik": 8,
    "Sosial Budaya": 7,
    "Jejaring Kerja": 7,
    "Adaptasi terhadap Perkembangan TIK": 8,
    "Anti Radikalisme": 7,
}

TKP_LABELS = {
    "PROFESIONALISME": "Profesionalisme",
    "PELAYANAN PUBLIK": "Pelayanan Publik",
    "SOSIAL BUDAYA": "Sosial Budaya",
    "JEJARING KERJA": "Jejaring Kerja",
    "TIK": "Adaptasi terhadap Perkembangan TIK",
    "ANTI RADIKALISME": "Anti Radikalisme",
}

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")

MATH_TOPICS = {
    "Kesetaraan Perkalian",
    "Kesetaraan Pembagian",
    "Kesetaraan Level Ujian",
    "Hitung Cepat",
}


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def norm_text(s: str) -> str:
    return PREFIX_RE.sub(" ", s or "").strip().lower()


def split_prefix(soal: str):
    """Pisahkan prefix '(TWK · X)' / '(TKP · X)' dari isi soal.

    Prefix dapat memuat tanda kurung bersarang, mis. '(TIU · Taksiran (Estimasi))'.
    """
    if not soal.startswith("("):
        return "", soal.strip()
    depth = 0
    for i, ch in enumerate(soal):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return soal[1:i], soal[i + 1 :].strip()
    return "", soal.strip()


def clean_question_text(v: dict, math_topic: bool = False) -> bool:
    """Saring soal mentah yang teksnya jelas rusak/tidak layak pakai."""
    _, body = split_prefix(v.get("soal", ""))
    q = v.get("pertanyaan", "") or ""
    text = body + " " + q
    if re.match(r"^\s*(?:\(\)|[A-Z]{1,3}\))", body):
        return False
    if re.search(r"\b(?:TTU|GB\)|Q\)|G\)|#)\b", text):
        return False
    if "CONTOH SOAL" in text.upper():
        return False
    if re.match(r"^\s*[A-Z]\s", body):
        return False
    if len(body) < 12:
        return False
    if math_topic:
        for opt in (v.get("pilihan") or {}).values():
            if not isinstance(opt, str):
                return False
            if "#" in opt or re.search(r"\d\s*-\s*\d", opt):
                return False
            if opt.count(" dan ") + opt.count(" = ") != 1:
                return False
    return True


def has_complete_options(v: dict, need_key: bool = True) -> bool:
    p = v.get("pilihan") or {}
    if set(p.keys()) != set("ABCDE"):
        return False
    if any(not isinstance(p[k], str) or not p[k].strip() for k in "ABCDE"):
        return False
    if need_key and v.get("jawaban") not in p:
        return False
    return True


def twk_topic(v: dict):
    m = (v.get("materi") or "").upper()
    if "KESIMPULAN" in m:
        return "Kesimpulan Paragraf"
    if "GAGASAN" in m or "IDE POKOK" in m:
        return "Ide Pokok / Gagasan Utama"
    if "KALIMAT EFEKTIF" in m:
        return "Kalimat Efektif"
    if "TANDA" in m:
        return "Tanda Baca (EYD)"
    if "KATA BAKU" in m:
        return "Kata Baku"
    return None


def tiu_gambar_topic(v: dict):
    m = (v.get("materi") or "").upper()
    if m == "FIGURAL SERIAL":
        return "Figural Serial"
    if m in ("DERET TABEL", "TABEL URUTAN"):
        return "Tabel"
    return None


def tiu_topic(v: dict):
    m = (v.get("materi") or "").upper()
    prefix, _ = split_prefix(v.get("soal", ""))
    q = (v.get("pertanyaan") or "").upper()
    if "HITUNG CEPAT" in prefix.upper():
        return "Hitung Cepat"
    if m == "KECUKUPAN DATA":
        return "Kecukupan Data"
    if m == "KESETARAAN LEVEL UJIAN":
        return "Kesetaraan Level Ujian"
    if m == "KESETARAAN PERKALIAN":
        return "Kesetaraan Perkalian"
    if m == "KESETARAAN PEMBAGIAN":
        return "Kesetaraan Pembagian"
    if m in (
        "MEMPERKUAT ARGUMEN",
        "MEMPERLEMAH ARGUMEN",
        "MEMPERKUAT & MEMPERLEMAH ARGUMEN",
    ):
        if "MEMPERKUAT" in q or "MEMPERLEMAH" in q:
            return "Memperkuat / Memperlemah Argumen"
        return None
    if m == "CAMPURAN" and "PENALARAN ANALITIS" in prefix.upper():
        return "Penalaran Analitis"
    return None


def tkp_topic(v: dict):
    m = (v.get("materi") or "").upper()
    prefix, _ = split_prefix(v.get("soal", ""))
    if m in TKP_LABELS:
        return TKP_LABELS[m]
    if m == "CAMPURAN 6 BAB":
        x = prefix.replace("TKP · ", "").strip()
        if x == "TIK":
            return "Adaptasi terhadap Perkembangan TIK"
        if x in TKP_LABELS.values():
            return x
    return None


def make_app_soal(v: dict) -> str:
    _, body = split_prefix(v.get("soal", ""))
    pertanyaan = (v.get("pertanyaan") or "").strip()
    if not pertanyaan or norm_text(pertanyaan) == norm_text(body):
        return body
    # Jangan ulangi narasi yang sudah ada di awal pertanyaan.
    if norm_text(body) and norm_text(pertanyaan).startswith(norm_text(body)):
        return pertanyaan
    return body + "<br><br>" + pertanyaan


def tiu_topik_detail(v: dict, sub: str) -> str:
    q = (v.get("pertanyaan") or "").upper()
    m = (v.get("materi") or "").upper()
    if sub == "Memperkuat / Memperlemah Argumen":
        if "MEMPERLEMAH" in q:
            return "Memperlemah Argumen"
        return "Memperkuat Argumen"
    if sub == "Tabel":
        if m == "TABEL URUTAN":
            return "Tabel Urutan"
        return "Deret Tabel"
    if sub == "Hitung Cepat":
        if m == "KESETARAAN PERKALIAN":
            return "Kesetaraan Perkalian"
        if m == "KESETARAAN PEMBAGIAN":
            return "Kesetaraan Pembagian"
    return sub


def tkp_topik_detail(v: dict, sub: str) -> str:
    prefix, _ = split_prefix(v.get("soal", ""))
    parts = [x.strip() for x in prefix.split("·")]
    if len(parts) >= 3 and parts[0].upper() == "TKP":
        detail = " · ".join(parts[2:]).strip()
        if detail and detail.upper() != "TTU - PENALARAN ANALITIS":
            return detail
    return sub


def order_candidates(canon: str, items: list) -> list:
    """Seimbangkan materi perkalian/pembagian untuk Hitung Cepat."""
    if canon != "Hitung Cepat":
        return items
    mult = [v for v in items if (v.get("materi") or "").upper() == "KESETARAAN PERKALIAN"]
    div = [v for v in items if (v.get("materi") or "").upper() == "KESETARAAN PEMBAGIAN"]
    out = []
    for i in range(max(len(mult), len(div))):
        if i < len(mult):
            out.append(mult[i])
        if i < len(div):
            out.append(div[i])
    return out


def order_by_folder(items: list) -> list:
    """Sebar soal bergambar lintas folder sumber supaya tidak sekelompok."""
    buckets = defaultdict(list)
    for v in items:
        buckets[str(v.get("paket"))].append(v)
    out = []
    for i in range(max((len(b) for b in buckets.values()), default=0)):
        for k in sorted(buckets):
            if i < len(buckets[k]):
                out.append(buckets[k][i])
    return out


def has_distinct_options(v: dict) -> bool:
    """Tolak soal yang opsinya kembar (dua opsi berisi teks sama)."""
    p = v.get("pilihan") or {}
    texts = [norm_text(p[k]) for k in "ABCDE" if k in p]
    return len(texts) == len(set(texts))


def select_unique(candidates: list, quota: int, canon: str):
    """Utamakan variasi teks soal; isi kekurangan dengan opsi berbeda."""
    ordered = order_by_folder(candidates) if canon in IMAGE_TOPICS else order_candidates(canon, candidates)
    image_aware = canon in IMAGE_TOPICS
    picked = []
    seen_text = set()
    for v in ordered:
        key = norm_text(v.get("soal", ""))
        if image_aware:
            key = (key, v.get("gambar", ""))
        if key in seen_text:
            continue
        seen_text.add(key)
        picked.append(v)
        if len(picked) == quota:
            return picked
    seen_full = {
        (norm_text(v.get("soal", "")), tuple(norm_text((v.get("pilihan") or {}).get(k, "")) for k in "ABCDE"))
        for v in picked
    }
    for v in ordered:
        if v in picked:
            continue
        full = (
            norm_text(v.get("soal", "")),
            tuple(norm_text((v.get("pilihan") or {}).get(k, "")) for k in "ABCDE"),
        )
        if full in seen_full:
            continue
        seen_full.add(full)
        picked.append(v)
        if len(picked) == quota:
            return picked
    return picked


def build_package(paket_num: int, skor_path: Path, force: bool = False) -> Path:
    rules = load_json(ROOT / "public" / "ambang_batas.json")
    expected = {s["kode"]: int(s["jumlah_soal"]) for s in rules.get("subtes", [])}
    for kode, comp in (("TWK", TWK_COMPOSITION), ("TIU", TIU_COMPOSITION), ("TKP", TKP_COMPOSITION)):
        if sum(comp.values()) != expected.get(kode):
            raise SystemExit(
                f"Komposisi {kode} ({sum(comp.values())}) tidak sesuai ambang_batas.json ({expected.get(kode)})"
            )

    index_path = ROOT / "public" / "baru" / "index.json"
    used_codes = set()
    if index_path.exists():
        paket_name = f"paket_{paket_num}"
        for kode, entry in (load_json(index_path).get("dipakai") or {}).items():
            if force and entry.get("paket") == paket_name:
                continue
            used_codes.add(kode)

    mentah_twk = load_json(ROOT / "mentah" / "twk.json")
    mentah_tiu = load_json(ROOT / "mentah" / "tiu.json")
    mentah_tkp = load_json(ROOT / "mentah" / "tkp.json")
    gambar_path = ROOT / "mentah" / "tiu_gambar.json"
    mentah_tiu_gambar = load_json(gambar_path) if gambar_path.exists() else {}

    target = ROOT / "public" / "baru" / f"paket_{paket_num}"
    if target.exists() and any(target.iterdir()) and not force:
        raise SystemExit(f"{target.relative_to(ROOT)} sudah berisi file. Pakai --force untuk menimpa.")

    def choose(category_map: dict, sources: list, subtes: str, math_check: bool = False):
        result = {}
        local_used = set(used_codes)
        for canon, quota in category_map.items():
            candidates = []
            for source, topic_fn in sources:
                for v in source.values():
                    code = v.get("id")
                    if not code or code in local_used:
                        continue
                    topic = topic_fn(v)
                    if topic != canon:
                        continue
                    if not has_complete_options(v, need_key=(subtes != "TKP")):
                        continue
                    if not has_distinct_options(v):
                        continue
                    if not clean_question_text(v, math_topic=(canon in MATH_TOPICS if math_check else False)):
                        continue
                    candidates.append(v)
            picked = select_unique(candidates, quota, canon)
            for v in picked:
                local_used.add(v["id"])
            result[canon] = picked
        return result

    twk_pick = choose(TWK_COMPOSITION, [(mentah_twk, twk_topic)], "TWK")
    tiu_pick = choose(
        TIU_COMPOSITION,
        [(mentah_tiu, tiu_topic), (mentah_tiu_gambar, tiu_gambar_topic)],
        "TIU",
        math_check=True,
    )
    tkp_pick = choose(TKP_COMPOSITION, [(mentah_tkp, tkp_topic)], "TKP")

    # Penalaran Analitis hanya punya sedikit sumber berlabel langsung di mentah.
    # Bila kurang, ambil dari sisa kandidat berprefix Penalaran Analitis (tanpa duplikasi kode).
    if len(tiu_pick.get("Penalaran Analitis", [])) < TIU_COMPOSITION["Penalaran Analitis"]:
        used_tiu = {v["id"] for vs in tiu_pick.values() for v in vs}
        missing = TIU_COMPOSITION["Penalaran Analitis"] - len(tiu_pick["Penalaran Analitis"])
        extra = []
        for v in mentah_tiu.values():
            code = v.get("id")
            if not code or code in used_codes or code in used_tiu:
                continue
            prefix, _ = split_prefix(v.get("soal", ""))
            if "PENALARAN ANALITIS" not in prefix.upper():
                continue
            if not has_complete_options(v, need_key=True):
                continue
            if not clean_question_text(v):
                continue
            extra.append(v)
        taken = select_unique(extra, missing, "Penalaran Analitis")
        tiu_pick["Penalaran Analitis"].extend(taken)
        if len(tiu_pick["Penalaran Analitis"]) < TIU_COMPOSITION["Penalaran Analitis"]:
            raise SystemExit("Stok soal Penalaran Analitis tidak cukup.")

    # Skor TKP dari file penilaian AI.
    if not skor_path.exists():
        raise SystemExit(f"File skor TKP tidak ditemukan: {skor_path}")
    skor_map = load_json(skor_path)
    missing_scores = [v["id"] for vs in tkp_pick.values() for v in vs if v["id"] not in skor_map]
    if missing_scores:
        raise SystemExit(
            "Skor TKP belum tersedia untuk kode: " + ", ".join(missing_scores)
        )

    def paket_image(src_value: str) -> str:
        """Salin gambar mentah ke img/ paket dan kembalikan path relatifnya."""
        src = ROOT / src_value
        if not src.exists():
            raise SystemExit(f"Gambar tidak ditemukan: {src_value}")
        dst_dir = target / "img"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / src.name
        if not dst.exists():
            shutil.copyfile(src, dst)
        return f"baru/{target.name}/img/{src.name}"

    def convert(v: dict, kategori: str, sub_kategori: str, topik: str) -> dict:
        opsi = {}
        for k in "ABCDE":
            val = v["pilihan"][k]
            if isinstance(val, str) and val.lower().endswith(IMAGE_EXT):
                val = paket_image(val)
            opsi[k] = val
        q = {
            "kode": v["id"],
            "gambar": paket_image(v["gambar"]) if v.get("gambar") else "",
            "soal": make_app_soal(v),
            "opsi": opsi,
            "info": {
                "kategori": kategori,
                "sub_kategori": sub_kategori,
                "topik": topik,
            },
        }
        return q

    twk_out = []
    for canon, items in twk_pick.items():
        for v in items:
            q = convert(v, "TWK", "Bahasa Indonesia", canon)
            q["info"]["jawaban_benar"] = v["jawaban"]
            twk_out.append(q)

    tiu_out = []
    for canon, items in tiu_pick.items():
        for v in items:
            q = convert(v, "TIU", canon, tiu_topik_detail(v, canon))
            q["info"]["jawaban_benar"] = v["jawaban"]
            tiu_out.append(q)

    tkp_out = []
    for canon, items in tkp_pick.items():
        for v in items:
            q = convert(v, "TKP", canon, tkp_topik_detail(v, canon))
            q["info"]["skor_opsi"] = {k: int(skor_map[v["id"]][k]) for k in "ABCDE"}
            tkp_out.append(q)

    if (len(twk_out), len(tiu_out), len(tkp_out)) != (30, 35, 45):
        raise SystemExit("Jumlah soal hasil seleksi tidak sesuai komposisi baku.")

    write_json(target / "twk.json", twk_out)
    write_json(target / "tiu.json", tiu_out)
    write_json(target / "tkp.json", tkp_out)
    print(f"Paket dibuat: {target.relative_to(ROOT)} ({len(twk_out)} TWK, {len(tiu_out)} TIU, {len(tkp_out)} TKP)")
    return target


def next_package_number() -> int:
    baru = ROOT / "public" / "baru"
    existing = []
    if baru.exists():
        for p in baru.iterdir():
            m = re.fullmatch(r"paket_(\d+)", p.name)
            if m and p.is_dir():
                existing.append(int(m.group(1)))
    return (max(existing) + 1) if existing else 1


def main():
    parser = argparse.ArgumentParser(description="Seleksi & konversi mentah menjadi baru/paket_N")
    parser.add_argument("--paket", type=int, default=None, help="Nomor paket baru (default: berikutnya)")
    parser.add_argument(
        "--skor",
        type=Path,
        default=ROOT / "tools" / "tkp_skor.json",
        help="File JSON skor TKP (default: tools/tkp_skor.json)",
    )
    parser.add_argument("--force", action="store_true", help="Timpa paket yang sudah ada")
    args = parser.parse_args()
    paket_num = args.paket if args.paket is not None else next_package_number()
    skor_path = args.skor if args.skor.is_absolute() else ROOT / args.skor
    build_package(paket_num, skor_path, force=args.force)


if __name__ == "__main__":
    main()
