from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
import difflib
import html
import hmac
import json
import re
import time

import pandas as pd
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="خَرِيطَةُ الْإِمْلَاءِ — الإملاء الاختباري (الباب الثالث)",
    page_icon="✍️",
    layout="centered",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Cairo:wght@400;600;700&display=swap');

    .main {
        background-color: #ffffff;
    }
    .header-ribbon {
        background: linear-gradient(135deg, #2bb5a0, #48c9b0);
        color: white;
        padding: 16px 24px;
        border-radius: 12px;
        text-align: center;
        font-family: 'Cairo', sans-serif;
        box-shadow: 0 4px 10px rgba(43, 181, 160, 0.25);
        margin-bottom: 18px;
    }
    .instruction-card {
        background-color: #f0faf8;
        border-right: 5px solid #2bb5a0;
        padding: 14px 18px;
        border-radius: 8px;
        margin-bottom: 16px;
        direction: rtl;
        text-align: right;
        font-family: 'Cairo', sans-serif;
        color: #1f3b37;
        line-height: 1.8;
    }
    .soal-box {
        background-color: #fafcfb;
        border: 1px solid #cce7e2;
        border-radius: 12px;
        padding: 16px 20px;
        margin-bottom: 16px;
        direction: rtl;
        text-align: right;
        font-family: 'Amiri', 'Cairo', serif;
    }
    .soal-title {
        font-family: 'Cairo', sans-serif;
        font-size: 16px;
        font-weight: 700;
        color: #1e8f7d;
        margin-bottom: 10px;
    }
    .kata-grid {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        justify-content: flex-start;
    }
    .kata-chip {
        background-color: #ffffff;
        border: 1px solid #b8ddd6;
        border-radius: 8px;
        padding: 6px 12px;
        font-size: 20px;
        color: #1f2d2a;
    }
    .soal-item {
        font-size: 21px;
        line-height: 1.9;
        color: #1f2d2a;
        margin-bottom: 8px;
        padding-bottom: 6px;
        border-bottom: 1px dashed #e2eeec;
    }
    .soal-item:last-child {
        border-bottom: none;
        margin-bottom: 0;
        padding-bottom: 0;
    }
    .stat-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
        gap: 10px;
        margin: 14px 0;
    }
    .stat-card {
        background-color: #f7faf9;
        border: 1px solid #d7ece8;
        border-radius: 10px;
        padding: 12px 10px;
        text-align: center;
        font-family: 'Cairo', sans-serif;
    }
    .stat-card.ok {
        background-color: #edf9f5;
        border-color: #2bb5a0;
    }
    .stat-card.err {
        background-color: #fff2f0;
        border-color: #e06c65;
    }
    .stat-label {
        font-size: 12px;
        color: #556663;
        margin-bottom: 4px;
    }
    .stat-value {
        font-size: 22px;
        font-weight: 700;
        color: #1f3b37;
    }
    .stat-card.ok .stat-value {
        color: #1e8f7d;
    }
    .stat-card.err .stat-value {
        color: #c94a43;
    }
    .progress-wrap {
        width: 100%;
        height: 22px;
        border-radius: 999px;
        overflow: hidden;
        display: flex;
        background-color: #ececec;
        margin: 10px 0 18px 0;
        box-shadow: inset 0 1px 3px rgba(0,0,0,0.08);
    }
    .progress-ok {
        background: linear-gradient(90deg, #2bb5a0, #48c9b0);
        height: 100%;
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 11px;
        font-weight: 700;
    }
    .progress-err {
        background: linear-gradient(90deg, #e5736c, #ef8b84);
        height: 100%;
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 11px;
        font-weight: 700;
    }
    .item-card {
        border-radius: 10px;
        padding: 12px 15px;
        margin-bottom: 10px;
        border: 1px solid #e0e0e0;
        font-family: 'Cairo', sans-serif;
    }
    .item-card.ok {
        background-color: #f2fbf8;
        border-left: 5px solid #2bb5a0;
    }
    .item-card.err {
        background-color: #fff5f4;
        border-left: 5px solid #e06c65;
    }
    .arabic-line {
        direction: rtl;
        text-align: right;
        font-family: 'Amiri', 'Cairo', serif;
        font-size: 21px;
        line-height: 1.8;
        color: #1f2d2a;
        margin: 4px 0;
    }
    .note-line {
        direction: ltr;
        text-align: left;
        font-size: 13.5px;
        color: #3a4a47;
        margin-top: 6px;
    }
    textarea {
        direction: rtl !important;
        text-align: right !important;
        font-family: 'Amiri', 'Cairo', serif !important;
        font-size: 20px !important;
        line-height: 1.8 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_IKHTIBARI = {
    "judul": "الإملاء الاختباري — الباب الثالث (الحذف والزيادة)",
    "instruksi": (
        "اختر المستوى، واستعد للاختبار دون مراجعة القواعد أو الكتاب، "
        "اكتب ما يمليه المعلم أو ما تسمعه بدقة، أوقف التصحيح التلقائي في الهاتف، "
        "ثم اضغط على زر التصحيح."
    ),
    "level": {
        "المستوى الأول: كلمات وتراكيب": {
            "tipe": "kata",
            "mode_penilaian": "per kata/frasa (10 item)",
            "perintah_id": "Tulis 10 kata/frasa yang didengar, pisahkan dengan baris baru atau koma.",
            "items": [
                "هٰذَا",
                "ذٰلِكَ",
                "أُولَئِكَ",
                "عَمْرُو بْنُ سَعِيدٍ",
                "مَرَرْتُ بِعَمْرٍو",
                "أُولُو الْعَزْمِ",
                "مُعَلِّمُو الْفَصْلِ",
                "فِئَةٌ",
                "لَمْ يَرْجُ",
                "يَرْجُو",
            ],
        },
        "المستوى الثاني: جمل قصيرة": {
            "tipe": "kalimat",
            "mode_penilaian": "per nomor kalimat (4 kalimat)",
            "perintah_id": "Tulis 4 kalimat di baris terpisah (boleh memakai nomor 1.–4. atau langsung per baris).",
            "items": [
                "هٰذَا طَالِبٌ مُجْتَهِدٌ، وَذٰلِكَ أُسْتَاذُهُ فِي الْقَاعَةِ.",
                "سَلَّمَ أُولُو الْعِلْمِ عَلَى عَمْرُو بْنِ الْعَاصِ بَعْدَ الدَّرْسِ.",
                "الطُّلَّابُ فَهِمُوا الْقَاعِدَةَ، لٰكِنَّ بَعْضَهُمْ أَخْطَأَ فِي الشَّكْلِ.",
                "لَا تَدْعُ إِلَّا اللّٰهَ، فَإِنَّهُ يَسْمَعُ الدُّعَاءَ.",
            ],
        },
        "المستوى الثالث: نصوص أكاديمية": {
            "tipe": "teks",
            "mode_penilaian": "per nomor teks/paragraf (2 teks)",
            "perintah_id": "Tulis 2 paragraf di blok terpisah (pisahkan tiap paragraf dengan satu baris kosong / enter ganda).",
            "items": [
                "يُعَدُّ إِتْقَانُ الْحَذْفِ وَالزِّيَادَةِ مِعْيَارًا دَقِيقًا لِسَلَامَةِ الرَّسْمِ الْإِمْلَائِيِّ؛ فَفِي «عَمْرُو بْنُ الْعَاصِ» تُثْبَتُ الْوَاوُ لِلتَّفْرِيقِ عَنْ «عُمَرَ»، بَيْنَمَا تَسْقُطُ فِي النَّصْبِ نَحْوَ «رَأَيْتُ عَمْرًا»، وَتُحْذَفُ نُونُ التَّثْنِيَةِ وَالْجَمْعِ عِنْدَ الْإِضَافَةِ كَمَا فِي «مُعَلِّمُو اللُّغَةِ».",
                "كَمَا يَقْتَضِي التَّحْرِيرُ الْعِلْمِيُّ الْتِزَامَ الأَلِفِ الْفَارِقَةِ مَعَ وَاوِ الْجَمَاعَةِ فِي «دَرَسُوا» وَ«لَمْ يَكْتُبُوا»، دُونَ إِضَافَتِهَا إِلَى الْوَاوِ الْأَصْلِيَّةِ فِي «يَسْمُو» أَوْ وَاوِ الْجَمْعِ الْمُضَافَةِ فِي «حَاضِرُو النَّدْوَةِ»، مَعَ مُرَاعَاةِ حَذْفِ حَرْفِ الْعِلَّةِ فِي الْأَفْعَالِ الْمَجْزُومَةِ مِثْلَ «لَمْ يَسْعَ».",
            ],
        },
    },
}

KAIDAH_KATA = {
    "هٰذَا": "Hadzf alif (حذف الألف) pada isim isyarah; alif tidak ditulis setelah ha' (tanpa menulis هاذا).",
    "ذٰلِكَ": "Hadzf alif (حذف الألف) pada isim isyarah; alif tidak ditulis setelah dzal (tanpa menulis ذالك).",
    "أُولَئِكَ": "Ziyadah waw (واو زائدة) setelah hamzah dan hadzf alif (حذف الألف) setelah lam.",
    "عَمْرُو بْنُ سَعِيدٍ": "Waw fariqah pada عَمْرُو untuk membedakan dari عُمَر + hadzf hamzah ابْن antara dua nama diri.",
    "مَرَرْتُ بِعَمْرٍو": "Waw pada عَمْرُو tetap ditulis saat keadaan jarr (berbeda dengan nashab عَمْرًا).",
    "أُولُو الْعَزْمِ": "Ziyadah waw setelah hamzah + hadzf nun jamak saat idhafah (tanpa alif fariqah).",
    "مُعَلِّمُو الْفَصْلِ": "Hadzf nun jamak mudzakkar salim karena idhafah, dan tidak diberi alif fariqah.",
    "فِئَةٌ": "Penulisan baku kata فِئَةٌ (hamzah mutawassithah di atas nabirah karena kasrah sebelum fathah).",
    "لَمْ يَرْجُ": "Hadzf harf 'illah (waw) karena fi'il mudhari' mu'tal akhir dalam keadaan jazm (didahului لَمْ).",
    "يَرْجُو": "Waw asli (الواو الأصلية) pada fi'il mudhari' mu'tal akhir; tidak boleh ditambah alif fariqah.",
}

TASHKEEL_RE = re.compile(
    r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7-\u06E8\u06EA-\u06ED\u0640]"
)
PUNCT_RE = re.compile(r"[\.,،;؛!؟\?\"'«»\(\)\[\]\{\}:：—–\-]+")
SPLIT_KATA_RE = re.compile(r"[\s،,;؛—–\-_/•·\.\(\)（）]+")
PREFIX_NOMOR_RE = re.compile(r"^\s*(?:النص\s*)?([0-9٠-٩]+)\s*[\.\-\):：]\s*(.*)$")
ORDINAL_MAP = {"الأول": 1, "الاول": 1, "الثاني": 2, "الثالث": 3}
PREFIX_ORDINAL_RE = re.compile(
    r"^\s*النص\s+(الأول|الاول|الثاني|الثالث)\s*[:：\-]?\s*(.*)$"
)
ANGKA_ARAB = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
SEARCH_MAP = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "ء", "ئ": "ء", "ة": "ه", "ى": "ي"}
)


