#!/usr/bin/env python3
"""Bangun/verifikasi baru/index.json dari seluruh paket di baru/paket_*.

Pemakaian:
    python3 tools/build_index.py
    python3 tools/build_index.py --check
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = ROOT / "public" / "baru" / "index.json"
FILES = ["twk.json", "tiu.json", "tkp.json"]


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def package_dirs():
    baru = ROOT / "public" / "baru"
    dirs = []
    if not baru.exists():
        return dirs
    for p in baru.iterdir():
        m = re.fullmatch(r"paket_(\d+)", p.name)
        if m and p.is_dir():
            dirs.append((int(m.group(1)), p.name, p))
    return sorted(dirs)


def build_index() -> dict:
    dipakai = {}
    errors = []
    for _, paket_name, folder in package_dirs():
        no = 0
        for filename in FILES:
            path = folder / filename
            if not path.exists():
                errors.append(f"{paket_name}: file {filename} tidak ada")
                continue
            try:
                arr = load_json(path)
            except Exception as e:
                errors.append(f"{paket_name}/{filename}: JSON tidak valid ({e})")
                continue
            if not isinstance(arr, list):
                errors.append(f"{paket_name}/{filename}: harus berupa array")
                continue
            for q in arr:
                no += 1
                if not isinstance(q, dict):
                    errors.append(f"{paket_name}/{filename}: soal no {no} bukan objek")
                    continue
                kode = q.get("kode")
                if not kode:
                    errors.append(f"{paket_name}/{filename}: soal no {no} tidak punya kode")
                    continue
                if kode in dipakai:
                    prev = dipakai[kode]
                    errors.append(
                        f"Kode duplikat {kode}: {prev['paket']}/{prev['file']} no {prev['no']} "
                        f"dan {paket_name}/{filename} no {no}"
                    )
                    continue
                entry = {"paket": paket_name, "file": filename, "no": no}
                if q.get("regenerasi") is True:
                    entry["regenerasi"] = True
                dipakai[kode] = entry
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        raise SystemExit(1)
    return {"versi": 1, "dipakai": dipakai}


def main():
    parser = argparse.ArgumentParser(description="Generate/verifikasi baru/index.json")
    parser.add_argument("--check", action="store_true", help="Hanya verifikasi, tidak menulis file")
    args = parser.parse_args()

    expected = build_index()
    if args.check:
        if not INDEX_PATH.exists():
            print("ERROR: baru/index.json tidak ada", file=sys.stderr)
            raise SystemExit(1)
        actual = load_json(INDEX_PATH)
        if actual != expected:
            print("ERROR: baru/index.json tidak sinkron dengan isi paket", file=sys.stderr)
            raise SystemExit(1)
        print(f"OK: index sinkron ({len(expected['dipakai'])} kode)")
        return

    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with INDEX_PATH.open("w", encoding="utf-8") as f:
        json.dump(expected, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Index ditulis: {INDEX_PATH.relative_to(ROOT)} ({len(expected['dipakai'])} kode)")


if __name__ == "__main__":
    main()
