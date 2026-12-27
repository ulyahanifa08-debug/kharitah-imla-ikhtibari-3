import asyncio
import concurrent.futures
import csv
import difflib
import hashlib
import hmac
import html
import io
import os
import re
import shutil
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path

import requests
import streamlit as st
import streamlit.components.v1 as components

# ---------------------------------------------------------------------------
# 1. KONFIGURASI HALAMAN & TEMA (Mint Pastel — خَرِيطَةُ الْإِمْلَاءِ)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="خَرِيطَةُ الْإِمْلَاءِ — الإملاء الاختباري (الباب ٣)",
    page_icon="📝",
    layout="centered",
    initial_sidebar_state="collapsed",
)

PRIMARY = "#2bb5a0"
PRIMARY_DARK = "#1f8f7e"
PRIMARY_SOFT = "#eaf8f6"
BORDER_SOFT = "#b8e6de"
PASS_THRESHOLD = 75.0
TTS_CACHE_DIR = Path("/tmp/kharitah_imla_ikhtibari_tts")

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Noto+Naskh+Arabic:wght@400;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Plus Jakarta Sans', sans-serif;
    }}
    .hero-card {{
        background: linear-gradient(135deg, {PRIMARY} 0%, {PRIMARY_DARK} 100%);
        color: #ffffff;
        padding: 1.4rem 1.6rem;
        border-radius: 16px;
        text-align: center;
        margin-bottom: 1.2rem;
        box-shadow: 0 6px 18px rgba(43, 181, 160, 0.22);
    }}
    .hero-title-ar {{
        font-family: 'Amiri', 'Traditional Arabic', 'Noto Naskh Arabic', serif;
        font-size: 2.3rem;
        font-weight: 700;
        direction: rtl;
        margin: 0;
        line-height: 1.35;
    }}
    .hero-sub-ar {{
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', serif;
        font-size: 1.15rem;
        direction: rtl;
        opacity: 0.96;
        margin: 0.2rem 0 0.35rem 0;
    }}
    .hero-sub-id {{
        font-size: 0.9rem;
        opacity: 0.9;
        margin: 0;
    }}
    .rtl-box {{
        direction: rtl;
        text-align: right;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', 'Amiri', serif;
        font-size: 1.15rem;
        line-height: 1.8;
    }}
    .rule-badge {{
        display: inline-block;
        background: #dff4f0;
        color: #165e53;
        border: 1px solid #a7dfd4;
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 0.85rem;
        font-weight: 600;
        margin-bottom: 0.35rem;
    }}
    .info-card {{
        background-color: {PRIMARY_SOFT};
        border: 1px solid {BORDER_SOFT};
        border-right: 5px solid {PRIMARY};
        border-radius: 12px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 1rem;
    }}
    .audio-card {{
        background-color: #ffffff;
        border: 1.5px solid {BORDER_SOFT};
        border-radius: 14px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.95rem;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
    }}
    .item-label-ar {{
        direction: rtl;
        text-align: right;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', serif;
        font-size: 1.05rem;
        font-weight: 600;
        color: {PRIMARY_DARK};
        margin: 0.55rem 0 0.15rem 0;
    }}
    input[type="text"], textarea {{
        direction: rtl !important;
        text-align: right !important;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', 'Amiri', serif !important;
        font-size: 1.22rem !important;
    }}
    div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {{
        background-color: {PRIMARY};
        color: #ffffff;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.5rem 1.1rem;
    }}
    div.stButton > button:hover, div.stFormSubmitButton > button:hover, div.stDownloadButton > button:hover {{
        background-color: {PRIMARY_DARK};
        color: #ffffff;
    }}
    .eval-item {{
        border: 1px solid #e5ecea;
        border-radius: 10px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.65rem;
        background: #ffffff;
    }}
    .eval-ok {{
        border-right: 5px solid #2bb5a0;
        background: #f3fbf9;
    }}
    .eval-err {{
        border-right: 5px solid #d9534f;
        background: #fff7f7;
    }}
    .w-ok {{
        background: #d8f3ee;
        color: #0e5a4e;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        display: inline-block;
    }}
    .w-err {{
        background: #ffd9d8;
        color: #8b1e1b;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        text-decoration: underline wavy #d9534f;
        display: inline-block;
    }}
    .w-miss {{
        background: #f2f2f2;
        color: #666;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        font-style: italic;
        display: inline-block;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 2. UTILITAS SECRETS & BANK SOAL SET A / SET B (الباب الثالث)
# ---------------------------------------------------------------------------
def get_secret(key: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(key, default)).strip()
    except Exception:
        return default


def verify_admin_password(entered_pw: str) -> bool:
    expected_pw = get_secret("ADMIN_PASSWORD")
    if not entered_pw or not expected_pw:
        return False
    return hmac.compare_digest(entered_pw.encode("utf-8"), expected_pw.encode("utf-8"))


VOICE_OPTIONS = {
    "Hamed — Pria (Saudi, Fuṣḥā)": "ar-SA-HamedNeural",
    "Zariyah — Wanita (Saudi, Fuṣḥā)": "ar-SA-ZariyahNeural",
    "Shakir — Pria (Mesir, Fuṣḥā)": "ar-EG-ShakirNeural",
    "Salma — Wanita (Mesir, Fuṣḥā)": "ar-EG-SalmaNeural",
}

ARABIC_ORD = [
    "الْأُولَى",
    "الثَّانِيَةُ",
    "الثَّالِثَةُ",
    "الرَّابِعَةُ",
    "الْخَامِسَةُ",
    "السَّادِسَةُ",
    "السَّابِعَةُ",
    "الثَّامِنَةُ",
    "التَّاسِعَةُ",
    "الْعَاشِرَةُ",
]

LEVEL_META = {
    "1": {
        "label": "المستوى ١: مفردات وتراكيب (١٠ بنود)",
        "tab_title": "المستوى 1 (10 Kata/Frasa)",
        "tipe": "kata",
        "ord_prefix_ar": "الْكَلِمَةُ",
        "default_repeat": 3,
        "default_rep_pause": 2,
        "default_write_pause": 14,
        "muqaddimah_ar": (
            "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
            "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
            "هَذَا اخْتِبَارُ الْإِمْلَاءِ الِاخْتِبَارِيِّ، فِي بَابِ الْحَذْفِ وَالزِّيَادَةِ، لِلْمُسْتَوَى الْأَوَّلِ. "
            "اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا مَا تَسْمَعُونَهُ دُونَ الِاعْتِمَادِ عَلَى نَصٍّ مَكْتُوبٍ."
        ),
        "penutup_ar": "اِنْتَهَى الْإِمْلَاءُ الِاخْتِبَارِيُّ. رَاجِعُوا إِجَابَاتِكُمْ ثُمَّ أَرْسِلُوهَا. بَارَكَ اللَّهُ فِيكُمْ.",
        "instruksi_ar": "اِسْتَمِعُوا لِلصَّوْتِ ← اُكْتُبُوا ١٠ بُنُودٍ دُونَ مُسَاعَدَةٍ ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
        "instruksi_id": "Latihan evaluasi anonim. Klik Buat & Muat Audio Dikte atau Putar Ulang Per Nomor.",
        "audio_secret_key": "AUDIO_IKT_BAB3_L1_URL",
        "local_audio_candidates": ["audio/bab3_ikhtibari_l1.mp3", "audio/bab3_ikhtibari_l1.wav"],
    },
    "2": {
        "label": "المستوى ٢: جمل كاملة (٤ جمل)",
        "tab_title": "المستوى 2 (4 Kalimat)",
        "tipe": "kalimat",
        "ord_prefix_ar": "الْجُمْلَةُ",
        "default_repeat": 2,
        "default_rep_pause": 3,
        "default_write_pause": 15,
        "muqaddimah_ar": (
            "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
            "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
            "هَذَا اخْتِبَارُ الْإِمْلَاءِ الِاخْتِبَارِيِّ، فِي بَابِ الْحَذْفِ وَالزِّيَادَةِ، لِلْمُسْتَوَى الثَّانِي. "
            "سَأَقْرَأُ كُلَّ جُمْلَةٍ مَرَّتَيْنِ."
        ),
        "penutup_ar": "اِنْتَهَى الْإِمْلَاءُ الِاخْتِبَارِيُّ. رَاجِعُوا إِجَابَاتِكُمْ ثُمَّ أَرْسِلُوهَا.",
        "instruksi_ar": "اِسْتَمِعُوا لِلصَّوْتِ ← اُكْتُبُوا ٤ جُمَلٍ كَامِلَةٍ ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
        "instruksi_id": "Evaluasi anonim tingkat kalimat (dibaca 2 kali per kalimat).",
        "audio_secret_key": "AUDIO_IKT_BAB3_L2_URL",
        "local_audio_candidates": ["audio/bab3_ikhtibari_l2.mp3", "audio/bab3_ikhtibari_l2.wav"],
    },
    "3": {
        "label": "المستوى ٣: نصوص أكاديمية (فقرتان)",
        "tab_title": "المستوى 3 (2 Paragraf)",
        "tipe": "paragraf",
        "ord_prefix_ar": "الْفِقْرَةُ",
        "default_repeat": 1,
        "default_rep_pause": 2,
        "default_write_pause": 16,
        "muqaddimah_ar": (
            "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
            "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
            "هَذَا اخْتِبَارُ الْإِمْلَاءِ الِاخْتِبَارِيِّ، فِي بَابِ الْحَذْفِ وَالزِّيَادَةِ، لِلْمُسْتَوَى الثَّالِثِ. "
            "سَأَقْرَأُ فِقْرَتَيْنِ بِتَمَهُّلٍ."
        ),
        "penutup_ar": "اِنْتَهَى الْإِمْلَاءُ الِاخْتِبَارِيُّ. رَاجِعُوا إِجَابَاتِكُمْ ثُمَّ أَرْسِلُوهَا.",
        "instruksi_ar": "اِسْتَمِعُوا لِلنَّصِّ ← اُكْتُبُوا كُلَّ فِقْرَةٍ فِي خَانَتِهَا ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
        "instruksi_id": "Evaluasi anonim tingkat paragraf akademik.",
        "audio_secret_key": "AUDIO_IKT_BAB3_L3_URL",
        "local_audio_candidates": ["audio/bab3_ikhtibari_l3.mp3", "audio/bab3_ikhtibari_l3.wav"],
    },
}

QUESTION_SETS = {
    "Set A": {
        "1": [
            {"text": "هٰذَا", "rule": "حذف الألف (اسم إشارة)"},
            {"text": "ذٰلِكَ", "rule": "حذف الألف (اسم إشارة)"},
            {"text": "أُولَئِكَ", "rule": "حذف الألف + واو زائدة"},
            {"text": "عَمْرُو بْنُ سَعِيدٍ", "rule": "واو فارقة + حذف همزة ابن"},
            {"text": "مَرَرْتُ بِعَمْرٍو", "rule": "بقاء واو عمرو في الجر"},
            {"text": "أُولُو الْعَزْمِ", "rule": "زيادة الواو + حذف النون"},
            {"text": "مُعَلِّمُو الْفَصْلِ", "rule": "حذف النون للإضافة"},
            {"text": "فِئَةٌ", "rule": "رسم الهمزة والزيادة القياسية"},
            {"text": "لَمْ يَرْجُ", "rule": "حذف حرف العلة للجزم"},
            {"text": "يَرْجُو", "rule": "واو أصلية"},
        ],
        "2": [
            {"text": "هٰذَا طَالِبٌ مُجْتَهِدٌ، وَذٰلِكَ أُسْتَاذُهُ فِي الْقَاعَةِ.", "rule": "حذف الألف في أسماء الإشارة"},
            {"text": "سَلَّمَ أُولُو الْعِلْمِ عَلَى عَمْرُو بْنِ الْعَاصِ بَعْدَ الدَّرْسِ.", "rule": "زيادة الواو + واو عمرو + حذف ابن"},
            {"text": "الطُّلَّابُ فَهِمُوا الْقَاعِدَةَ، لٰكِنَّ بَعْضَهُمْ أَخْطَأَ فِي الشَّكْلِ.", "rule": "ألف فارقة + حذف الألف في لكنّ"},
            {"text": "لَا تَدْعُ إِلَّا اللّٰهَ، فَإِنَّهُ يَسْمَعُ الدُّعَاءَ.", "rule": "حذف حرف العلة + حذف الألف"},
        ],
        "3": [
            {
                "text": "يُعَدُّ إِتْقَانُ الْحَذْفِ وَالزِّيَادَةِ مِعْيَارًا دَقِيقًا لِسَلَامَةِ الرَّسْمِ الْإِمْلَائِيِّ؛ فَفِي «عَمْرُو بْنُ الْعَاصِ» تُثْبَتُ الْوَاوُ لِلتَّفْرِيقِ عَنْ «عُمَرَ»، بَيْنَمَا تَسْقُطُ فِي النَّصْبِ نَحْوَ «رَأَيْتُ عَمْرًا»، وَتُحْذَفُ نُونُ التَّثْنِيَةِ وَالْجَمْعِ عِنْدَ الْإِضَافَةِ كَمَا فِي «مُعَلِّمُو اللُّغَةِ».",
                "rule": "واو عمرو، سقوطها في النصب، وحذف النون للإضافة",
            },
            {
                "text": "كَمَا يَقْتَضِي التَّحْرِيرُ الْعِلْمِيُّ الْتِزَامَ الأَلِفِ الْفَارِقَةِ مَعَ وَاوِ الْجَمَاعَةِ فِي «دَرَسُوا» وَ«لَمْ يَكْتُبُوا»، دُونَ إِضَافَتِهَا إِلَى الْوَاوِ الْأَصْلِيَّةِ فِي «يَسْمُو» أَوْ وَاوِ الْجَمْعِ الْمُضَافَةِ فِي «حَاضِرُو النَّدْوَةِ»، مَعَ مُرَاعَاةِ حَذْفِ حَرْفِ الْعِلَّةِ فِي الْأَفْعَالِ الْمَجْزُومَةِ مِثْلَ «لَمْ يَسْعَ».",
                "rule": "الألف الفارقة مقابل الواو الأصلية والمضافة + الجزم",
            },
        ],
    },
    "Set B": {
        "1": [
            {"text": "هٰؤُلَاءِ", "rule": "حذف الألف (اسم إشارة)"},
            {"text": "الرَّحْمٰنُ", "rule": "حذف الألف وسط الكلمة"},
            {"text": "ابْنُ خَلْدُونَ", "rule": "ثبوت همزة ابن في الابتداء"},
            {"text": "زَيْدُ بْنُ ثَابِتٍ", "rule": "حذف همزة ابن بين علمين"},
            {"text": "أُولَاتُ الْفَضْلِ", "rule": "واو زائدة رسمًا"},
            {"text": "كَاتِبُو الْمَقَالِ", "rule": "حذف النون للإضافة"},
            {"text": "ادْعُ", "rule": "حذف حرف العلة في الأمر"},
            {"text": "اقْضِ", "rule": "حذف حرف العلة في الأمر"},
            {"text": "كَتَبُوا", "rule": "ألف فارقة بعد واو الجماعة"},
            {"text": "رَأَيْتُ عَمْرًا", "rule": "سقوط واو عمرو في النصب"},
        ],
        "2": [
            {"text": "هٰؤُلَاءِ بَاحِثُونَ، وَابْنُ خَلْدُونَ أَقْدَمُهُمْ ذِكْرًا فِي التَّارِيخِ.", "rule": "حذف الألف + ثبوت ابن"},
            {"text": "تَلَامِيذُ الْعَرَبِيَّةِ قَرَءُوا النَّصَّ، ثُمَّ نَاقَشَهُ كَاتِبُو الْمَقَالِ.", "rule": "ألف فارقة + حذف النون"},
            {"text": "ادْعُ رَبَّكَ بِصِدْقٍ، وَاقْضِ حَاجَةَ الْمُسْتَفْتِي دُونَ تَأْخِيرٍ.", "rule": "حذف حرف العلة في الأمر"},
            {"text": "إِنَّ الرَّحْمٰنَ عَلَّمَ الْقُرْآنَ، وَقَدْ زَارَ الْفَرِيقُ عَمْرًا أَمْسِ.", "rule": "حذف الألف + سقوط واو عمرو"},
        ],
        "3": [
            {
                "text": "يَتَّضِحُ أَثَرُ الْحَذْفِ وَالزِّيَادَةِ فِي دِقَّةِ الضَّبْطِ الْإِمْلَائِيِّ؛ فَفِي «هٰؤُلَاءِ» وَ«الرَّحْمٰنِ» يُحْذَفُ الأَلِفُ لَفْظًا مُثْبَتًا فِي الرَّسْمِ التَّقْدِيرِيِّ، وَفِي «زَيْدُ بْنُ ثَابِتٍ» تَسْقُطُ هَمْزَةُ «ابْنِ» لِوُقُوعِهَا بَيْنَ عَلَمَيْنِ، خِلَافًا لِابْتِدَاءِ الْكَلَامِ نَحْوَ «ابْنُ سِينَا».",
                "rule": "الحذف في الأسماء والأعلام",
            },
            {
                "text": "وَيَلْتَبِسُ عَلَى بَعْضِ الدَّارِسِينَ التَّفْرِيقُ بَيْنَ الْوَاوِ الْفَارِقَةِ وَالْإِضَافَةِ؛ فَيُكْتَبُ «تَعَلَّمُوا» بِأَلِفٍ فَارِقَةٍ بَعْدَ وَاوِ الْجَمَاعَةِ، بَيْنَمَا يُكْتَبُ «مُعَلِّمُو الْقِسْمِ» بِحَذْفِ النُّونِ دُونَ أَلِفٍ، وَتُحْذَفُ حُرُوفُ الْعِلَّةِ فِي الْأَمْرِ وَالْجَزْمِ كَمَا فِي «ادْعُ» وَ«لَمْ تَنْسَ».",
                "rule": "الألف الفارقة مقابل الإضافة والجزم",
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# 3. MESIN AUDIO: FILE LOKAL / GOOGLE DRIVE / GENERATOR TTS OTOMATIS
# ---------------------------------------------------------------------------
def safe_play_audio(audio_data, fmt: str = "audio/mp3", autoplay: bool = False):
    if autoplay:
        try:
            st.audio(audio_data, format=fmt, autoplay=True)
            return
        except TypeError:
            pass
    st.audio(audio_data, format=fmt)


def extract_gdrive_id(url: str) -> str | None:
    if not url:
        return None
    for pat in (r"/file/d/([a-zA-Z0-9_-]+)", r"[?&]id=([a-zA-Z0-9_-]+)"):
        match = re.search(pat, url)
        if match:
            return match.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{20,}", url.strip()):
        return url.strip()
    return None


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_gdrive_audio(drive_id: str) -> tuple[bytes | None, str]:
    dl_urls = [
        f"https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm=t",
        f"https://drive.google.com/uc?export=download&id={drive_id}",
    ]
    headers = {"User-Agent": "Mozilla/5.0"}
    for u in dl_urls:
        try:
            r = requests.get(u, headers=headers, timeout=(10, 30), allow_redirects=True)
            if r.status_code != 200 or not r.content:
                continue
            ctype = r.headers.get("Content-Type", "").lower()
            head = r.content[:200].lower()
            if b"<html" in head or b"<!doctype html" in head:
                continue
            if "audio/wav" in ctype or r.content.startswith(b"RIFF"):
                return r.content, "audio/wav"
            if "audio/mpeg" in ctype or r.content.startswith(b"ID3") or r.content[:2] in (b"\xff\xfb", b"\xff\xf3"):
                return r.content, "audio/mp3"
            if "audio" in ctype or "octet-stream" in ctype:
                return r.content, "audio/mp3"
        except Exception:
            continue
    return None, ""


def _run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def _edge_tts_bytes(text: str, voice: str, rate_str: str, timeout_s: float = 10.0) -> bytes:
    import edge_tts

    async def _collect() -> bytes:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate_str)
        buf = io.BytesIO()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                buf.write(chunk["data"])
        return buf.getvalue()

    data = await asyncio.wait_for(_collect(), timeout=timeout_s)
    if not data:
        raise RuntimeError("edge-tts mengembalikan audio kosong.")
    return data


def _gtts_bytes(text: str, slow: bool = False) -> bytes:
    from gtts import gTTS

    buf = io.BytesIO()
    gTTS(text=text, lang="ar", slow=slow).write_to_fp(buf)
    data = buf.getvalue()
    if not data:
        raise RuntimeError("gTTS mengembalikan audio kosong.")
    return data


def _is_valid_audio_bytes(data: bytes) -> bool:
    if not data or len(data) < 300:
        return False
    return data.startswith(b"ID3") or data.startswith(b"RIFF") or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")


def _tts_cache_path(engine: str, voice: str, rate_pct: int, text: str) -> Path:
    digest = hashlib.sha256(f"{engine}|{voice}|{rate_pct}|{text}".encode("utf-8")).hexdigest()[:24]
    return TTS_CACHE_DIR / f"{digest}.mp3"


def synthesize_segment(text: str, voice: str, rate_pct: int, engine: str = "edge") -> tuple[bytes, str]:
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rate_str = f"{rate_pct:+d}%"

    if engine == "edge":
        cpath = _tts_cache_path("edge", voice, rate_pct, text)
        if cpath.exists():
            cached = cpath.read_bytes()
            if _is_valid_audio_bytes(cached):
                return cached, "edge"
        try:
            data = _run_async(_edge_tts_bytes(text, voice, rate_str))
            if _is_valid_audio_bytes(data):
                cpath.write_bytes(data)
                return data, "edge"
        except Exception:
            engine = "gtts"

    slow_flag = rate_pct <= -15
    cpath = _tts_cache_path("gtts", "ar", int(slow_flag), text)
    if cpath.exists():
        cached = cpath.read_bytes()
        if _is_valid_audio_bytes(cached):
            return cached, "gtts"
    data = _gtts_bytes(text, slow=slow_flag)
    cpath.write_bytes(data)
    return data, "gtts"


def has_audio_merger() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        import pydub  # noqa: F401
        return True
    except Exception:
        return False


@st.cache_data(ttl=86400, show_spinner=False)
def build_full_dictation_mp3(
    set_name: str,
    level_id: str,
    voice: str,
    rate_pct: int,
    repeat_count: int,
    rep_pause_s: int,
    write_pause_s: int,
    engine_pref: str = "edge",
) -> tuple[bytes, str]:
    if not has_audio_merger():
        raise RuntimeError("Penggabungan audio penuh membutuhkan `ffmpeg` dan `pydub`.")

    from pydub import AudioSegment

    cfg = LEVEL_META[level_id]
    items = QUESTION_SETS[set_name][level_id]
    item_texts = [it["text"] for it in items]
    muq_bytes, active_engine = synthesize_segment(cfg["muqaddimah_ar"], voice, rate_pct, engine=engine_pref)
    raw_map: dict[str, bytes] = {cfg["muqaddimah_ar"]: muq_bytes}

    ord_labels = [
        f"{cfg['ord_prefix_ar']} {ARABIC_ORD[idx]}" if idx < len(ARABIC_ORD) else f"{cfg['ord_prefix_ar']} {idx + 1}"
        for idx in range(len(item_texts))
    ]
    all_texts = [cfg["penutup_ar"], *ord_labels, *item_texts]
    unique_texts = [t for t in dict.fromkeys(all_texts) if t not in raw_map]

    if unique_texts:
        def _worker(txt: str) -> tuple[str, bytes]:
            data, _used = synthesize_segment(txt, voice, rate_pct, engine=active_engine)
            return txt, data

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for txt, data in pool.map(_worker, unique_texts):
                raw_map[txt] = data

    def to_seg(txt: str) -> AudioSegment:
        return AudioSegment.from_file(io.BytesIO(raw_map[txt]), format="mp3")

    combined = AudioSegment.silent(duration=300)
    combined += to_seg(cfg["muqaddimah_ar"])
    combined += AudioSegment.silent(duration=2500)

    for ord_label, item_text in zip(ord_labels, item_texts):
        combined += to_seg(ord_label)
        combined += AudioSegment.silent(duration=1000)
        item_seg = to_seg(item_text)
        for rep in range(repeat_count):
            combined += item_seg
            if rep < repeat_count - 1:
                combined += AudioSegment.silent(duration=rep_pause_s * 1000)
        combined += AudioSegment.silent(duration=write_pause_s * 1000)

    combined += to_seg(cfg["penutup_ar"])
    combined += AudioSegment.silent(duration=500)

    out = io.BytesIO()
    combined.export(out, format="mp3", bitrate="48k")
    label = f"edge-tts ({voice})" if active_engine == "edge" else "gTTS (Arab)"
    return out.getvalue(), label


@st.cache_data(ttl=86400, show_spinner=False)
def build_single_item_mp3(
    text: str,
    voice: str,
    rate_pct: int,
    repeat_count: int,
    rep_pause_s: int,
    engine_pref: str = "edge",
) -> tuple[bytes, str]:
    raw, used = synthesize_segment(text, voice, rate_pct, engine=engine_pref)
    label = f"edge-tts ({voice})" if used == "edge" else "gTTS (Arab)"
    if repeat_count <= 1 or not has_audio_merger():
        return raw, label

    from pydub import AudioSegment

    seg = AudioSegment.from_file(io.BytesIO(raw), format="mp3")
    silence = AudioSegment.silent(duration=rep_pause_s * 1000)
    combined = AudioSegment.silent(duration=150)
    for rep in range(repeat_count):
        combined += seg
        if rep < repeat_count - 1:
            combined += silence
    combined += AudioSegment.silent(duration=250)

    out = io.BytesIO()
    combined.export(out, format="mp3", bitrate="48k")
    return out.getvalue(), label


def find_external_audio(level_cfg: dict) -> tuple[str | None, str, str]:
    for path in level_cfg["local_audio_candidates"]:
        if os.path.exists(path):
            fmt = "audio/wav" if path.lower().endswith(".wav") else "audio/mp3"
            return "local", path, fmt

    url = get_secret(level_cfg["audio_secret_key"])
    if url:
        if "drive.google.com" in url or re.fullmatch(r"[a-zA-Z0-9_-]{20,}", url):
            drive_id = extract_gdrive_id(url)
            if drive_id:
                audio_bytes, mime = fetch_gdrive_audio(drive_id)
                if audio_bytes:
                    return "bytes", audio_bytes, mime
                return "iframe", f"https://drive.google.com/file/d/{drive_id}/preview", ""
        fmt = "audio/wav" if ".wav" in url.lower() else "audio/mp3"
        return "url", url, fmt

    return None, "", ""


def render_audio_section(set_name: str, level_id: str, cfg: dict, items: list[dict]) -> str:
    st.markdown('<div class="audio-card">', unsafe_allow_html=True)
    st.markdown(f"**🎧 Audio Dikte — {cfg['tab_title']} ({set_name})**")

    ext_kind, ext_data, ext_mime = find_external_audio(cfg)
    status_label = "Generator TTS otomatis"

    with st.expander("⚙️ Pengaturan Suara Otomatis (Opsional)", expanded=False):
        c_v, c_r = st.columns(2)
        with c_v:
            voice_label = st.selectbox("Pilihan Suara Arab:", list(VOICE_OPTIONS.keys()), index=0, key=f"voice_ikt_l{level_id}")
        with c_r:
            rate_pct = st.slider("Tempo Baca (%):", -25, 10, -10, 5, key=f"rate_ikt_l{level_id}")
        c_rep, c_wp = st.columns(2)
        with c_rep:
            repeat_count = st.number_input("Pengulangan per nomor:", 1, 5, int(cfg["default_repeat"]), 1, key=f"rep_ikt_l{level_id}")
        with c_wp:
            write_pause_s = st.slider("Jeda Tulis (detik):", 3, 25, int(cfg["default_write_pause"]), 1, key=f"wpause_ikt_l{level_id}")
        voice_code = VOICE_OPTIONS[voice_label]
        rep_pause_s = int(cfg["default_rep_pause"])

    if ext_kind == "local" and set_name == "Set A":
        safe_play_audio(ext_data, fmt=ext_mime)
        status_label = f"File lokal ({ext_data})"
    elif ext_kind in ("bytes", "url") and set_name == "Set A":
        safe_play_audio(ext_data, fmt=ext_mime)
        status_label = "Google Drive / URL langsung"
    elif ext_kind == "iframe" and set_name == "Set A":
        components.iframe(ext_data, height=84, scrolling=False)
        status_label = "Google Drive (iframe preview)"
    else:
        full_state_key = f"auto_full_audio_ikt_{set_name}_l{level_id}"
        c_gen, c_dl = st.columns([2, 1])
        with c_gen:
            gen_clicked = st.button("🔊 Buat & Muat Audio Dikte Lengkap", key=f"btn_gen_full_ikt_{set_name}_l{level_id}", use_container_width=True)
        if gen_clicked:
            with st.spinner("Sedang membuat audio dikte..."):
                try:
                    mp3_bytes, engine_used = build_full_dictation_mp3(
                        set_name=set_name,
                        level_id=level_id,
                        voice=voice_code,
                        rate_pct=int(rate_pct),
                        repeat_count=int(repeat_count),
                        rep_pause_s=rep_pause_s,
                        write_pause_s=int(write_pause_s),
                        engine_pref="edge",
                    )
                    st.session_state[full_state_key] = {"bytes": mp3_bytes, "engine": engine_used}
                except Exception as exc:
                    st.warning(f"Audio penuh belum dapat digabungkan: {exc}")

        saved_full = st.session_state.get(full_state_key)
        if saved_full:
            with c_dl:
                st.download_button(
                    "⬇️ Unduh MP3",
                    data=saved_full["bytes"],
                    file_name=f"bab3_ikhtibari_{set_name.lower().replace(' ', '')}_l{level_id}.mp3",
                    mime="audio/mp3",
                    key=f"dl_full_ikt_{set_name}_l{level_id}",
                    use_container_width=True,
                )
            safe_play_audio(saved_full["bytes"], fmt="audio/mp3")
            status_label = f"Auto TTS ({saved_full['engine']})"

    st.markdown("</div>", unsafe_allow_html=True)

    active_item_key = f"active_item_audio_ikt_{set_name}_l{level_id}"
    with st.expander("🔁 Putar Ulang Per Nomor", expanded=(ext_kind is None and not has_audio_merger())):
        n_items = len(items)
        n_cols = 5 if n_items >= 10 else (4 if n_items >= 4 else 2)
        cols = st.columns(n_cols)
        for idx, item_obj in enumerate(items):
            with cols[idx % n_cols]:
                if st.button(f"No. {idx + 1}", key=f"play_item_ikt_{set_name}_l{level_id}_i{idx + 1}", use_container_width=True):
                    with st.spinner(f"Memuat audio No. {idx + 1}..."):
                        try:
                            item_bytes, item_engine = build_single_item_mp3(
                                text=item_obj["text"],
                                voice=voice_code,
                                rate_pct=int(rate_pct),
                                repeat_count=int(repeat_count),
                                rep_pause_s=rep_pause_s,
                                engine_pref="edge",
                            )
                            st.session_state[active_item_key] = {"no": idx + 1, "bytes": item_bytes, "engine": item_engine}
                        except Exception as exc:
                            st.error(f"Gagal memuat suara No. {idx + 1}: {exc}")

        active_item = st.session_state.get(active_item_key)
        if active_item:
            st.markdown(f"**Memutar Nomor {active_item['no']}** *({active_item['engine']})*")
            safe_play_audio(active_item["bytes"], fmt="audio/mp3", autoplay=True)

    return status_label


# ---------------------------------------------------------------------------
# 4. NORMALISASI, EVALUASI & KIRIM ANONIM KE APPS SCRIPT
# ---------------------------------------------------------------------------
HARAKAT_LOOSE_RE = re.compile(r"[\u064B-\u0652\u0670\u0640]")
HARAKAT_STRICT_RE = re.compile(r"[\u064B-\u0652\u0640]")
INVISIBLE_RE = re.compile(r"[\u200B-\u200F\u202A-\u202E\uFEFF]")
PUNCT_CHARS = set(".,،؛;:?؟!()[]\"'«»—-_")


def normalize_arabic(text: str, strict_rasm: bool = False) -> str:
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = INVISIBLE_RE.sub("", cleaned)
    cleaned = (HARAKAT_STRICT_RE if strict_rasm else HARAKAT_LOOSE_RE).sub("", cleaned)
    if not strict_rasm:
        cleaned = cleaned.replace("\u0671", "\u0627")
    cleaned = "".join(" " if ch in PUNCT_CHARS else ch for ch in cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def build_word_diff_html(expected_raw: str, actual_raw: str, strict_rasm: bool = False) -> str:
    exp_words = normalize_arabic(expected_raw, strict_rasm=strict_rasm).split()
    act_words = normalize_arabic(actual_raw, strict_rasm=strict_rasm).split()
    if not act_words:
        return '<span class="w-miss">(kosong)</span>'

    sm = difflib.SequenceMatcher(None, exp_words, act_words)
    parts = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for w in act_words[j1:j2]:
                parts.append(f'<span class="w-ok">{html.escape(w)}</span>')
        elif tag in ("replace", "insert"):
            for w in act_words[j1:j2]:
                parts.append(f'<span class="w-err">{html.escape(w)}</span>')
        elif tag == "delete":
            for w in exp_words[i1:i2]:
                parts.append(f'<span class="w-miss">[{html.escape(w)}]</span>')
    return " ".join(parts)


def score_item(expected_raw: str, actual_raw: str, strict_rasm: bool = False) -> float:
    exp_norm = normalize_arabic(expected_raw, strict_rasm=strict_rasm)
    act_norm = normalize_arabic(actual_raw, strict_rasm=strict_rasm)
    if not act_norm:
        return 0.0
    return round(difflib.SequenceMatcher(None, exp_norm, act_norm).ratio() * 100.0, 1)


def send_anon_to_apps_script(payload: dict) -> tuple[bool, str]:
    url = get_secret("APPS_SCRIPT_URL")
    if not url:
        return False, "APPS_SCRIPT_URL belum diatur di Streamlit Secrets."
    token = get_secret("GSHEET_TOKEN")
    body_payload = {
        k: v for k, v in payload.items()
        if k not in ("Nama", "nama", "NIM", "nim", "Status_Lulus")
    }
    body_payload["tipe_evaluasi"] = "ikhtibari"
    if token:
        body_payload["token"] = token
    try:
        resp = requests.post(url, json=body_payload, timeout=12)
        if resp.status_code not in (200, 201):
            return False, f"Gagal mengirim (HTTP {resp.status_code})."
        try:
            body = resp.json()
            if isinstance(body, dict):
                if str(body.get("status", "")).lower() in ("error", "fail", "failed"):
                    return False, f"Apps Script error: {body.get('message', 'unknown')}"
                status_lulus = body.get("status_lulus")
                if status_lulus:
                    return True, f"Rekap anonim tersimpan ({status_lulus})."
        except ValueError:
            pass
        return True, "Rekap anonim berhasil dikirim ke Google Sheets."
    except Exception as exc:
        return False, f"Gagal koneksi ke Apps Script: {exc}"


# ---------------------------------------------------------------------------
# 5. ANTARMUKA UTAMA
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-card">
        <div class="hero-title-ar">خَرِيطَةُ الْإِمْلَاءِ</div>
        <div class="hero-sub-ar">الْفَصْلُ الثَّالِثُ: الْحَذْفُ وَالزِّيَادَةُ — الْإِمْلَاءُ الِاخْتِبَارِيُّ</div>
        <p class="hero-sub-id">Bab 3: Al-Hadzf wa Az-Ziyadah — Evaluasi Anonim (Tanpa Nama/NIM)</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if "riwayat_ikt_b3" not in st.session_state:
    st.session_state.riwayat_ikt_b3 = []
if "paket_soal_ikt_b3" not in st.session_state:
    st.session_state.paket_soal_ikt_b3 = "Set A"

with st.sidebar:
    st.header("Pengaturan Evaluasi")
    st.caption("Mode latihan/evaluasi anonim: nama dan NIM tidak dikumpulkan.")
    paket_pilihan = st.selectbox(
        "Paket Soal (3 Mustawa):",
        ["Set A", "Set B", "Acak per Sesi"],
        index=0,
        key="sel_paket_ikt_b3",
    )
    if paket_pilihan in ("Set A", "Set B"):
        st.session_state.paket_soal_ikt_b3 = paket_pilihan
    elif st.button("🔀 Acak Paket Set A / Set B", key="btn_acak_paket_ikt_b3", use_container_width=True):
        st.session_state.paket_soal_ikt_b3 = "Set B" if st.session_state.paket_soal_ikt_b3 == "Set A" else "Set A"

    strict_rasm = st.checkbox("Mode ketat rasm (jaga alif khanjariyah/هٰذَا)", value=False)
    kirim_sheets = st.checkbox("Kirim rekap anonim ke Google Sheets", value=True)

    st.markdown("---")
    with st.expander("🔐 Mode Admin", expanded=False):
        admin_pw = st.text_input("Password Admin", type="password", key="admin_pw_ikt_b3")
        if verify_admin_password(admin_pw):
            st.success("Admin aktif")
            st.write(f"Total submit anonim sesi ini: **{len(st.session_state.riwayat_ikt_b3)}**")
            if st.session_state.riwayat_ikt_b3:
                st.dataframe(st.session_state.riwayat_ikt_b3, use_container_width=True)
                buf_adm = io.StringIO()
                writer_adm = csv.DictWriter(
                    buf_adm,
                    fieldnames=["Submission_ID", "Waktu", "Bab", "Paket", "Mustawa", "Mode", "Rata-rata (%)", "Status_Lulus"],
                )
                writer_adm.writeheader()
                writer_adm.writerows(st.session_state.riwayat_ikt_b3)
                st.download_button(
                    "⬇️ Ekspor CSV Admin",
                    data=buf_adm.getvalue().encode("utf-8-sig"),
                    file_name=f"admin_bab3_ikhtibari_anon_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    key="dl_admin_csv_ikt_b3",
                )
            if st.button("🗑️ Reset Riwayat Sesi", key="btn_reset_riwayat_ikt_b3"):
                st.session_state.riwayat_ikt_b3 = []
                st.rerun()
        elif admin_pw:
            st.error("Password admin salah atau ADMIN_PASSWORD belum diatur di Secrets.")

active_set = st.session_state.paket_soal_ikt_b3
tab_keys = list(LEVEL_META.keys())
tabs = st.tabs([LEVEL_META[k]["tab_title"] for k in tab_keys])

for tab_obj, level_id in zip(tabs, tab_keys):
    with tab_obj:
        cfg = LEVEL_META[level_id]
        items = QUESTION_SETS[active_set][level_id]

        st.markdown(
            f"""
            <div class="info-card">
                <div class="rtl-box"><b>{cfg['label']}</b><br>{cfg['instruksi_ar']}</div>
                <div style="font-size:0.9rem; color:#2b4a46; margin-top:0.4rem;">
                    {cfg['instruksi_id']} · Paket aktif: <b>{active_set}</b>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        audio_status = render_audio_section(active_set, level_id, cfg, items)

        with st.form(key=f"form_ikt_l{level_id}"):
            jawaban_list = []
            for idx, _item in enumerate(items, start=1):
                st.markdown(
                    f'<div class="item-label-ar">{cfg["ord_prefix_ar"]} ({idx})</div>',
                    unsafe_allow_html=True,
                )
                in_key = f"in_ikt_l{level_id}_i{idx}"
                if cfg["tipe"] == "kata":
                    val = st.text_input(
                        label=f"Jawaban {idx}",
                        label_visibility="collapsed",
                        key=in_key,
                        placeholder="اكتب الكلمة هنا...",
                    )
                elif cfg["tipe"] == "kalimat":
                    val = st.text_area(
                        label=f"Jawaban {idx}",
                        label_visibility="collapsed",
                        height=78,
                        key=in_key,
                        placeholder="اكتب الجملة هنا...",
                    )
                else:
                    val = st.text_area(
                        label=f"Jawaban {idx}",
                        label_visibility="collapsed",
                        height=135,
                        key=in_key,
                        placeholder="اكتب الفقرة هنا...",
                    )
                jawaban_list.append(val)

            c_sub, c_rst = st.columns([3, 1])
            with c_sub:
                submitted = st.form_submit_button("✅ إِرْسَالٌ وَتَصْحِيحٌ (Kirim & Nilai Anonim)", use_container_width=True)
            with c_rst:
                reset_clicked = st.form_submit_button("↺ Ulangi", use_container_width=True)

        if reset_clicked:
            for idx in range(1, len(items) + 1):
                st.session_state.pop(f"in_ikt_l{level_id}_i{idx}", None)
            st.rerun()

        if submitted:
            if not any((j or "").strip() for j in jawaban_list):
                st.info("Semua kolom masih kosong—silakan isi jawaban terlebih dahulu sebelum mengirim.")
            total_skor = 0.0
            detail_rows = []
            st.markdown("### 📊 نَتِيجَةُ الِاخْتِبَارِ (Hasil Koreksi)")

            for idx, (item_obj, act_txt) in enumerate(zip(items, jawaban_list), start=1):
                exp_txt = item_obj["text"]
                rule_txt = item_obj.get("rule", "")
                skor = score_item(exp_txt, act_txt, strict_rasm=strict_rasm)
                total_skor += skor
                detail_rows.append({"id": idx, "skor": skor, "jawaban": act_txt})

                is_ok = skor >= 99.9
                cls_box = "eval-item eval-ok" if is_ok else "eval-item eval-err"
                diff_html = build_word_diff_html(exp_txt, act_txt, strict_rasm=strict_rasm)
                st.markdown(
                    f"""
                    <div class="{cls_box}">
                        <div style="display:flex; justify-content:space-between; font-size:0.88rem; margin-bottom:4px;">
                            <b>Nomor {idx}</b>
                            <span>Akurasi: <b>{skor}%</b></span>
                        </div>
                        <div class="rule-badge">{html.escape(rule_txt)}</div>
                        <div class="rtl-box" style="font-size:1.1rem;"><b>النَّمُوذَجُ:</b> {html.escape(exp_txt)}</div>
                        <div class="rtl-box" style="font-size:1.1rem;"><b>إِجَابَتُكَ:</b> {diff_html}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            rata_rata = round(total_skor / len(items), 1)
            status_lulus = "LULUS" if rata_rata >= PASS_THRESHOLD else "PERLU_ULANG"
            mode_label = "Ketat Rasm" if strict_rasm else "Standar"
            sub_id = f"IKT-{uuid.uuid4().hex[:8].upper()}"
            st.success(
                f"🎯 Rata-rata Akurasi ({cfg['tab_title']}, {active_set}, {mode_label}): **{rata_rata}%** "
                f"({status_lulus}) | ID Anonim: `{sub_id}` | Audio: {audio_status}"
            )

            catatan = {
                "Submission_ID": sub_id,
                "Waktu": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Bab": "Bab 3 - Ikhtibari",
                "Paket": active_set,
                "Mustawa": cfg["tab_title"],
                "Mode": mode_label,
                "Rata-rata (%)": rata_rata,
                "Status_Lulus": status_lulus,
            }
            st.session_state.riwayat_ikt_b3.append(catatan)

            if kirim_sheets:
                ok, msg = send_anon_to_apps_script({**catatan, "detail": detail_rows})
                (st.toast if ok else st.warning)(msg)
