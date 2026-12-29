"""🗞️ News Compliance — fil d'actualité conformité : live, événements, analyse d'impact."""
from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from cwp.services import news

# Source -> (recherche Google Actualités, langue)
SOURCES = {
    "ACPR": ("site:acpr.banque-france.fr", "fr"),
    "AMF": ("site:amf-france.org", "fr"),
    "TRACFIN": ("TRACFIN blanchiment", "fr"),
    "AMLA (UE)": ("AMLA anti-money laundering authority", "en"),
    "EBA": ("site:eba.europa.eu money laundering OR compliance", "en"),
    "GAFI / FATF": ("FATF OR GAFI", "en"),
    "OFAC": ("OFAC sanctions", "en"),
    "Reuters Compliance": ("site:reuters.com money laundering OR sanctions OR compliance", "en"),
    "FT": ("site:ft.com money laundering OR sanctions", "en"),
    "BBC": ("site:bbc.com money laundering OR sanctions OR fraud", "en"),
    "Haïti (FR)": ("Haïti (sanctions OR blanchiment OR corruption OR ULCC OR UCREF OR BRH)", "fr"),
    "Haiti (EN)": ("Haiti (sanctions OR laundering OR corruption OR gangs OR OFAC)", "en"),
    "Caraïbes (FR)": ("(Caraïbes OR \"République dominicaine\" OR Jamaïque) (blanchiment OR corruption OR sanctions)", "fr"),
    "Caribbean (EN)": ("(Caribbean OR CFATF) (laundering OR corruption OR sanctions OR compliance)", "en"),
    "Amérique latine (FR)": ("\"Amérique latine\" (blanchiment OR corruption OR sanctions OR narcotrafic)", "fr"),
    "Latin America (EN)": ("(\"Latin America\" OR GAFILAT) (laundering OR corruption OR sanctions OR compliance)", "en"),
}
ZONES = {
    "Haïti": ("Haïti (FR)", "Haiti (EN)"),
    "Caraïbes": ("Caraïbes (FR)", "Caribbean (EN)"),
    "Amérique latine": ("Amérique latine (FR)", "Latin America (EN)"),
}
DEFAUT = [s for z in ZONES.values() for s in z] + ["ACPR", "AMF", "TRACFIN", "AMLA (UE)", "GAFI / FATF", "OFAC", "Reuters Compliance"]

# Catégorie d'impact -> (mots repérés dans le titre, couleur, action à envisager)
IMPACTS = {
    "Sanctions & embargos": (r"sanction[s]? (on|against|contre)|ofac|embargo|asset freeze|gel des avoirs|designat",
                             "#ff4d6d", "Relancer le criblage et vérifier les expositions pays / contreparties."),
    "Amendes & contrôles": (r"amende|fine[sd]?\b|penalt|blâme|commission des sanctions|settlement",
                            "#f5c542", "Comparer le manquement relevé avec son propre dispositif de contrôle."),
    "Réglementation": (r"règlement|regulation|directive|guideline|orientation|consultation|décret|arrêté|amlr|standard",
                       "#a855f7", "Qualifier l'applicabilité, la date d'effet et les procédures à mettre à jour."),
    "LCB-FT & fraude": (r"blanchiment|laundering|terroris|fraud|corruption|tracfin",
                        "#00d4ff", "Revoir les typologies et les scénarios de surveillance concernés."),
}
AUTRE = ("Information générale", "#52708a", "Lecture de veille, sans action immédiate identifiée.")
EVENEMENTS = (r"consultation|entr(e|ée) en vigueur|enters? into force|deadline|échéance|plénière|plenary|"
              r"conférence|conference|publie|publishes|adopte|adopts")


def classer(titre: str) -> tuple[str, str, str]:
    for nom, (motif, couleur, action) in IMPACTS.items():
        if re.search(motif, titre, re.I):
            return nom, couleur, action
    return AUTRE


@st.cache_data(ttl=900, show_spinner=False)
def charger(sources: tuple[str, ...], jours: int) -> tuple[list[dict], str]:
    items, seen = [], set()
    for s in sources:
        q, lang = SOURCES[s]
        items += news.parse_feed(news.gnews(f"{q} when:{jours}d", lang), s, lang, 15, seen)
    limite = (datetime.now() - timedelta(days=jours + 1)).timestamp()
    items = [i for i in items if i["ts"] == 0 or i["ts"] >= limite]
    maj = datetime.now(timezone.utc).strftime("%H:%M UTC")
    return sorted(items, key=lambda x: x["ts"], reverse=True), maj


def carte(it: dict) -> None:
    nom, couleur, _ = classer(it["title"])
    date = datetime.fromtimestamp(it["ts"]).strftime("%d/%m %H:%M") if it["ts"] else "—"
    st.markdown(
        f"<div class='card' style='border-left:3px solid {couleur}'>"
        f"<b><a href='{html.escape(it['link'])}' target='_blank'>{html.escape(it['title'])}</a></b><br>"
        f"<span class='meta'>📰 {html.escape(it['theme'])} · {date} · "
        f"<span style='color:{couleur}'>{nom}</span></span></div>", unsafe_allow_html=True)


def render_news_compliance() -> None:
    st.markdown("# 🗞️ News Compliance")
    live, evts, impact = st.tabs(["📡 Live news feed", "📅 Événements", "📊 Analyse d'impact"])

    with live:
        st.markdown("#### 📡 Actualités conformité en direct")
        c1, c2, c3 = st.columns([1, 4, 1])
        if c1.button("🔄 Actualiser", key="nc_refresh"):
            charger.clear()
        sources = c2.multiselect("Sources", list(SOURCES), default=DEFAUT, key="nc_sources")
        jours = c3.selectbox("Période", [1, 7, 30, 90], index=1, format_func=lambda j: f"{j} j", key="nc_jours")
        zone = st.radio("Zone", ["Toutes", *ZONES], horizontal=True, key="nc_zone",
                        help="Une zone interroge ses propres flux, quelles que soient les sources cochées.")
        if zone != "Toutes":
            sources = ZONES[zone]
        with st.spinner("Chargement des actualités…"):
            items, maj = charger(tuple(sources), jours)
        filtre = st.text_input("🔍 Filtrer les titres", placeholder="ex : AMLA, OFAC, crypto, Haïti…", key="nc_q")
        vus = [i for i in items if filtre.lower() in i["title"].lower()]
        st.caption(f"📊 {len(vus)} article(s) · Mis à jour : {maj}")
        if not vus:
            st.info("Aucun article : élargissez la période, ajoutez des sources ou modifiez le filtre.")
        for it in vus[:60]:
            carte(it)

    with evts:
        st.caption("Titres du fil qui annoncent une publication, une consultation, une échéance ou une réunion. "
                   "Pour les dates officielles, voir la page Calendrier réglementaire.")
        liste = [i for i in items if re.search(EVENEMENTS, i["title"], re.I)]
        if not liste:
            st.info("Aucun événement repéré sur la période.")
        for it in liste[:40]:
            carte(it)

    with impact:
        if not items:
            st.info("Pas de données à analyser.")
            return
        df = pd.DataFrame([{"Catégorie": classer(i["title"])[0], "Source": i["theme"]} for i in items])
        st.bar_chart(df["Catégorie"].value_counts())
        actions = {nom: v[2] for nom, v in IMPACTS.items()} | {AUTRE[0]: AUTRE[2]}
        for nom, n in df["Catégorie"].value_counts().items():
            st.markdown(f"**{nom}** ({n}) — {actions[nom]}")
        st.caption("Classement automatique par mots-clés du titre : à confirmer en lisant la source.")
