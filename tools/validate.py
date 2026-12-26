#!/usr/bin/env python3
"""Validasi paket baru (ketat), paket lawas (longgar), dan indeks.

Pemakaian:
    python3 tools/validate.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEW_DIR = ROOT / "public" / "baru"
OLD_DIR = ROOT / "public" / "data" / "paket_lawas"
INDEX_PATH = NEW_DIR / "index.json"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")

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
# Paket yang dibuat sebelum soal bergambar masuk memakai komposisi TIU lama.
TIU_COMPOSITION_PER_PAKET = {
    "paket_1": {
        "Kecukupan Data": 5,
        "Penalaran Analitis": 5,
        "Kesetaraan Perkalian": 5,
        "Kesetaraan Pembagian": 5,
        "Kesetaraan Level Ujian": 5,
        "Memperkuat / Memperlemah Argumen": 5,
        "Hitung Cepat": 5,
    }
}
TKP_COMPOSITION = {
    "Profesionalisme": 8,
    "Pelayanan Publik": 8,
    "Sosial Budaya": 7,
    "Jejaring Kerja": 7,
    "Adaptasi terhadap Perkembangan TIK": 8,
    "Anti Radikalisme": 7,
}
FILES = {"twk.json": "TWK", "tiu.json": "TIU", "tkp.json": "TKP"}
PREFIX_RE = re.compile(r"\s+")


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def norm_text(s: str) -> str:
    return PREFIX_RE.sub(" ", s or "").strip().lower()


def split_prefix(soal: str):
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


def expected_soal(v: dict) -> str:
    _, body = split_prefix(v.get("soal", ""))
    pertanyaan = (v.get("pertanyaan") or "").strip()
    if not pertanyaan or norm_text(pertanyaan) == norm_text(body):
        return body
    if norm_text(body) and norm_text(pertanyaan).startswith(norm_text(body)):
        return pertanyaan
    return body + "<br><br>" + pertanyaan


def is_image_value(value) -> bool:
    return isinstance(value, str) and value.strip().lower().endswith(IMAGE_EXT)


def check_image_path(value: str, where: str, errors: list) -> None:
    if not value:
        return
    p = Path(value)
    full = p if p.is_absolute() else ROOT / "public" / p
    if not full.exists():
        errors.append(f"{where}: file gambar tidak ada: {value}")


def check_options(opsi, where: str, errors: list, require_all: bool = True) -> bool:
    if not isinstance(opsi, dict):
        errors.append(f"{where}: opsi harus berupa objek")
        return False
    keys = set(opsi.keys())
    if require_all and keys != set("ABCDE"):
        errors.append(f"{where}: opsi harus berisi A-E lengkap (ditemukan {sorted(keys)})")
        return False
    if not keys:
        errors.append(f"{where}: opsi kosong")
        return False
    for k, val in opsi.items():
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{where}: opsi {k} kosong/invalid")
            return False
        if is_image_value(val):
            check_image_path(val, f"{where} opsi {k}", errors)
    return True


def load_mentah():
    out = {}
    for filename, kategori in FILES.items():
        path = ROOT / "mentah" / filename
        if not path.exists():
            out[kategori] = {}
            continue
        data = load_json(path)
        out[kategori] = {v["id"]: v for v in data.values() if isinstance(v, dict) and v.get("id")}
    # Soal TIU bergambar (figural/tabel) ada di file terpisah.
    gambar_path = ROOT / "mentah" / "tiu_gambar.json"
    if gambar_path.exists():
        data = load_json(gambar_path)
        for v in data.values() if isinstance(data, dict) else data:
            if isinstance(v, dict) and v.get("id"):
                out.setdefault("TIU", {}).setdefault(v["id"], v)
    return out


def validate_new_package(folder: Path, rules: dict, mentah: dict, errors: list):
    paket_name = folder.name
    counts = {}
    kode_in_package = set()
    comp_counter = {}

    for filename, kategori in FILES.items():
        path = folder / filename
        if not path.exists():
            errors.append(f"{paket_name}/{filename}: file tidak ada")
            continue
        try:
            arr = load_json(path)
        except Exception as e:
            errors.append(f"{paket_name}/{filename}: JSON tidak valid ({e})")
            continue
        if not isinstance(arr, list):
            errors.append(f"{paket_name}/{filename}: harus berupa array objek")
            continue
        counts[kategori] = len(arr)
        comp_counter[kategori] = Counter()

        for idx, q in enumerate(arr, 1):
            where = f"{paket_name}/{filename} no {idx}"
            if not isinstance(q, dict):
                errors.append(f"{where}: bukan objek")
                continue
            kode = q.get("kode")
            if not isinstance(kode, str) or not kode.strip():
                errors.append(f"{where}: field kode wajib ada")
            else:
                if kode in kode_in_package:
                    errors.append(f"{where}: kode duplikat dalam paket: {kode}")
                kode_in_package.add(kode)

            if not isinstance(q.get("soal"), str) or not q["soal"].strip():
                errors.append(f"{where}: field soal wajib ada dan tidak kosong")

            opsi_ok = check_options(q.get("opsi"), where, errors, require_all=True)

            if q.get("gambar", ""):
                check_image_path(str(q.get("gambar")), where, errors)

            info = q.get("info")
            if not isinstance(info, dict):
                errors.append(f"{where}: field info wajib berupa objek")
                continue
            if info.get("kategori") != kategori:
                errors.append(f"{where}: info.kategori harus {kategori} (ditemukan {info.get('kategori')!r})")

            sub = info.get("sub_kategori")
            comp_key = info.get("topik") if kategori == "TWK" else sub
            comp_counter[kategori][comp_key] += 1

            mv = mentah.get(kategori, {}).get(kode)
            if kode and mv is None:
                errors.append(f"{where}: kode {kode} tidak ditemukan di mentah/{filename}")

            regenerasi = q.get("regenerasi") is True
            if regenerasi:
                if mv is None:
                    errors.append(f"{where}: regenerasi tanpa soal mentah asli")
                elif q.get("soal", "").strip() != expected_soal(mv).strip():
                    errors.append(f"{where}: teks soal regenerasi berbeda dari teks soal mentah asli")

            if kategori in ("TWK", "TIU"):
                jb = info.get("jawaban_benar")
                if not isinstance(jb, str) or not jb or jb not in (q.get("opsi") or {}):
                    errors.append(f"{where}: info.jawaban_benar tidak ada di opsi")
                if mv is not None:
                    mj = mv.get("jawaban")
                    if mj and mj in (mv.get("pilihan") or {}) and jb != mj:
                        errors.append(
                            f"{where}: info.jawaban_benar ({jb}) tidak sama dengan jawaban mentah ({mj})"
                        )
                if regenerasi and not (isinstance(jb, str) and jb in (q.get("opsi") or {})):
                    errors.append(f"{where}: soal regenerasi wajib punya satu jawaban benar yang valid")
            else:  # TKP
                skor = info.get("skor_opsi")
                if not isinstance(skor, dict) or set(skor.keys()) != set("ABCDE"):
                    errors.append(f"{where}: info.skor_opsi harus lengkap untuk A-E")
                else:
                    vals = []
                    for k in "ABCDE":
                        val = skor[k]
                        if isinstance(val, bool) or not isinstance(val, int) or not (1 <= val <= 5):
                            errors.append(f"{where}: skor_opsi[{k}] harus bilangan bulat 1-5")
                        else:
                            vals.append(val)
                    fives = [k for k in "ABCDE" if skor.get(k) == 5]
                    if len(fives) != 1:
                        errors.append(f"{where}: skor_opsi harus punya tepat satu opsi bernilai 5")
                    elif mv is not None:
                        mj = mv.get("jawaban")
                        if mj in (mv.get("pilihan") or {}) and fives[0] != mj:
                            errors.append(
                                f"{where}: opsi bernilai 5 ({fives[0]}) tidak sama dengan jawaban mentah ({mj})"
                            )
                    if regenerasi and len(fives) != 1:
                        errors.append(f"{where}: soal TKP regenerasi wajib punya tepat satu opsi bernilai 5")

    # Jumlah soal per subtes dari ambang_batas.json.
    for subtes in rules.get("subtes", []):
        kode = subtes["kode"]
        expected = int(subtes["jumlah_soal"])
        got = counts.get(kode, 0)
        if got != expected:
            errors.append(f"{paket_name}/{kode.lower()}.json: jumlah soal {got}, seharusnya {expected}")
    total_expected = int((rules.get("total") or {}).get("jumlah_soal", 0))
    total_got = sum(counts.values())
    if total_expected and total_got != total_expected:
        errors.append(f"{paket_name}: total soal {total_got}, seharusnya {total_expected}")

    # Komposisi baku per topik/kategori.
    for kategori, comp in (
        ("TWK", TWK_COMPOSITION),
        ("TIU", TIU_COMPOSITION_PER_PAKET.get(paket_name, TIU_COMPOSITION)),
        ("TKP", TKP_COMPOSITION),
    ):
        cc = comp_counter.get(kategori, Counter())
        for topic, n in comp.items():
            if cc.get(topic, 0) != n:
                errors.append(
                    f"{paket_name}/{kategori}: komposisi {topic} = {cc.get(topic, 0)}, seharusnya {n}"
                )


def validate_old_packages(errors: list):
    if not OLD_DIR.exists():
        errors.append("Folder data/paket_lawas tidak ada")
        return
    for folder in sorted(p for p in OLD_DIR.iterdir() if p.is_dir() and re.fullmatch(r"paket_\d+", p.name)):
        for filename, kategori in FILES.items():
            path = folder / filename
            if not path.exists():
                continue
            paket_name = folder.name
            try:
                arr = load_json(path)
            except Exception as e:
                errors.append(f"lawas/{paket_name}/{filename}: JSON tidak valid ({e})")
                continue
            if not isinstance(arr, list):
                errors.append(f"lawas/{paket_name}/{filename}: harus berupa array")
                continue
            for idx, q in enumerate(arr, 1):
                where = f"lawas/{paket_name}/{filename} no {idx}"
                if not isinstance(q, dict):
                    errors.append(f"{where}: bukan objek")
                    continue
                if not isinstance(q.get("soal"), str) or not q["soal"].strip():
                    errors.append(f"{where}: field soal tidak ada/kosong")
                opsi = q.get("opsi")
                if not isinstance(opsi, dict) or not opsi:
                    errors.append(f"{where}: field opsi tidak ada/kosong")
                    opsi = {}
                else:
                    for k, val in opsi.items():
                        if is_image_value(val):
                            check_image_path(val, f"{where} opsi {k}", errors)
                info = q.get("info")
                if not isinstance(info, dict):
                    errors.append(f"{where}: field info tidak ada")
                    continue
                if info.get("kategori") != kategori:
                    errors.append(f"{where}: info.kategori harus {kategori}")
                jb = info.get("jawaban_benar")
                skor = info.get("skor_opsi")
                if jb is None and skor is None:
                    errors.append(f"{where}: wajib punya jawaban_benar atau skor_opsi")
                if jb is not None and jb not in opsi:
                    errors.append(f"{where}: jawaban_benar {jb!r} tidak ada di opsi")
                if kategori == "TKP" and skor is None and jb is None:
                    errors.append(f"{where}: TKP wajib punya skor_opsi")
                if q.get("gambar", ""):
                    check_image_path(str(q.get("gambar")), where, errors)


def expected_index() -> dict:
    dipakai = {}
    for folder in sorted(
        (p for p in NEW_DIR.iterdir() if p.is_dir() and re.fullmatch(r"paket_\d+", p.name)),
        key=lambda p: int(p.name.split("_")[1]),
    ):
        no = 0
        for filename in ("twk.json", "tiu.json", "tkp.json"):
            path = folder / filename
            if not path.exists():
                continue
            try:
                arr = load_json(path)
            except Exception:
                continue
            for q in arr:
                no += 1
                if not isinstance(q, dict) or not q.get("kode"):
                    continue
                entry = {"paket": folder.name, "file": filename, "no": no}
                if q.get("regenerasi") is True:
                    entry["regenerasi"] = True
                dipakai[q["kode"]] = entry
    return {"versi": 1, "dipakai": dipakai}


def validate_new_packages_and_index(rules: dict, errors: list):
    new_dirs = []
    if NEW_DIR.exists():
        new_dirs = sorted(
            (p for p in NEW_DIR.iterdir() if p.is_dir() and re.fullmatch(r"paket_\d+", p.name)),
            key=lambda p: int(p.name.split("_")[1]),
        )
    if not new_dirs:
        errors.append("Tidak ada paket baru di baru/paket_*")
        return

    mentah = load_mentah()
    all_codes = {}
    for folder in new_dirs:
        validate_new_package(folder, rules, mentah, errors)
        # Duplikasi lintas paket baru.
        for filename, _ in FILES.items():
            path = folder / filename
            if not path.exists():
                continue
            try:
                arr = load_json(path)
            except Exception:
                continue
            for idx, q in enumerate(arr, 1):
                if not isinstance(q, dict) or not q.get("kode"):
                    continue
                kode = q["kode"]
                if kode in all_codes and all_codes[kode] != (folder.name, filename, idx):
                    errors.append(
                        f"Kode {kode} dipakai lebih dari sekali: "
                        f"{all_codes[kode][0]}/{all_codes[kode][1]} dan {folder.name}/{filename}"
                    )
                else:
                    all_codes[kode] = (folder.name, filename, idx)

    if not INDEX_PATH.exists():
        errors.append("baru/index.json tidak ada")
        return
    try:
        idx = load_json(INDEX_PATH)
    except Exception as e:
        errors.append(f"baru/index.json tidak valid ({e})")
        return
    if idx.get("versi") != 1 or not isinstance(idx.get("dipakai"), dict):
        errors.append("baru/index.json: format harus {versi: 1, dipakai: {...}}")
        return
    exp = expected_index()
    if idx != exp:
        missing = sorted(set(exp["dipakai"]) - set(idx["dipakai"]))
        extra = sorted(set(idx["dipakai"]) - set(exp["dipakai"]))
        if missing:
            errors.append(f"baru/index.json: kurang {len(missing)} kode, mis. {missing[:5]}")
        if extra:
            errors.append(f"baru/index.json: ada {len(extra)} kode berlebih, mis. {extra[:5]}")
        changed = [k for k in exp["dipakai"] if k in idx["dipakai"] and idx["dipakai"][k] != exp["dipakai"][k]]
        if changed:
            errors.append(f"baru/index.json: entri tidak sinkron, mis. {changed[:5]}")
        if not (missing or extra or changed):
            errors.append("baru/index.json: isi tidak sinkron dengan paket")


def main():
    errors = []
    rules_path = ROOT / "public" / "ambang_batas.json"
    try:
        rules = load_json(rules_path)
    except Exception as e:
        print(f"ERROR: ambang_batas.json tidak valid: {e}", file=sys.stderr)
        raise SystemExit(1)
    if not isinstance(rules.get("subtes"), list) or not rules["subtes"]:
        errors.append("ambang_batas.json: field subtes wajib ada")
    if not isinstance(rules.get("durasi_menit"), (int, float)) or rules.get("durasi_menit", 0) <= 0:
        errors.append("ambang_batas.json: durasi_menit harus positif")

    validate_new_packages_and_index(rules, errors)
    validate_old_packages(errors)

    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        print(f"\nVALIDASI GAGAL: {len(errors)} kesalahan", file=sys.stderr)
        raise SystemExit(1)

    print("VALIDASI LOLOS: paket baru, indeks, ambang_batas.json, dan paket lawas valid.")


if __name__ == "__main__":
    main()
