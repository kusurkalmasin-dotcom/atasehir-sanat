import pandas as pd
import streamlit as st
import pydeck as pdk
from pathlib import Path
import re

st.set_page_config(page_title="Ataşehir Sanat Rehberi", page_icon="🎭", layout="wide")

CSV_NAME = "atasehir_kurslar_places_ig_v4.csv"

@st.cache_data
def load_data():
    if not Path(CSV_NAME).exists():
        st.error(f"{CSV_NAME} dosyası klasörde yok.")
        st.stop()
    df = pd.read_csv(CSV_NAME, encoding="utf-8-sig")
    # kolonları standartla
    for c in ["kur_adi","kategori","mahalle","adres","telefon","instagram","web","yorum_notlar"]:
        if c in df.columns:
            df[c] = df[c].fillna("").astype(str)

    # lat/lng isimlerini düzenle
    if "konum_lat" in df.columns: df.rename(columns={"konum_lat":"lat"}, inplace=True)
    if "konum_lng" in df.columns: df.rename(columns={"konum_lng":"lng"}, inplace=True)

    # IG var/yok + handle
    df["has_ig"] = df["instagram"].str.len() > 0
    def ig_handle(u):
        m = re.search(r"instagram\.com/([^/?#]+)", u or "", re.I)
        return m.group(1) if m else ""
    df["ig_handle"] = df["instagram"].map(ig_handle)
    df["kategori"] = df["kategori"].replace({"": "diğer"})
    # kısa adres
    df["kisa_adres"] = df["adres"].str.split(",").str[0].fillna("")
    # tel link
    df["tel_link"] = df["telefon"].apply(lambda x: f"tel:{x}" if x else "")
    return df

df = load_data()

# ---------- SIDEBAR ----------
with st.sidebar:
    st.markdown("## Filtreler")
    q = st.text_input("Ara (isim/adres)", "")
    only_ig = st.toggle("Sadece Instagram'ı olanlar", value=False)
    cat_opts = ["tümü"] + sorted([c for c in df["kategori"].unique() if c])
    cat = st.selectbox("Kategori", cat_opts, index=0)
    mah_opts = ["tümü"] + sorted([m for m in df["mahalle"].unique() if m])
    mah = st.selectbox("Mahalle", mah_opts, index=0)
    sort_by = st.selectbox("Sırala", ["IG var > ada göre", "Ada göre", "Mahalle"])

# ---------- FİLTRE ----------
f = df.copy()
if q:
    ql = q.lower()
    f = f[f["kur_adi"].str.lower().str.contains(ql) | f["adres"].str.lower().str.contains(ql)]
if only_ig:
    f = f[f["has_ig"]]
if cat != "tümü":
    f = f[f["kategori"].str.lower() == cat.lower()]
if mah != "tümü":
    f = f[f["mahalle"].str.lower() == mah.lower()]

if sort_by == "IG var > ada göre":
    f = f.sort_values(["has_ig","kur_adi"], ascending=[False, True])
elif sort_by == "Ada göre":
    f = f.sort_values("kur_adi")
else:
    f = f.sort_values(["mahalle","kur_adi"])

# ---------- ÜST İSTATİSTİK ----------
c1, c2, c3 = st.columns(3)
c1.metric("Toplam", len(df))
c2.metric("Instagram'ı olan", int(df["has_ig"].sum()))
c3.metric("Filtreli sonuç", len(f))

# ---------- HARİTA ----------
st.subheader("Harita")
if {"lat","lng"}.issubset(f.columns) and len(f) > 0:
    view = pdk.ViewState(latitude=float(f["lat"].mean()), longitude=float(f["lng"].mean()), zoom=12)
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=f[["lat","lng","kur_adi","kategori","mahalle"]],
        get_position='[lng, lat]',
        get_radius=60,
        pickable=True,
    )
    deck = pdk.Deck(layers=[layer], initial_view_state=view,
                    tooltip={"text": "{kur_adi}\n{kategori} • {mahalle}"})
    st.pydeck_chart(deck)
else:
    st.info("Koordinatlar yoksa harita gizlenir.")

# ---------- LİSTE ----------
st.subheader("Liste")
for _, r in f.iterrows():
    st.markdown(f"### {r.get('kur_adi','(isim yok)')}")
    col1, col2, col3 = st.columns([3,3,2])
    col1.write(f"**Kategori:** {r['kategori']}  \n**Mahalle:** {r['mahalle']}")
    col1.write(f"**Adres:** {r['kisa_adres']}  \n**Telefon:** {r['telefon']}")
    links = []
    if r["instagram"]: links.append(f"[Instagram]({r['instagram']})")
    if r["web"]:       links.append(f"[Web]({r['web']})")
    if pd.notna(r.get("lat")) and pd.notna(r.get("lng")):
        links.append(f"[Harita](https://www.google.com/maps?q={r['lat']},{r['lng']})")
    if r["tel_link"]:  links.append(f"[Ara]({r['tel_link']})")
    col2.markdown(" • ".join(links) if links else "_bağlantı yok_")
    col3.write(r["yorum_notlar"])
    st.divider()