def get_secret(key: str) -> str:
    try:
        return str(st.secrets.get(key, "")).strip()
    except Exception:
        return ""


def is_placeholder(value: str) -> bool:
    if not value:
        return True
    upper = value.upper()
    return "GANTI" in upper or "YOUR_" in upper or "CONTOH" in upper


def fmt_pct(val: float) -> str:
    return f"{int(val)}%" if float(val).is_integer() else f"{val:.1f}%"


def hapus_harakat(teks: str) -> str:
    return TASHKEEL_RE.sub("", (teks or "")).strip()


def bentuk_pencarian(teks: str) -> str:
    return hapus_harakat(teks).translate(SEARCH_MAP)


def normalisasi_kalimat(teks: str) -> str:
    s = hapus_harakat(teks)
    s = PUNCT_RE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def bersihkan_json(teks: str) -> str:
    cleaned = (teks or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def bandingkan_kata_kalimat(kunci: str, jawaban: str) -> str:
    k_words = normalisasi_kalimat(kunci).split()
    j_words = normalisasi_kalimat(jawaban).split()
    sm = difflib.SequenceMatcher(None, k_words, j_words)
    diff_list = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            salah = " ".join(j_words[j1:j2])
            benar = " ".join(k_words[i1:i2])
            diff_list.append(f"{salah} → {benar}")
        elif tag == "delete":
            kurang = " ".join(k_words[i1:i2])
            diff_list.append(f"(kurang: {kurang})")
        elif tag == "insert":
            lebih = " ".join(j_words[j1:j2])
            diff_list.append(f"(kelebihan: {lebih})")
    if not diff_list:
        return "Periksa kembali penulisan huruf serta kaidah hadzf dan ziyadah pada item ini."
    ringkas = "; ".join(diff_list[:6])
    if len(diff_list) > 6:
        ringkas += f"; dan {len(diff_list) - 6} bagian lainnya"
    return f"Perbedaan terdeteksi: {ringkas}."


def evaluasi_kata_lokal(items: list, jawaban_siswa: str):
    # Untuk level 1 Bab 3 (ada frasa berspasi), prioritaskan pemisah baris/koma jika ada.
    if "\n" in jawaban_siswa or "،" in jawaban_siswa or "," in jawaban_siswa:
        tokens = [
            re.sub(r"^\s*[0-9٠-٩]+[\.\-\):：]?\s*", "", t).strip()
            for t in re.split(r"[\n،,;؛]+", jawaban_siswa)
            if t.strip()
        ]
        tokens = [t for t in tokens if t and not re.fullmatch(r"[\d٠-٩]+", t)]
    else:
        tokens = [
            t.strip()
            for t in SPLIT_KATA_RE.split(jawaban_siswa)
            if t.strip() and not re.fullmatch(r"[\d٠-٩]+", t.strip())
        ]

    key_exact = [normalisasi_kalimat(k) for k in items]
    key_search = [bentuk_pencarian(normalisasi_kalimat(k)) for k in items]
    tok_exact = [normalisasi_kalimat(t) for t in tokens]
    tok_search = [bentuk_pencarian(normalisasi_kalimat(t)) for t in tokens]

    hasil_peta = {}
    used_tokens = set()

    for k_idx in range(len(items)):
        for t_idx, te in enumerate(tok_exact):
            if t_idx in used_tokens:
                continue
            if te == key_exact[k_idx]:
                used_tokens.add(t_idx)
                hasil_peta[k_idx] = {
                    "no": k_idx + 1,
                    "kunci": items[k_idx],
                    "jawaban": tokens[t_idx],
                    "status": "benar",
                    "catatan": "",
                }
                break

    unmatched_keys = [i for i in range(len(items)) if i not in hasil_peta]
    for k_idx in list(unmatched_keys):
        for t_idx, ts in enumerate(tok_search):
            if t_idx in used_tokens:
                continue
            if ts == key_search[k_idx]:
                used_tokens.add(t_idx)
                unmatched_keys.remove(k_idx)
                kaidah = KAIDAH_KATA.get(items[k_idx], "")
                catatan = f"Seharusnya: {items[k_idx]}."
                if kaidah:
                    catatan += f" {kaidah}"
                hasil_peta[k_idx] = {
                    "no": k_idx + 1,
                    "kunci": items[k_idx],
                    "jawaban": tokens[t_idx],
                    "status": "salah",
                    "catatan": catatan,
                }
                break

    kandidat = []
    for k_idx in unmatched_keys:
        for t_idx, ts in enumerate(tok_search):
            if t_idx in used_tokens:
                continue
            rasio = difflib.SequenceMatcher(None, key_search[k_idx], ts).ratio()
            if rasio >= 0.55:
                kandidat.append((rasio, k_idx, t_idx))
    kandidat.sort(reverse=True)
    for _, k_idx, t_idx in kandidat:
        if k_idx in hasil_peta or t_idx in used_tokens:
            continue
        used_tokens.add(t_idx)
        kaidah = KAIDAH_KATA.get(items[k_idx], "")
        catatan = f"Seharusnya: {items[k_idx]}."
        if kaidah:
            catatan += f" {kaidah}"
        hasil_peta[k_idx] = {
            "no": k_idx + 1,
            "kunci": items[k_idx],
            "jawaban": tokens[t_idx],
            "status": "salah",
            "catatan": catatan,
        }

    rincian = []
    for k_idx, kunci in enumerate(items):
        if k_idx in hasil_peta:
            rincian.append(hasil_peta[k_idx])
        else:
            rincian.append(
                {
                    "no": k_idx + 1,
                    "kunci": kunci,
                    "jawaban": "(Tidak dijawab)",
                    "status": "salah",
                    "catatan": "Item tidak dijawab oleh mahasiswa.",
                }
            )
    return rincian


def parse_input_bernomor(jawaban_siswa: str, tipe: str, total_item: int):
    baris_list = jawaban_siswa.splitlines()
    peta_bernomor = {}
    nomor_aktif = None
    ada_nomor = False

    for baris in baris_list:
        m_ord = PREFIX_ORDINAL_RE.match(baris)
        if m_ord:
            nomor = ORDINAL_MAP.get(m_ord.group(1))
            if nomor and 1 <= nomor <= total_item:
                ada_nomor = True
                nomor_aktif = nomor
                isi = m_ord.group(2).strip()
                if nomor in peta_bernomor and isi:
                    peta_bernomor[nomor] = (peta_bernomor[nomor] + " " + isi).strip()
                elif isi:
                    peta_bernomor[nomor] = isi
                else:
                    peta_bernomor.setdefault(nomor, "")
                continue

        m = PREFIX_NOMOR_RE.match(baris)
        if m:
            nomor = int(m.group(1).translate(ANGKA_ARAB))
            if 1 <= nomor <= total_item:
                ada_nomor = True
                nomor_aktif = nomor
                isi = m.group(2).strip()
                if nomor in peta_bernomor and isi:
                    peta_bernomor[nomor] = (peta_bernomor[nomor] + " " + isi).strip()
                elif isi:
                    peta_bernomor[nomor] = isi
                else:
                    peta_bernomor.setdefault(nomor, "")
                continue

        if nomor_aktif is not None and baris.strip():
            peta_bernomor[nomor_aktif] = (peta_bernomor[nomor_aktif] + " " + baris.strip()).strip()

    if ada_nomor:
        return True, {k: v for k, v in peta_bernomor.items() if v.strip()}

    if tipe == "teks":
        blok = [b.strip() for b in re.split(r"\n\s*\n", jawaban_siswa.strip()) if b.strip()]
        if len(blok) == 1 and "\n" in blok[0]:
            blok_baris = [b.strip() for b in blok[0].splitlines() if b.strip()]
            if len(blok_baris) > 1:
                blok = blok_baris
    else:
        blok = [b.strip() for b in baris_list if b.strip()]

    return False, blok


def evaluasi_kalimat_atau_teks_lokal(items: list, jawaban_siswa: str, tipe: str):
    total_item = len(items)
    ada_nomor, parsed = parse_input_bernomor(jawaban_siswa, tipe, total_item)
    peta_jawaban = {}

    if ada_nomor:
        peta_jawaban = parsed
    else:
        blok = parsed
        key_search = [bentuk_pencarian(normalisasi_kalimat(k)) for k in items]
        used_keys = set()
        used_blok = set()

        kandidat = []
        for b_idx, teks in enumerate(blok):
            ts = bentuk_pencarian(normalisasi_kalimat(teks))
            for k_idx, ks in enumerate(key_search):
                rasio = difflib.SequenceMatcher(None, ks, ts).ratio()
                if rasio >= 0.50:
                    kandidat.append((rasio, k_idx, b_idx))
        kandidat.sort(reverse=True)
        for _, k_idx, b_idx in kandidat:
            if k_idx in used_keys or b_idx in used_blok:
                continue
            used_keys.add(k_idx)
            used_blok.add(b_idx)
            peta_jawaban[k_idx + 1] = blok[b_idx]

        sisa_keys = [i + 1 for i in range(total_item) if i not in used_keys]
        sisa_blok = [blok[i] for i in range(len(blok)) if i not in used_blok]
        for nomor, teks in zip(sisa_keys, sisa_blok):
            peta_jawaban[nomor] = teks

    rincian = []
    for idx, kunci in enumerate(items, start=1):
        jawab = peta_jawaban.get(idx, "").strip()
        if not jawab:
            rincian.append(
                {
                    "no": idx,
                    "kunci": kunci,
                    "jawaban": "(Tidak dijawab)",
                    "status": "salah",
                    "catatan": "Item tidak dijawab oleh mahasiswa.",
                }
            )
        elif normalisasi_kalimat(jawab) == normalisasi_kalimat(kunci):
            rincian.append(
                {
                    "no": idx,
                    "kunci": kunci,
                    "jawaban": jawab,
                    "status": "benar",
                    "catatan": "",
                }
            )
        else:
            rincian.append(
                {
                    "no": idx,
                    "kunci": kunci,
                    "jawaban": jawab,
                    "status": "salah",
                    "catatan": bandingkan_kata_kalimat(kunci, jawab),
                }
            )
    return rincian


def panggil_gemini_dengan_timeout(client, prompt: str, timeout_detik: int = 20):
    def _call():
        return client.models.generate_content(
            model="gemini-3.8-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(_call)
    try:
        return future.result(timeout=timeout_detik)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def perkaya_penjelasan_dengan_ai(api_key: str, item_salah: list):
    if not item_salah:
        return {}, None
    if is_placeholder(api_key):
        return {}, "Penjelasan AI dilewati karena `GEMINI_API_KEY` belum diisi; skor dihitung otomatis."

    daftar_prompt = "\n".join(
        [
            f"- No {it['no']}: Kunci=\"{it['kunci']}\" | Jawaban=\"{it['jawaban']}\""
            for it in item_salah
        ]
    )
    prompt = f"""
Kamu adalah dosen Imla' bahasa Arab yang ramah dan ringkas.
Berikut daftar jawaban mahasiswa yang dinilai SALAH (perbandingan tanpa harakat) pada materi Bab 3: الحذف والزيادة:
{daftar_prompt}

Untuk setiap nomor, jelaskan singkat (1-2 kalimat bahasa Indonesia) letak kesalahan penulisan hadzf/ziyadah-nya (hadzf alif, hadzf hamzah ibn, hadzf nun idhafah, hadzf harf 'illah, alif fariqah, atau waw 'Amr) beserta bentuk yang benar.
Kembalikan HANYA JSON valid:
{{
  "penjelasan": [
    {{"no": 1, "catatan": "penjelasan singkat"}}
  ]
}}
"""
    client = genai.Client(api_key=api_key)
    err_terakhir = None

    for attempt in range(2):
        try:
            response = panggil_gemini_dengan_timeout(client, prompt, timeout_detik=20)
            data = json.loads(bersihkan_json(response.text))
            hasil = {}
            for ent in data.get("penjelasan", []):
                try:
                    no = int(ent.get("no"))
                    cat = str(ent.get("catatan", "")).strip()
                    if cat:
                        hasil[no] = cat
                except (TypeError, ValueError):
                    continue
            return hasil, None
        except FutureTimeoutError:
            err_terakhir = "Server AI merespons terlalu lama (timeout)."
            if attempt == 0:
                time.sleep(1.5)
                continue
        except Exception as e:
            err_str = str(e)
            if "API_KEY_INVALID" in err_str or "API key not valid" in err_str:
                return {}, "API Key Gemini tidak valid; skor dan koreksi tetap dihitung otomatis tanpa catatan AI."
            if "503" in err_str or "UNAVAILABLE" in err_str or "high demand" in err_str.lower():
                err_terakhir = "Server AI sedang padat (503)."
                if attempt == 0:
                    time.sleep(1.5)
                    continue
            elif "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                return {}, "Kuota AI sedang penuh sesaat; skor dan koreksi tetap dihitung otomatis tanpa catatan AI."
            else:
                return {}, "Catatan AI tidak tersedia sementara; skor dan koreksi tetap dihitung otomatis."

    return {}, f"{err_terakhir} Skor dan koreksi tetap ditampilkan otomatis tanpa catatan AI."


def buat_motivasi(persen_benar: float) -> str:
    if persen_benar >= 100:
        return "ممتاز! Semua jawaban benar. Pertahankan ketelitianmu dalam kaidah hadzf dan ziyadah!"
    if persen_benar >= 70:
        return "Bagus sekali! Sedikit lagi sempurna — fokus perhatikan nomor yang masih salah dan ulangi kembali."
    if persen_benar >= 40:
        return "Usaha yang bagus! Pelajari kembali kaidah al-hadzf wa az-ziyadah pada nomor yang salah, lalu coba lagi."
    return "Semangat! Perhatikan kunci jawaban dan kaidah hadzf/ziyadah di atas, lalu coba latihan sekali lagi."


def hitung_ringkasan(rincian: list):
    total = len(rincian)
    benar = sum(1 for r in rincian if r["status"] == "benar")
    salah = total - benar
    persen_benar = round((benar / total) * 100, 1) if total else 0.0
    persen_salah = round(100.0 - persen_benar, 1) if total else 0.0
    return {
        "rincian": rincian,
        "total": total,
        "benar": benar,
        "salah": salah,
        "persen_benar": persen_benar,
        "persen_salah": persen_salah,
        "motivasi": buat_motivasi(persen_benar),
    }


def simpan_ke_gsheet(url: str, token: str, payload: dict):
    if is_placeholder(url):
        return False, "GSHEET_WEBAPP_URL belum diatur di Streamlit Secrets."
    if is_placeholder(token):
        return False, "ADMIN_PASSWORD belum diatur di Streamlit Secrets."
    body = dict(payload)
    body["token"] = token
    try:
        resp = requests.post(url, json=body, timeout=20, allow_redirects=True)
        if resp.status_code != 200:
            return False, f"Google Sheets mengembalikan status HTTP {resp.status_code}."
        hasil = resp.json()
        if hasil.get("status") == "ok":
            return True, None
        return False, hasil.get("message", "Gagal menyimpan ke Google Sheets.")
    except ValueError:
        return False, "Respons Apps Script bukan JSON. Pastikan akses Web App disetel ke 'Anyone'."
    except Exception as e:
        return False, f"Gagal menghubungi Google Sheets: {e}"


def ambil_dari_gsheet(url: str, token: str):
    if is_placeholder(url):
        return None, "GSHEET_WEBAPP_URL belum diatur di Streamlit Secrets."
    try:
        resp = requests.get(url, params={"token": token}, timeout=20, allow_redirects=True)
        if resp.status_code != 200:
            return None, f"Google Sheets mengembalikan status HTTP {resp.status_code}."
        hasil = resp.json()
        if hasil.get("status") == "ok":
            return hasil.get("data", []), None
        return None, hasil.get("message", "Gagal membaca data dari Google Sheets.")
    except ValueError:
        return None, "Respons Apps Script bukan JSON. Pastikan akses Web App disetel ke 'Anyone'."
    except Exception as e:
        return None, f"Gagal menghubungi Google Sheets: {e}"


def tampilkan_footer():
    st.markdown("---")
    st.markdown(
        "<div style='text-align:center; color:#888; font-size:13px;'>"
        "خَرِيطَةُ الْإِمْلَاءِ • تعليم اللغة العربية • جامعة سونان كاليجاكا الإسلامية الحكومية يوكياكرتا ٢٠٢٦"
        "</div>",
        unsafe_allow_html=True,
    )


def tampilkan_daftar_soal(pilihan_level: str, info_level: dict):
    tipe = info_level["tipe"]
    items = info_level["items"]

    tampilkan_kunci = st.toggle(
        "👁️ Tampilkan Soal / Kunci Dikte (untuk dosen atau ujian mandiri)",
        value=False,
        help="Biarkan mati saat ujian tertutup; nyalakan untuk mengecek kunci dikte.",
    )
    if not tampilkan_kunci:
        st.caption("Soal disembunyikan. Dengarkan dikte dosen/audio lalu tulis jawabanmu di kotak di bawah.")
        return

    if tipe == "kata":
        chips = "".join(
            f"<span class='kata-chip'>{html.escape(k)}</span>" for k in items
        )
        st.markdown(
            f"""
            <div class="soal-box">
                <div class="soal-title">{html.escape(pilihan_level)}</div>
                <div class="kata-grid">{chips}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif tipe == "kalimat":
        baris_html = "".join(
            f"<div class='soal-item'>{i}. {html.escape(k)}</div>"
            for i, k in enumerate(items, start=1)
        )
        st.markdown(
            f"""
            <div class="soal-box">
                <div class="soal-title">{html.escape(pilihan_level)}</div>
                {baris_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        label_teks = ["النص الأول", "النص الثاني", "النص الثالث"]
        blok_html = "".join(
            f"<div class='soal-item'><strong>{label_teks[i-1]}:</strong><br>{html.escape(k)}</div>"
            for i, k in enumerate(items, start=1)
        )
        st.markdown(
            f"""
            <div class="soal-box">
                <div class="soal-title">{html.escape(pilihan_level)}</div>
                {blok_html}
            </div>
            """,
            unsafe_allow_html=True,
        )


def halaman_admin():
    st.markdown(
        """
        <div class="header-ribbon">
            <h2 style="margin:0; font-size:24px;">لوحة المتابعة — Dashboard Admin</h2>
            <p style="margin:4px 0 0 0; font-size:14px;">الإملاء الاختباري (الحذف والزيادة) • Rekap Jawaban &amp; Statistik Mahasiswa</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    admin_password = get_secret("ADMIN_PASSWORD")
    gsheet_url = get_secret("GSHEET_WEBAPP_URL")

    if is_placeholder(admin_password):
        st.error("⚠️ `ADMIN_PASSWORD` belum diatur di Streamlit Secrets (Settings → Secrets).")
        tampilkan_footer()
        return

    if not st.session_state.get("admin_logged_in", False):
        pw_input = st.text_input("Masukkan Password Admin:", type="password")
        if st.button("Masuk", type="primary"):
            if hmac.compare_digest(pw_input.strip(), admin_password):
                st.session_state["admin_logged_in"] = True
                st.rerun()
            else:
                st.error("Password salah. Silakan coba lagi.")
        tampilkan_footer()
        return

    col_a, col_b = st.columns([1, 1])
    with col_a:
        if st.button("🔄 Muat Ulang Data", use_container_width=True):
            st.session_state.pop("admin_rows", None)
    with col_b:
        if st.button("🚪 Keluar", use_container_width=True):
            st.session_state["admin_logged_in"] = False
            st.session_state.pop("admin_rows", None)
            st.rerun()

    if "admin_rows" not in st.session_state:
        with st.spinner("Mengambil data dari Google Sheets..."):
            rows, err = ambil_dari_gsheet(gsheet_url, admin_password)
        if err:
            st.error(f"⚠️ {err}")
            tampilkan_footer()
            return
        st.session_state["admin_rows"] = rows

    rows = st.session_state.get("admin_rows", [])
    if not rows:
        st.info("Belum ada jawaban mahasiswa yang masuk ke Google Sheets.")
        tampilkan_footer()
        return

    df = pd.DataFrame(rows)
    if "Latihan" in df.columns:
        df = df[df["Latihan"].astype(str).str.lower() == "ikhtibari"]

    if df.empty:
        st.info("Belum ada jawaban untuk الإملاء الاختباري yang masuk.")
        tampilkan_footer()
        return

    opsi_level = ["Semua Level"] + sorted(
        [x for x in df["Level"].dropna().astype(str).unique().tolist() if x.strip()]
    )
    filter_level = st.selectbox("Filter berdasarkan Level:", opsi_level)

    df_view = df.copy()
    if filter_level != "Semua Level":
        df_view = df_view[df_view["Level"].astype(str) == filter_level]

    total_sub = len(df_view)
    rata_benar = round(df_view["Persen Benar"].mean(), 1) if total_sub else 0.0
    rata_salah = round(df_view["Persen Salah"].mean(), 1) if total_sub else 0.0

    m1, m2, m3 = st.columns(3)
    m1.metric("Total Jawaban Masuk", f"{total_sub}")
    m2.metric("Rata-rata % Benar", fmt_pct(rata_benar))
    m3.metric("Rata-rata % Salah", fmt_pct(rata_salah))

    st.markdown("### Tabel Rekap Jawaban")
    kolom_tampil = [
        k
        for k in [
            "Waktu",
            "Level",
            "Benar",
            "Salah",
            "Total",
            "Persen Benar",
            "Persen Salah",
            "Jawaban Mahasiswa",
        ]
        if k in df_view.columns
    ]
    st.dataframe(
        df_view[kolom_tampil].iloc[::-1].reset_index(drop=True),
        use_container_width=True,
    )

    csv_bytes = df_view[kolom_tampil].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="⬇️ Unduh Rekap CSV",
        data=csv_bytes,
        file_name="rekap_ikhtibari_bab3_hadzf_ziyadah.csv",
        mime="text/csv",
        use_container_width=True,
    )
    tampilkan_footer()


def tampilkan_hasil(ringkasan: dict):
    st.markdown("### 📊 Hasil Koreksi")
    st.markdown(
        f"""
        <div class="stat-grid">
            <div class="stat-card">
                <div class="stat-label">Total Item</div>
                <div class="stat-value">{ringkasan['total']}</div>
            </div>
            <div class="stat-card ok">
                <div class="stat-label">Benar</div>
                <div class="stat-value">{ringkasan['benar']}</div>
            </div>
            <div class="stat-card err">
                <div class="stat-label">Salah</div>
                <div class="stat-value">{ringkasan['salah']}</div>
            </div>
            <div class="stat-card ok">
                <div class="stat-label">% Benar</div>
                <div class="stat-value">{fmt_pct(ringkasan['persen_benar'])}</div>
            </div>
            <div class="stat-card err">
                <div class="stat-label">% Salah</div>
                <div class="stat-value">{fmt_pct(ringkasan['persen_salah'])}</div>
            </div>
        </div>
        <div class="progress-wrap">
            <div class="progress-ok" style="width:{ringkasan['persen_benar']}%;">
                {fmt_pct(ringkasan['persen_benar']) if ringkasan['persen_benar'] >= 12 else ''}
            </div>
            <div class="progress-err" style="width:{ringkasan['persen_salah']}%;">
                {fmt_pct(ringkasan['persen_salah']) if ringkasan['persen_salah'] >= 12 else ''}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if ringkasan["persen_benar"] >= 70:
        st.success(ringkasan["motivasi"])
    else:
        st.info(ringkasan["motivasi"])

    for it in ringkasan["rincian"]:
        cls = "ok" if it["status"] == "benar" else "err"
        badge = "✅ Benar" if it["status"] == "benar" else "❌ Salah"
        catatan_html = (
            f"<div class='note-line'><strong>Catatan:</strong> {html.escape(it['catatan'])}</div>"
            if it.get("catatan")
            else ""
        )
        st.markdown(
            f"""
            <div class="item-card {cls}">
                <div style="font-size:13px; font-weight:700; color:#333;">No. {it['no']} — {badge}</div>
                <div class="arabic-line"><strong>النموذج:</strong> {html.escape(it['kunci'])}</div>
                <div class="arabic-line"><strong>إجابتك:</strong> {html.escape(it['jawaban'])}</div>
                {catatan_html}
            </div>
            """,
            unsafe_allow_html=True,
        )


def halaman_mahasiswa():
    st.markdown(
        f"""
        <div class="header-ribbon">
            <h2 style="margin:0; font-size:26px;">خَرِيطَةُ الْإِمْلَاءِ</h2>
            <p style="margin:4px 0 0 0; font-size:16px;">{html.escape(DATA_IKHTIBARI['judul'])}</p>
        </div>
        <div class="instruction-card">
            {html.escape(DATA_IKHTIBARI['instruksi'])}
        </div>
        """,
        unsafe_allow_html=True,
    )

    opsi_level = list(DATA_IKHTIBARI["level"].keys())
    pilihan_level = st.selectbox("Pilih Level Latihan:", opsi_level)
    info_level = DATA_IKHTIBARI["level"][pilihan_level]

    st.caption(f"Mode penilaian: **{info_level['mode_penilaian']}** • Pengiriman **anonim** (tanpa Nama/NIM).")
    tampilkan_daftar_soal(pilihan_level, info_level)

    st.info(info_level["perintah_id"])
    jawaban_siswa = st.text_area(
        "Tulis jawaban bahasa Arab kamu di sini:",
        height=180 if info_level["tipe"] == "teks" else 140,
        placeholder="اكتب إجابتك هنا...",
        key=f"jawaban_{info_level['tipe']}",
    )

    if st.button("✅ Koreksi Jawaban", type="primary", use_container_width=True):
        if not jawaban_siswa.strip():
            st.warning("Silakan tulis jawaban terlebih dahulu sebelum menekan tombol koreksi.")
            tampilkan_footer()
            return

        if info_level["tipe"] == "kata":
            rincian = evaluasi_kata_lokal(info_level["items"], jawaban_siswa)
        else:
            rincian = evaluasi_kalimat_atau_teks_lokal(
                info_level["items"], jawaban_siswa, info_level["tipe"]
            )

        item_salah = [r for r in rincian if r["status"] == "salah" and r["jawaban"] != "(Tidak dijawab)"]
        gemini_api_key = get_secret("GEMINI_API_KEY")
        if item_salah and not is_placeholder(gemini_api_key):
            with st.spinner("Menyusun penjelasan kaidah hadzf dan ziyadah dengan AI..."):
                penjelasan_ai, peringatan_ai = perkaya_penjelasan_dengan_ai(gemini_api_key, item_salah)
            if peringatan_ai:
                st.caption(f"ℹ️ {peringatan_ai}")
            for it in rincian:
                if it["no"] in penjelasan_ai:
                    it["catatan"] = penjelasan_ai[it["no"]]

        ringkasan = hitung_ringkasan(rincian)
        tampilkan_hasil(ringkasan)

        gsheet_url = get_secret("GSHEET_WEBAPP_URL")
        admin_token = get_secret("ADMIN_PASSWORD")
        if not is_placeholder(gsheet_url) and not is_placeholder(admin_token):
            payload = {
                "Waktu": time.strftime("%Y-%m-%d %H:%M:%S"),
                "Latihan": "ikhtibari",
                "Bab": "Bab 3 - Al-Hadzf wa Az-Ziyadah",
                "Level": pilihan_level,
                "Benar": ringkasan["benar"],
                "Salah": ringkasan["salah"],
                "Total": ringkasan["total"],
                "Persen Benar": ringkasan["persen_benar"],
                "Persen Salah": ringkasan["persen_salah"],
                "Jawaban Mahasiswa": jawaban_siswa.strip(),
            }
            ok, err_gs = simpan_ke_gsheet(gsheet_url, admin_token, payload)
            if ok:
                st.toast("Rekap anonim tersimpan ke Google Sheets.")
            else:
                st.caption(f"⚠️ {err_gs}")

    tampilkan_footer()


def main():
    mode = st.sidebar.radio("Navigasi", ["✍️ Latihan Mahasiswa", "🔐 Dashboard Admin"])
    if mode == "🔐 Dashboard Admin":
        halaman_admin()
    else:
        halaman_mahasiswa()


if __name__ == "__main__":
    main()
