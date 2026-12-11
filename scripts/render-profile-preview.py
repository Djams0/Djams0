#!/usr/bin/env python3
"""Render self-contained GitHub README illustrations from refreshed public data.

Run from the repository root: python3 scripts/render-profile-preview.py
Run scripts/update-github-activity.py first to fetch fresh counts.
"""
from __future__ import annotations

import json
import math
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/profile-snapshot.json").read_text(encoding="utf-8"))
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)

INK = "#080c16"
PANEL = "#111827"
LINE = "#263447"
WHITE = "#eef3ff"
DIM = "#93a9c5"
CYAN = "#7ce4d4"
VIOLET = "#aeabff"
ORANGE = "#ffab77"
YELLOW = "#f4d18c"


def header(w: int, h: int, title: str, desc: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
<defs>
 <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#1c2a3d" stroke-width=".7"/></pattern>
 <pattern id="dots" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#5a7899" opacity=".4"/></pattern>
 <linearGradient id="rise" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#ffab77" stop-opacity=".08"/><stop offset="1" stop-color="#ffab77" stop-opacity=".5"/></linearGradient>
</defs>
<style>
 text{{font-family:ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',monospace}}
 .orbit{{transform-origin:center;animation:pulse 5s ease-in-out infinite}}
 .dash{{stroke-dasharray:6 9;animation:travel 5s linear infinite}}
 .spark{{animation:spark 3.8s ease-in-out infinite}}
 @keyframes pulse{{50%{{opacity:.4;transform:scale(1.025)}}}}
 @keyframes travel{{to{{stroke-dashoffset:-75}}}}
 @keyframes spark{{50%{{opacity:.15}}}}
 @media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{w}" height="{h}" rx="28" fill="{INK}"/><rect width="{w}" height="{h}" rx="28" fill="url(#grid)" opacity=".38"/>
'''


def txt(x: int, y: int, s: str, size: int = 18, color: str = WHITE, weight: int = 400, anchor: str = "start", extra: str = "") -> str:
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}" {extra}>{escape(s)}</text>'


def rect(x: int, y: int, w: int, h: int, fill: str = PANEL, stroke: str = LINE, radius: int = 16) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'


def line(x1: int, y1: int, x2: int, y2: int, color: str = LINE, width: int = 2, extra: str = "") -> str:
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" stroke-width="{width}" fill="none" {extra}/>'


def close(parts: list[str], name: str) -> None:
    (OUT / name).write_text("\n".join(parts + ["</svg>"]) + "\n", encoding="utf-8")


def activity_chart(x0: int, x1: int, top: int, bottom: int, mobile: bool = False) -> list[str]:
    """Monthly PR columns and a commit curve on the same numeric axis."""
    commits = DATA["public_commits_by_month"]
    prs = DATA["public_prs_created_by_month"]
    if len(commits) != 12 or len(prs) != 12:
        raise ValueError("Activity data needs twelve monthly values for each series")
    vals = [v for series in (commits, prs) for v in series if v is not None]
    if not vals or any(not isinstance(v, int) or v < 0 for v in vals):
        raise ValueError("Invalid activity data")
    raw_max = max(1, *vals)
    magnitude = 10 ** max(0, math.floor(math.log10(raw_max)) - 1)
    tick = math.ceil(raw_max / (4 * magnitude)) * magnitude
    ceiling = 4 * tick
    xs = [x0 + (x1 - x0) * i / 11 for i in range(12)]
    y = lambda n: bottom - (n / ceiling) * (bottom - top)
    out = []
    for level in range(0, ceiling + 1, tick):
        yy = round(y(level), 1)
        out.extend([line(x0, yy, x1, yy, LINE, 1), txt(x0 - 10, round(yy + 4), str(level), 11, DIM, anchor="end")])
    labels = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
    for i, label in enumerate(labels):
        color = WHITE if i == date.fromisoformat(DATA["as_of_utc"]).month - 1 else DIM
        out.append(txt(round(xs[i]), bottom + (25 if mobile else 31), label, 12, color, 700, "middle"))

    bar_width = 16 if mobile else 23
    for i, v in enumerate(prs):
        if v:
            height = bottom - y(v)
            out.append(f'<rect x="{xs[i]-bar_width/2:.1f}" y="{y(v):.1f}" width="{bar_width}" height="{height:.1f}" rx="4" fill="{ORANGE}" fill-opacity=".32" stroke="{ORANGE}" stroke-width="2"><title>{labels[i]} {DATA["year"]} · PR : {v}</title></rect>')
    current_pr = max(i for i, v in enumerate(prs) if v is not None)
    out.append(txt(round(xs[current_pr] + bar_width/2 + 5), round(y(prs[current_pr]) - 7 if prs[current_pr] else y(0) - 10), str(prs[current_pr]), 12 if mobile else 15, ORANGE, 700))

    points = [(xs[i], y(v)) for i, v in enumerate(commits) if v is not None]
    if points:
        # Horizontal control handles keep each curve segment within its endpoints.
        d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            dx = (xb - xa) / 3
            d += f"C{xa+dx:.1f} {ya:.1f} {xb-dx:.1f} {yb:.1f} {xb:.1f} {yb:.1f}"
        out.append(f'<path d="{d}" fill="none" stroke="{CYAN}" stroke-width="{3 if mobile else 3.5}" stroke-linecap="round" stroke-linejoin="round"/>')
        for i, v in enumerate(commits):
            if v is not None:
                out.append(f'<circle cx="{xs[i]:.1f}" cy="{y(v):.1f}" r="{3.5 if mobile else 4}" fill="{INK}" stroke="{CYAN}" stroke-width="2"><title>{labels[i]} {DATA["year"]} · Commits : {v}</title></circle>')
        current = max(i for i, v in enumerate(commits) if v is not None)
        out.append(txt(round(xs[current] - 8), round(y(commits[current]) - 13), str(commits[current]), 12 if mobile else 15, CYAN, 700, "end"))
    return out


def dashboard() -> None:
    year = DATA["year"]
    today = date.fromisoformat(DATA["as_of_utc"])
    commits = sum(v or 0 for v in DATA["public_commits_by_month"])
    prs = sum(v or 0 for v in DATA["public_prs_created_by_month"])
    parts = [header(1200, 780, "Djams0, activité GitHub et direction professionnelle", f"Données publiques au {today:%d/%m/%Y} : {DATA['public_repositories_owned']} dépôts, {DATA['public_prs_authored']} PR créées, {DATA['public_prs_authored_merged']} fusionnées. Activité {year} : {commits} commits indexés en courbe et {prs} PR publiques créées en colonnes. Schéma de compétences conceptuel.")]
    parts += [rect(0, 0, 1200, 130, "#0c1220", "#0c1220", 28),
              '<path d="M25 0Q150 160 290 0M985 0Q1100 160 1190 0" fill="none" stroke="#59618c" opacity=".22" stroke-width="2"/>',
              '<circle cx="1117" cy="73" r="42" fill="none" stroke="#ffab77" stroke-opacity=".25" stroke-width="2"/>',
              '<circle cx="1117" cy="73" r="30" fill="none" stroke="#7ce4d4" stroke-opacity=".5" stroke-width="2"/>',
              txt(38, 39, "DJAMS0  /  THE CODE × CARE ARC", 17, CYAN, 700),
              txt(38, 84, "DES IDÉES AUX SYSTÈMES UTILES.", 34, WHITE, 700),
              txt(38, 111, "Développement · Data · UX · regard du terrain", 15, DIM),
              txt(1078, 118, f"{year} / PARIS", 13, ORANGE, 700, "end")]
    metrics = [
        (str(DATA["public_repositories_owned"]), "DÉPÔTS PUBLICS", "compte Djams0", CYAN),
        (str(DATA["public_prs_authored"]), "PR PUBLIQUES", "créées par Djams0", VIOLET),
        (str(DATA["public_prs_authored_merged"]), "PR FUSIONNÉES", "parmi les PR publiques", ORANGE),
        ("04", "PROJETS À EXPLORER", "sélection ci-dessous", YELLOW),
    ]
    for i, (n, label, sub, color) in enumerate(metrics):
        x = 26 + i * 294
        parts += [rect(x, 148, 278, 147), rect(x, 148, 4, 147, color, color, 2),
                  txt(x + 19, 181, label, 15, DIM, 700), txt(x + 19, 246, n, 58, color, 700),
                  txt(x + 20, 275, sub, 13, DIM)]
    parts += [rect(26, 313, 759, 395), rect(799, 313, 375, 395),
              txt(47, 349, f"ACTIVITÉ GITHUB / COMMITS + PR · {year}", 18, WHITE, 700),
              txt(47, 373, f"{commits} commits publics indexés   ·   {prs} PR publiques créées", 14, DIM),
              line(51, 398, 77, 398, CYAN, 3), txt(86, 403, "COMMITS", 12, CYAN, 700),
              rect(193, 391, 17, 12, ORANGE, ORANGE, 3), txt(225, 403, "PR", 12, ORANGE, 700),
              txt(47, 672, f"MOIS EN COURS PARTIEL AU {today:%d.%m.%Y} UTC", 12, ORANGE),
              txt(819, 348, "CAPACITÉS CONNECTÉES", 17, WHITE, 700),
              txt(819, 372, "CARTE D'INTENTION · PAS D'INTÉGRATION", 11, DIM)]
    parts += activity_chart(96, 735, 425, 606)
    # Original comic/web motif: lines connect skills as an editorial metaphor.
    parts += ['<path d="M875 455Q978 392 1093 455M877 549Q978 604 1092 549" fill="none" stroke="#7ce4d4" stroke-opacity=".18" stroke-width="2"/>',
              '<path class="dash" d="M976 413L866 484L976 574L1104 485Z" fill="none" stroke="#aeabff" stroke-width="2" opacity=".75"/>',
              '<circle class="orbit" cx="976" cy="490" r="60" fill="#aeabff" opacity=".08"/>',
              '<circle cx="976" cy="490" r="47" fill="#141c30" stroke="#aeabff" stroke-width="2"/>',
              txt(976, 488, "CODE ×", 15, WHITE, 700, "middle"), txt(976, 508, "CARE", 17, CYAN, 700, "middle"),
              txt(847, 431, "DEV", 17, CYAN, 700), txt(1088, 431, "DATA", 17, VIOLET, 700, "end"),
              txt(847, 591, "UX/UI", 17, ORANGE, 700), txt(1110, 591, "OFFICINE", 17, YELLOW, 700, "end"),
              txt(819, 678, "OBJECTIF → LOGICIELS DE SANTÉ", 15, CYAN, 700),
              line(0, 728, 1200, 728),
              txt(28, 756, "SOURCE : GITHUB API · COMMITS SUR BRANCHES PAR DÉFAUT · PR PUBLIQUES", 11, DIM),
              txt(1170, 756, DATA["as_of_utc"] + " UTC", 12, CYAN, 700, "end")]
    close(parts, "dashboard-djams0.svg")


def dashboard_mobile() -> None:
    year = DATA["year"]
    today = date.fromisoformat(DATA["as_of_utc"])
    commits = sum(v or 0 for v in DATA["public_commits_by_month"])
    prs = sum(v or 0 for v in DATA["public_prs_created_by_month"])
    parts = [header(600, 955, "Activité GitHub de Djams0, version mobile", f"Au {today:%d/%m/%Y} : {DATA['public_repositories_owned']} dépôts publics, {DATA['public_prs_authored']} PR créées, {DATA['public_prs_authored_merged']} fusionnées. Graphique {year} : {commits} commits publics indexés en courbe et {prs} PR en colonnes.")]
    parts += [txt(27, 38, "DJAMS0 / CODE × CARE", 17, CYAN, 700),
              txt(27, 83, "DES SYSTÈMES UTILES.", 28, WHITE, 700),
              txt(27, 110, "DEV · DATA · UX · OFFICINE", 16, DIM)]
    metrics = [(str(DATA["public_repositories_owned"]), "DÉPÔTS PUBLICS", CYAN),
               (str(DATA["public_prs_authored"]), "PR PUBLIQUES", VIOLET),
               (str(DATA["public_prs_authored_merged"]), "PR FUSIONNÉES", ORANGE),
               ("04", "PROJETS PHARES", YELLOW)]
    for i, (n, label, color) in enumerate(metrics):
        x = 22 + (i % 2) * 284
        y = 138 + (i // 2) * 133
        parts += [rect(x, y, 270, 120), txt(x+16, y+34, label, 15, DIM, 700),
                  txt(x+16, y+94, n, 51, color, 700)]
    parts += [rect(22, 415, 556, 352), txt(40, 453, f"ACTIVITÉ GITHUB · {year}", 19, WHITE, 700),
              txt(40, 478, f"{commits} commits indexés · {prs} PR publiques", 13, DIM),
              line(42, 505, 64, 505, CYAN, 3), txt(72, 510, "COMMITS", 12, CYAN, 700),
              rect(189, 499, 17, 12, ORANGE, ORANGE, 3), txt(218, 510, "PR", 12, ORANGE, 700)]
    parts += activity_chart(78, 538, 535, 690, mobile=True)
    parts += [txt(41, 749, f"MOIS PARTIEL AU {today:%d.%m.%Y} UTC", 12, ORANGE),
              rect(22, 784, 556, 115), txt(43, 819, "CAP PROFESSIONNEL", 17, CYAN, 700),
              txt(43, 851, "Code + expérience en officine", 17, WHITE),
              txt(43, 877, "→ logiciels utiles à la santé", 16, VIOLET),
              txt(25, 930, f"GITHUB PUBLIC · MÀJ {today.isoformat()} UTC", 12, DIM)]
    close(parts, "dashboard-djams0-mobile.svg")


def ecosystem() -> None:
    parts = [header(1200, 1040, "Les projets et compétences de Djams0", "Carte conceptuelle : la maquette de location de voiture, le projet collectif ObRail Europe dirigé par Djamil, le dashboard médical, la formation informatique et une expérience en pharmacie sont indépendants. Ils nourrissent un objectif professionnel de logiciels de santé, sans intégration technique existante.")]
    parts += [txt(40, 54, "PROJETS / CONSTELLATION", 30, WHITE, 700),
              txt(40, 82, "Projets indépendants · compétences qui se rejoignent · impact documenté", 16, DIM),
              '<circle cx="600" cy="401" r="214" fill="none" stroke="#263447" stroke-width="2"/>',
              '<circle cx="600" cy="401" r="150" fill="none" stroke="#263447" stroke-width="2" stroke-dasharray="3 14"/>',
              '<path class="dash" d="M362 260L524 355M838 260L676 355M362 562L524 446M838 562L676 446" fill="none" stroke="#5d7190" stroke-width="2"/>',
              '<circle class="orbit" cx="600" cy="400" r="125" fill="#aeabff" opacity=".09"/>',
              '<circle cx="600" cy="400" r="105" fill="#111c2c" stroke="#aeabff" stroke-width="2"/>',
              txt(600, 375, "DJAMS0", 34, WHITE, 700, "middle"),
              txt(600, 408, "CODE × CARE", 20, CYAN, 700, "middle"),
              txt(600, 443, "projet professionnel", 14, DIM, 400, "middle")]
    cards = [
        (36, 140, ORANGE, "01 / LOKASYON PÉYI", "MOBILITÉ · UX · PRODUIT", ["Maquette C2C fonctionnelle", "Parcours client / propriétaire", "Produit distinct, en chantier"], "AUTO"),
        (826, 140, VIOLET, "02 / OBRAIL EUROPE", "COORDINATION · ML · DATA", ["Chef de groupe · équipe de cinq", "Pipeline ETL → ML → API → front", "208 commits sur main attribués"], "LEAD"),
        (36, 485, CYAN, "03 / DASHAALIA", "DATA · CONTEXTE MÉDICAL", ["Projet d'équipe", "Dashboard Streamlit + Plotly", "Indicateurs d'interprétariat"], "DATA"),
        (826, 485, YELLOW, "04 / FORMATION INFO", "PÉDAGOGIE · TRANSMISSION", ["Parcours guidé de 18 semaines", "Exercices et corrigés", "Apprendre depuis les bases"], "LEARN"),
    ]
    for x,y,color,title,subtitle,body,tag in cards:
        parts += [rect(x,y,338,228), rect(x,y,5,228,color,color,3),
                  txt(x+22,y+40,title,18,color,700), txt(x+22,y+71,subtitle,12,DIM,700),
                  line(x+22,y+89,x+316,y+89,LINE,1),
                  *[txt(x+22,y+122+j*28,b,15,WHITE) for j,b in enumerate(body)],
                  txt(x+314,y+208,tag,13,color,700,"end")]
    parts += ['<path class="dash" d="M600 507V741" fill="none" stroke="#5d7190" stroke-width="2"/>',
              rect(380, 748, 440, 216), rect(380, 748, 5, 216, YELLOW, YELLOW, 3),
              txt(402, 786, "05 / EXPÉRIENCE OFFICINE", 18, YELLOW, 700),
              txt(402, 813, "TERRAIN · PROBLÈME RÉEL", 12, DIM, 700),
              line(402, 830, 799, 830, LINE, 1),
              txt(402, 858, "Incidents de connexion observés", 15),
              txt(402, 888, "Fiche de bonnes pratiques", 15),
              txt(402, 918, "Projet tutoré en pharmacie", 15),
              line(0, 991, 1200, 991),
              txt(39, 1019, "LIENS = TRANSFERT DE COMPÉTENCES · PRODUITS INDÉPENDANTS", 12, DIM)]
    close(parts,"ecosysteme-djams0.svg")


def ecosystem_mobile() -> None:
    parts = [header(600, 1460, "Projets de Djams0, version mobile", "Cinq expériences indépendantes : Lokasyon Péyi, ObRail Europe avec rôle de chef de groupe, Dashaalia, Formation informatique et projet tutoré en officine ; elles nourrissent un projet professionnel dans les logiciels de santé.")]
    parts += [txt(25,43,"PROJETS / CONSTELLATION",23,WHITE,700),
              txt(25,73,"CINQ EXPÉRIENCES, UN CAP",16,DIM)]
    cards = [
        (100,ORANGE,"01 / LOKASYON PÉYI",["Maquette C2C fonctionnelle","Parcours client / propriétaire","Mobilité · UX · produit"]),
        (344,VIOLET,"02 / OBRAIL EUROPE",["Chef de groupe · équipe de cinq","Pipeline ETL → ML → API → front","208 commits attribués sur main"]),
        (588,CYAN,"03 / DASHAALIA",["Projet d'équipe","Dashboard Streamlit + Plotly","Data · contexte médical"]),
        (832,YELLOW,"04 / FORMATION INFO",["Parcours guidé de 18 semaines","Exercices et corrigés","Pédagogie · transmission"]),
        (1076,ORANGE,"05 / EXPÉRIENCE OFFICINE",["Incidents de connexion observés","Fiche de bonnes pratiques","Terrain · projet tutoré"]),
    ]
    for y,color,title,body in cards:
        parts += [rect(23,y,554,216),rect(23,y,5,216,color,color,3),
                  txt(43,y+38,title,20,color,700),
                  *[txt(43,y+86+j*32,b,17,WHITE if j<2 else DIM) for j,b in enumerate(body)]]
    parts += [txt(300,1342,"CAP → LOGICIELS DE SANTÉ",21,CYAN,700,"middle"),
              txt(300,1375,"Liens de compétences, projets séparés",16,DIM,400,"middle"),
              txt(26,1418,"CARTE CONCEPTUELLE · PAS D'INTÉGRATION",12,DIM)]
    close(parts,"ecosysteme-djams0-mobile.svg")


def timeline() -> None:
    parts = [header(1200, 460, "Parcours et projets d'études de Djamil", "2024 à 2025 : BTS SIO SLAM ; 2025 à 2026 : B3 Data Science et IA ; 2026 à 2027 : M1 Systèmes d'information et Business Intelligence au Cnam, première année de DEUST préparateur en pharmacie en alternance ; 2027 à 2028 envisagé : M2 et deuxième année de DEUST ; objectif : logiciels de santé et de pharmacie.")]
    parts += [txt(38,49,"PARCOURS / LES PROCHAINS ARCS",28,WHITE,700),
              txt(38,77,"Diplômes obtenus, formations en cours et étapes envisagées",16,DIM),
              '<path class="dash" d="M95 339H1100" stroke="#6e82a1" stroke-width="3" fill="none"/>']
    stages = [
        (37,ORANGE,"2024–2025","BTS SIO SLAM",["Développement", "Diplôme obtenu"],"ACQUIS"),
        (329,VIOLET,"2025–2026","B3 DATA & IA",["EPSI · data science", "Formation achevée"],"ACQUIS"),
        (621,CYAN,"2026–2027","M1 + DEUST 1",["Cnam SI/BI · alternance", "Pharmacie · en cours"],"EN COURS"),
        (913,YELLOW,"2027–2028","M2 + DEUST 2",["Poursuite envisagée", "Sous réserve d'admission"],"PROJETÉ"),
    ]
    for x,color,year,title,lines,status in stages:
        parts += [rect(x,120,250,184),rect(x,120,250,4,color,color,2),
                  txt(x+17,152,year,17,color,700),txt(x+17,190,title,19,WHITE,700),
                  txt(x+17,222,lines[0],14,DIM),txt(x+17,247,lines[1],14,DIM),
                  txt(x+17,282,status,12,color,700),
                  f'<circle cx="{x+125}" cy="339" r="9" fill="{color}"/>']
    parts += [rect(38,377,1124,55,"#171e30","#495879",12),
              txt(56,412,"PROCHAIN CHAPITRE → CONTRIBUER AUX LOGICIELS DE PHARMACIE ET DE SANTÉ",17,CYAN,700)]
    close(parts,"parcours-djams0.svg")


def timeline_mobile() -> None:
    parts = [header(600, 1010, "Parcours et projet d'études de Djamil, version mobile", "BTS SIO SLAM acquis 2025, B3 Data et IA achevée 2026, M1 SI/BI et DEUST 1 en cours 2026 à 2027, M2 et DEUST 2 envisagés 2027 à 2028.")]
    parts += [txt(25,43,"PARCOURS / PROCHAINS ARCS",23,WHITE,700),
              '<path class="dash" d="M51 83V877" fill="none" stroke="#6e82a1" stroke-width="3"/>']
    stages = [
        (88,ORANGE,"2024–2025 / ACQUIS","BTS SIO SLAM","Développement · diplôme obtenu"),
        (282,VIOLET,"2025–2026 / ACQUIS","B3 DATA & IA","EPSI · formation achevée"),
        (476,CYAN,"2026–2027 / EN COURS","M1 + DEUST 1","Cnam SI/BI · pharmacie en alternance"),
        (670,YELLOW,"2027–2028 / ENVISAGÉ","M2 + DEUST 2","Poursuite sous réserve d'admission"),
    ]
    for y,color,label,title,desc in stages:
        parts += [f'<circle cx="51" cy="{y+78}" r="9" fill="{color}"/>',
                  rect(82,y,492,164),rect(82,y,5,164,color,color,2),
                  txt(101,y+35,label,16,color,700),txt(101,y+79,title,21,WHITE,700),
                  txt(101,y+116,desc,15,DIM)]
    parts += [txt(27,943,"CAP → LOGICIELS DE PHARMACIE",19,CYAN,700),
              txt(27,973,"ET DE SANTÉ",19,CYAN,700)]
    close(parts,"parcours-djams0-mobile.svg")


if __name__ == "__main__":
    dashboard()
    dashboard_mobile()
    ecosystem()
    ecosystem_mobile()
    timeline()
    timeline_mobile()
    print("Rendered 6 SVG images from data/profile-snapshot.json")
