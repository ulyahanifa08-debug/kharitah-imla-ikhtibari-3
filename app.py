import difflib
import html
import re
import unicodedata
import uuid
from datetime import datetime

import requests
import streamlit as st

st.set_page_config(page_title="خَرِيطَةُ الْإِمْلَاءِ — Exam Mode", page_icon="🧾", layout="wide")

# Nuansa kertas ujian & aksen teal-slate (beda dari kartu mint-hero Istima')
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }
    .exam-banner {
        display: flex; justify-content: space-between; align-items: center; gap: 1rem;
        background: #f4f7f7; border: 1px solid #cbd8d6; border-top: 4px solid #16697a;
        border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1rem;
    }
    .exam-ar { font-family: 'Amiri', serif; font-size: 1.75rem; direction: rtl; color: #0f3d47; }
    .sheet-card {
        background: #ffffff; border: 1px solid #dce5e4; border-radius: 10px;
        padding: 0.9rem 1rem; margin-bottom: 0.7rem;
    }
    .q-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem; }
    .q-tag {
        font-size: 0.78rem; background: #e6f1f3; color: #16697a;
        padding: 2px 8px; border-radius: 4px; font-weight: 600;
    }
    .ar-input input, .ar-input textarea {
        direction: rtl !important; text-align: right !important;
        font-family: 'Amiri', serif !important; font-size: 1.25rem !important;
    }
    .diff-rtl { direction: rtl; text-align: right; font-family: 'Amiri', serif; font-size: 1.2rem; }
    .tok-ok { background: #dcfce7; color: #14532d; padding: 0 5px; border-radius: 4px; }
    .tok-bad { background: #fee2e2; color: #7f1d1d; padding: 0 5px; border-radius: 4px; text-decoration: underline wavy #dc2626; }
    </style>
    """,
    unsafe_allow_html=True,
)

SOAL_EXAM = {
    "Mustawa 1 (10 Butir)": [
        ("هٰذَا", "حذف الألف"), ("ذٰلِكَ", "حذف الألف"), ("أُولَئِكَ", "حذف وزيادة"),
        ("عَمْرُو بْنُ سَعِيدٍ", "واو عمرو وحذف ابن"), ("مَرَرْتُ بِعَمْرٍو", "واو عمرو في الجر"),
        ("أُولُو الْعَزْمِ", "زيادة وحذف النون"), ("مُعَلِّمُو الْفَصْلِ", "حذف النون للإضافة"),
        ("فِئَةٌ", "رسم قياسي"), ("لَمْ يَرْجُ", "حذف حرف العلة"), ("يَرْجُو", "واو أصلية"),
    ],
    "Mustawa 2 (4 Kalimat)": [
        ("هٰذَا طَالِبٌ مُجْتَهِدٌ، وَذٰلِكَ أُسْتَاذُهُ فِي الْقَاعَةِ.", "حذف الألف"),
        ("سَلَّمَ أُولُو الْعِلْمِ عَلَى عَمْرُو بْنِ الْعَاصِ بَعْدَ الدَّرْسِ.", "واو عمرو وابن"),
        ("الطُّلَّابُ فَهِمُوا الْقَاعِدَةَ، لٰكِنَّ بَعْضَهُمْ أَخْطَأَ فِي الشَّكْلِ.", "ألف فارقة ولكنّ"),
        ("لَا تَدْعُ إِلَّا اللّٰهَ، فَإِنَّهُ يَسْمَعُ الدُّعَاءَ.", "جزم ولفظ الجلالة"),
    ],
    "Mustawa 3 (2 Paragraf)": [
        ("يُعَدُّ إِتْقَانُ الْحَذْفِ وَالزِّيَادَةِ مِعْيَارًا دَقِيقًا لِسَلَامَةِ الرَّسْمِ الْإِمْلَائِيِّ؛ فَفِي «عَمْرُو بْنُ الْعَاصِ» تُثْبَتُ الْوَاوُ لِلتَّفْرِيقِ عَنْ «عُمَرَ».", "الواو وحذف النون"),
        ("كَمَا يَقْتَضِي التَّحْرِيرُ الْعِلْمِيُّ الْتِزَامَ الأَلِفِ الْفَارِقَةِ مَعَ وَاوِ الْجَمَاعَةِ فِي «دَرَسُوا» دُونَ إِضَافَتِهَا إِلَى «يَسْمُو».", "الألف الفارقة"),
    ],
}

HARAKAT_RE = re.compile(r"[\u064B-\u0652\u0670\u0640]")

def norm_ar(s: str, strict: bool = False) -> str:
    s = unicodedata.normalize("NFC", s or "")
    s = s if strict else HARAKAT_RE.sub("", s)
    return re.sub(r"\s+", " ", s).strip()

def diff_tokens(exp: str, act: str, strict: bool) -> str:
    ew, aw = norm_ar(exp, strict).split(), norm_ar(act, strict).split()
    if not aw:
        return "<span style='color:#888'>(kosong)</span>"
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ew, aw).get_opcodes():
        if tag == "equal":
            out.extend(f"<span class='tok-ok'>{html.escape(w)}</span>" for w in aw[j1:j2])
        elif tag in ("replace", "insert"):
            out.extend(f"<span class='tok-bad'>{html.escape(w)}</span>" for w in aw[j1:j2])
    return " ".join(out)

st.markdown(
    """
    <div class="exam-banner">
        <div>
            <div style="font-size:0.8rem; letter-spacing:0.06em; color:#16697a; font-weight:700;">LEMBAH EVALUASI ANONIM · BAB 3</div>
            <div style="font-size:1.1rem; font-weight:600; color:#1f2937;">Imlā' Ikhtibārī — Lembar Jawaban Terpisah</div>
        </div>
        <div class="exam-ar">الْإِمْلَاءُ الِاخْتِبَارِيُّ</div>
    </div>
    """,
    unsafe_allow_html=True,
)

left, right = st.columns([2.3, 1], gap="large")

with right:
    st.markdown("#### Panel Lembar")
    level = st.radio("Pilih Mustawa", list(SOAL_EXAM.keys()), label_visibility="collapsed")
    view_mode = st.segmented_control("Tampilan", ["Lembar Penuh", "Satu per Satu"], default="Lembar Penuh")
    strict_rasm = st.toggle("Ketat Rasm (هٰذَا)", value=False)
    send_gs = st.toggle("Kirim Anonim ke Sheets", value=True)
    items = SOAL_EXAM[level]

    filled = sum(1 for i in range(len(items)) if (st.session_state.get(f"ex_{level}_{i}") or "").strip())
    st.progress(filled / len(items), text=f"Terisi: {filled}/{len(items)} butir")

    if view_mode == "Satu per Satu":
        idx_focus = st.number_input("Nomor Soal", 1, len(items), 1) - 1
    else:
        idx_focus = 0

with left:
    with st.form(f"exam_form_{level}"):
        answers = []
        indices = [idx_focus] if view_mode == "Satu per Satu" else list(range(len(items)))
        for i in indices:
            exp_txt, rule_txt = items[i]
            st.markdown(
                f"<div class='sheet-card'><div class='q-head'><b>Butir {i+1}</b><span class='q-tag'>{html.escape(rule_txt)}</span></div></div>",
                unsafe_allow_html=True,
            )
            st.markdown("<div class='ar-input'>", unsafe_allow_html=True)
            key = f"ex_{level}_{i}"
            if "Paragraf" in level:
                val = st.text_area(f"Jawaban {i+1}", key=key, height=110, label_visibility="collapsed")
            else:
                val = st.text_input(f"Jawaban {i+1}", key=key, label_visibility="collapsed")
            st.markdown("</div>", unsafe_allow_html=True)
            answers.append((i, exp_txt, rule_txt, val))

        submit = st.form_submit_button("Kunci & Nilai Anonim", use_container_width=True)

    if submit:
        detail, scores = [], []
        cols_m = st.columns(3)
        st.markdown("#### Matriks Hasil")
        for i, exp_txt, rule_txt, val in answers:
            r = round(difflib.SequenceMatcher(None, norm_ar(exp_txt, strict_rasm), norm_ar(val, strict_rasm)).ratio() * 100, 1) if (val or "").strip() else 0.0
            scores.append(r)
            detail.append({"id": i + 1, "skor": r, "jawaban": val})
            st.markdown(
                f"<div class='sheet-card'><div class='q-head'><span><b>#{i+1}</b> · {html.escape(rule_txt)}</span><b>{r}%</b></div>"
                f"<div class='diff-rtl'>{diff_tokens(exp_txt, val, strict_rasm)}</div></div>",
                unsafe_allow_html=True,
            )
        avg = round(sum(scores) / max(len(scores), 1), 1)
        cols_m[0].metric("Rata-rata", f"{avg}%")
        cols_m[1].metric("Status", "LULUS" if avg >= 75 else "ULANGI")
        sub_id = f"IKT-{uuid.uuid4().hex[:8].upper()}"
        cols_m[2].metric("ID Anonim", sub_id)

        url = str(st.secrets.get("APPS_SCRIPT_URL", "")).strip()
        if send_gs and url:
            payload = {
                "tipe_evaluasi": "ikhtibari",
                "Submission_ID": sub_id,
                "Waktu": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Bab": "Bab 3 - Ikhtibari",
                "Mustawa": level,
                "Mode": "Ketat Rasm" if strict_rasm else "Standar",
                "Rata-rata (%)": avg,
                "detail": detail,
            }
            tok = str(st.secrets.get("GSHEET_TOKEN", "")).strip()
            if tok:
                payload["token"] = tok
            try:
                requests.post(url, json=payload, timeout=12)
                st.toast("Terkirim ke sheet anonim.")
            except Exception as e:
                st.warning(f"Gagal kirim: {e}")
