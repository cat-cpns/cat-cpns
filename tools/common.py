"""Helper bersama untuk tools paket baru CAT-CPNS."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MENTAH_DIR = ROOT / "mentah"
PUBLIC_DIR = ROOT / "public"
BARU_DIR = PUBLIC_DIR / "baru"
LAWAS_DIR = PUBLIC_DIR / "data" / "paket_lawas"
INDEX_PATH = BARU_DIR / "index.json"
AMBANG_PATH = PUBLIC_DIR / "ambang_batas.json"

LETTERS = ["A", "B", "C", "D", "E"]

# Topik yang dikenal pada prefix mentah (untuk membedakan dari penomoran "(1)").
KNOWN_PREFIX_WORDS = (
    "twk", "tiu", "tkp", "kesimpulan", "gagasan", "ide pokok", "kalimat",
    "tanda baca", "tanda koma", "kata baku", "estimasi", "taksiran",
    "kecukupan data", "penalaran analitis", "kesetaraan", "hitung cepat",
    "analogi", "campuran", "memperkuat", "memperlemah", "pelayanan publik",
    "sosial budaya", "jejaring kerja", "tik", "anti radikalisme",
    "profesionalisme", "asesmen", "s", "a", "as", "is", "ttu",
)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def parse_prefix(raw_soal):
    """Pisahkan prefix topik di awal soal mentah.

    Contoh: "(TWK · Kesimpulan Paragraf) (1) ..." -> ("Kesimpulan Paragraf", "(1) ...")
    Prefix penomoran seperti "(1)" tidak dianggap prefix topik.
    Mengembalikan (prefix atau None, sisa_soal).
    """
    s = raw_soal.lstrip()
    if not s.startswith("("):
        return None, s

    # Cari kurung tutup yang seimbang.
    depth = 0
    end = -1
    for i, ch in enumerate(s):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                end = i
                break
    if end == -1:
        return None, s

    inner = s[1:end].strip()
    rest = s[end + 1:].strip()
    low = inner.lower()

    if any(low.startswith(w) for w in ("twk", "tiu", "tkp")):
        # "TWK · Judul" / "TIU · Judul"
        parts = re.split(r"\s*·\s*", inner, maxsplit=1)
        return (parts[1].strip() if len(parts) > 1 else inner), rest
    if any(w in low for w in KNOWN_PREFIX_WORDS) and not re.fullmatch(r"\d+", inner):
        return inner, rest
    return None, s


def clean_soal_text(raw_soal):
    _, rest = parse_prefix(raw_soal)
    return rest.strip()


def normalize_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def text_hash(text):
    return hashlib.sha1(normalize_text(text).encode("utf-8")).hexdigest()[:16]


def valid_options(pilihan, jawaban):
    if not isinstance(pilihan, dict):
        return False
    if any(not isinstance(pilihan.get(k), str) or not pilihan.get(k).strip() for k in LETTERS):
        return False
    if any(k not in LETTERS for k in pilihan):
        return False
    return isinstance(jawaban, str) and jawaban in LETTERS


def load_ambang():
    return load_json(AMBANG_PATH)


def expected_counts(ambang):
    counts = {}
    for subtes in ambang.get("subtes", []):
        counts[subtes["kode"]] = subtes
    return counts
