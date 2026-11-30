"""Partir en appart! v2 : application Streamlit (phase P1, univers figé).

Univers figé le 28 octobre 2026 : « la porte de frigo » (voir la charte
files/charte-univers-frigo.md du dossier du projet et la maquette v7).
Inscription avec mot de passe, connexion, accueil en porte de frigo,
sections S1 à S7 fonctionnelles, progression sauvegardée. La S3
est un catalogue à menus déroulants (un niveau par élément, prix
affichés) entre le plancher de 1 800 $ et le plafond de 2 750 $ (part de
l'élève). Les calculs des S4, S5 et S6 sont faits par
l'application, avec une boucle en 3 temps : l'élève prédit,
l'application calcule et décompose, l'élève explique l'écart.
La session survit au rafraîchissement de la page grâce à un jeton
dans un cookie du navigateur, révoqué à la déconnexion et à la
réinitialisation du mot de passe.
La couche de données vit dans donnees.py (magasin mémoire ou Supabase REST).
"""
import base64
import datetime
import html
import os

import streamlit as st

import donnees

try:
    from fond_data import FOND_CUISINE_JPG_B64
except Exception:
    FOND_CUISINE_JPG_B64 = ""

try:
    from logo_data import LOGO_CLE_PNG_B64
except Exception:
    LOGO_CLE_PNG_B64 = ""


def _icone_page():
    if not LOGO_CLE_PNG_B64:
        return None
    try:
        import io

        from PIL import Image

        return Image.open(io.BytesIO(base64.b64decode(LOGO_CLE_PNG_B64)))
    except Exception:
        return None

try:
    import extra_streamlit_components as stx
except Exception:
    stx = None

# Garde-fou de déploiement : si le processus en ligne garde en mémoire une
# ancienne version du module donnees (rechargement partiel de Streamlit
# Cloud), on force son rechargement avant d'aller plus loin. Les noms
# vérifiés sont ceux de la refonte simplifiée (27 novembre 2026) :
# un ancien module en mémoire serait détecté et rechargé.
if not hasattr(donnees, "PIECE_COLOC") or not hasattr(donnees, "nouveau_jeton_session") \
        or not hasattr(donnees, "calculer_electricite") \
        or not hasattr(donnees, "CATALOGUE_S3") \
        or not hasattr(donnees, "choix_possibles") \
        or not hasattr(donnees, "budget_mensuel") \
        or not hasattr(donnees, "s6_manquants") \
        or not hasattr(donnees, "carte_imprevu_pour_cas") \
        or not hasattr(donnees, "s3_manquants"):
    import importlib
    importlib.reload(donnees)

st.set_page_config(page_title="Partir en appart!", page_icon=_icone_page(), layout="wide")

# --------------------------------------------------------------------- style
# Univers « la porte de frigo » : mur de cuisine sombre, porte émaillée,
# papiers épinglés. Bebas Neue (structure), Work Sans (interface),
# Caveat (tout ce qui est « écrit à la main » dans l'univers).
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Caveat:wght@600;700&family=Special+Elite&family=Work+Sans:wght@400;500;600;700;800&display=swap');
:root{
  --mur:#1C1F27; --texte:#F5F2EA; --gris:#A7AEC2;
  --jaune:#FFD23F; --jaune-texte:#1C1F27; --encre:#2A2620; --crayon:#D93A2B;
  --vert:#1E9E4A;
}
.stApp{
  background-color:#3A2E22;
  /* La cuisine du soir, partout (choix de Mathieu le 31 oct. 2026 :
     une vraie illustration en fond FIXE, dessinée dans l'univers du
     projet (frigo turquoise, boîtes de déménagement, lumière chaude).
     L'image ne bouge pas quand la page défile : aucun désalignement.
     Un léger voile chaud garde le contenu lisible par-dessus. */
  background-image:
    linear-gradient(180deg,rgba(43,32,20,.16),rgba(43,32,20,.30)),
    url("data:image/jpeg;base64,__FOND_CUISINE__");
  background-size:cover,cover;
  background-position:center center,center center;
  background-repeat:no-repeat,no-repeat;
  background-attachment:fixed,fixed;
  color:var(--texte); font-family:"Work Sans",sans-serif;
}
.block-container{ max-width:1180px; padding-top:1.2rem; }
[data-testid="stHeader"]{ background:transparent; }
h1,h2,h3{ color:var(--texte); }
p, li, label{ color:var(--texte); }
.stCaption, [data-testid="stCaptionContainer"] p{ color:var(--gris) !important; }
/* Écrans d'accès : les formulaires sont posés sur la photo de la
   cuisine, dont les tons varient (armoires foncées, four beige) ;
   les légendes gris pâle y devenaient illisibles. Pastille sombre
   derrière chaque légende de cette zone seulement. */
.st-key-acces_zone [data-testid="stCaptionContainer"] p{
  color:#FFFFFF !important; background:rgba(16,18,26,.82);
  padding:.18rem .55rem; border-radius:6px; display:inline-block;
}

/* Alertes Streamlit (st.error, st.success, st.warning, st.info) :
   leur fond pâle d'origine hérite du texte presque blanc de l'app,
   ce qui donnait du blanc sur blanc (vu dans la console, « Code
   incorrect » illisible, 28 nov. 2026). Fond opaque et texte forcé
   pour chaque type, partout dans l'application. */
[data-testid="stAlert"]{
  background:#2A2620 !important; border:1.5px solid #B9B09A;
  border-radius:10px;
}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] p,
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] li{
  color:#F5F2EA !important;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentError"]){
  background:#FDECEC !important; border-color:#A93226;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentError"])
  [data-testid="stMarkdownContainer"] p,
[data-testid="stAlert"]:has([data-testid="stAlertContentError"])
  [data-testid="stMarkdownContainer"] li{
  color:#7A1F1A !important;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]){
  background:#E7F6EC !important; border-color:#2E7D32;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"])
  [data-testid="stMarkdownContainer"] p,
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"])
  [data-testid="stMarkdownContainer"] li{
  color:#14532D !important;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]){
  background:#FFF4D6 !important; border-color:#B07B1E;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"])
  [data-testid="stMarkdownContainer"] p,
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"])
  [data-testid="stMarkdownContainer"] li{
  color:#6B4A00 !important;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]){
  background:#E8F1FA !important; border-color:#0B5FA5;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"])
  [data-testid="stMarkdownContainer"] p,
[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"])
  [data-testid="stMarkdownContainer"] li{
  color:#123E63 !important;
}

/* Widgets : les formulaires sont des papiers sur le mur */
.stTextInput input{
  background:#FFFFFF !important; color:var(--encre) !important;
  border:2px solid #CFC9B6 !important; border-radius:8px;
  box-shadow:0 6px 14px rgba(0,0,0,.35);
}
[data-baseweb="select"] > div{
  background:#FFFFFF; border:2px solid #CFC9B6; color:var(--encre); border-radius:8px;
  box-shadow:0 6px 14px rgba(0,0,0,.35);
}
[data-baseweb="select"] span{ color:var(--encre) !important; }
.stButton > button{
  border-radius:999px; border:1.5px solid #454B5C; background:#2B2F3A;
  color:var(--texte); font-weight:700; padding:.45rem 1.1rem;
}
.stButton > button:hover{ border-color:var(--jaune); color:var(--jaune); }
.stButton > button[kind="primary"]{
  background:var(--jaune); border-color:var(--jaune); color:var(--jaune-texte);
  box-shadow:0 10px 24px rgba(255,210,63,.25);
}
.stButton > button[kind="primary"]:hover{ color:var(--jaune-texte); opacity:.93; }
.stButton > button:disabled{ opacity:.45; }
.stCheckbox label span, .stRadio label span{ color:var(--texte); }

.block-container{ position:relative; z-index:1; }
.pf-lampe{ text-align:center; height:74px; }
.pf-lampe .fil{ width:3px; height:28px; background:#0E0F13; margin:0 auto; }
.pf-lampe .abat{ width:138px; height:46px; margin:-2px auto 0; background:linear-gradient(180deg,#2E3442,#1A1E28);
  clip-path:polygon(32% 0,68% 0,100% 100%,0 100%); }
.pf-lampe .ampoule{ width:24px; height:24px; border-radius:50%; margin:-14px auto 0;
  background:radial-gradient(circle at 50% 42%,#FFF6D8,#FFD98A 60%,rgba(255,217,138,0));
  box-shadow:0 0 40px 18px rgba(255,224,150,.32); }
/* Les barres de boutons du haut (navigation et choix d'accès) :
   une piste sombre, des pastilles ; l'actif est blanc à texte foncé. */
.st-key-nav_bar [data-testid="stHorizontalBlock"], .st-key-acces_bar [data-testid="stHorizontalBlock"]{
  background:#2B2F3A; border:1.5px solid #454B5C; border-radius:999px; padding:6px; gap:6px; align-items:center; }
.st-key-nav_bar .stButton > button, .st-key-acces_bar .stButton > button{
  width:100%; border:none !important; background:transparent; color:#C9CEDA; border-radius:999px;
  font-family:"Bebas Neue",sans-serif; font-size:17px; letter-spacing:.07em; padding:6px 4px; box-shadow:none; }
.st-key-nav_bar .stButton > button:hover, .st-key-acces_bar .stButton > button:hover{ color:var(--texte); }
.st-key-nav_bar .stButton > button[kind="primary"], .st-key-acces_bar .stButton > button[kind="primary"]{
  background:var(--texte); color:#1C1F27; box-shadow:none; }
.st-key-nav_bar .stButton > button[kind="primary"]:hover, .st-key-acces_bar .stButton > button[kind="primary"]:hover{ color:#1C1F27; opacity:.92; }
.st-key-nav_bar .stButton > button p, .st-key-acces_bar .stButton > button p{
  font-family:inherit; font-size:inherit; letter-spacing:inherit; color:inherit; }
/* Le mur : titre et identité */
.marque{ font-family:"Bebas Neue",sans-serif; font-size:56px; letter-spacing:.03em; line-height:.95; text-shadow:0 4px 0 rgba(0,0,0,.4); }
.marque span{ color:var(--jaune); }
.sous{ color:var(--gris); font-size:14.5px; margin-top:4px; }
.puces{ display:flex; gap:10px; flex-wrap:wrap; margin-top:12px; }
.puce{ background:#2B2F3A; border:1.5px solid #454B5C; border-radius:999px;
  padding:7px 14px; font-size:13.5px; font-weight:600; color:var(--texte); }
.puce b{ color:var(--jaune); }

/* Feuilles de papier (écrans de travail : S1, sections, attentes) */
.carte{ background:#FFFFFF; color:var(--encre); border-radius:4px;
  padding:22px 24px; margin-top:16px; position:relative;
  box-shadow:0 14px 30px rgba(0,0,0,.45); }
.carte h2{ font-family:"Bebas Neue",sans-serif; font-weight:400; font-size:27px;
  letter-spacing:.05em; margin:0; color:var(--encre); }
.carte p, .carte div, .carte li{ color:var(--encre); }
.carte .aide{ color:#4A453C; font-size:13.5px; margin:3px 0 14px; }
.ligne{ display:flex; justify-content:space-between; gap:16px; padding:8px 0;
  border-bottom:1px dashed #C9C2AE; font-size:15px; color:var(--encre); }
.ligne .valeur{ font-weight:700; font-variant-numeric:tabular-nums; text-align:right; }
.ligne.total .valeur{ color:var(--crayon); }
.bloc-accent{ border-left:5px solid var(--jaune); }

/* Le bouton étape, avec le reflet brillant de la maquette */
.action{ margin-top:18px; background:var(--jaune); color:var(--jaune-texte);
  border-radius:14px; padding:18px 24px; position:relative; overflow:hidden;
  box-shadow:0 14px 34px rgba(255,210,63,.22); }
.action::after{ content:""; position:absolute; top:0; bottom:0; width:26%; left:-30%;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.55),transparent);
  animation:pfbrille 3.4s ease-in-out infinite; }
@keyframes pfbrille{ 0%{left:-30%;} 60%,100%{left:110%;} }
.action .quoi{ font-family:"Bebas Neue",sans-serif; font-size:27px; letter-spacing:.04em; }
.action .aide{ font-size:13.5px; font-weight:600; margin-top:2px; }

.pied{ color:#9AA1B1; font-size:12.5px; margin-top:22px; text-align:center; line-height:1.6; }
/* L'étape du bas : UN seul élément jaune, le bouton lui-même, pleine largeur. */
.etape-titre{ font-family:"Bebas Neue",sans-serif; font-size:19px; letter-spacing:.2em; color:var(--jaune); margin-top:22px; }
.etape-aide{ color:var(--gris); font-size:13.5px; margin-top:2px; }
.st-key-etape_bar .stButton > button{
  position:relative; overflow:hidden; width:100%; border:none; border-radius:14px;
  background:var(--jaune); color:var(--jaune-texte);
  font-family:"Bebas Neue",sans-serif; font-size:28px; letter-spacing:.04em;
  padding:15px 24px; box-shadow:0 14px 34px rgba(255,210,63,.22); }
.st-key-etape_bar .stButton > button:hover{ color:var(--jaune-texte); opacity:.94; }
.st-key-etape_bar .stButton > button::after{
  content:""; position:absolute; top:0; bottom:0; width:26%; left:-30%;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.55),transparent);
  animation:pfbrille 3.4s ease-in-out infinite; }
.st-key-etape_bar .stButton > button p{ font-family:inherit; font-size:inherit; letter-spacing:inherit; color:inherit; }

/* ============ LA PORTE DE FRIGO (accueil et bandeau d'accès) ============ */
@keyframes pbalA{from{transform:rotate(-1.6deg);}to{transform:rotate(-0.7deg);}}
@keyframes pbalB{from{transform:rotate(0.1deg);}to{transform:rotate(1.0deg);}}
@keyframes pbalC{from{transform:rotate(-0.5deg);}to{transform:rotate(0.4deg);}}
@keyframes pbalD{from{transform:rotate(0.5deg);}to{transform:rotate(1.3deg);}}
@keyframes pbalE{from{transform:rotate(-2.0deg);}to{transform:rotate(-1.2deg);}}
@keyframes pbalCle{from{transform:rotate(-4deg);}to{transform:rotate(4deg);}}
@keyframes plumiere{0%,70%{transform:translateX(-140%) skewX(-14deg);}92%,100%{transform:translateX(260%) skewX(-14deg);}}
.pf-balA{animation:pbalA 6.2s ease-in-out infinite alternate;transform-origin:50% -8px;}
.pf-balB{animation:pbalB 7.4s ease-in-out infinite alternate;transform-origin:50% -8px;}
.pf-balC{animation:pbalC 5.4s ease-in-out infinite alternate;transform-origin:50% -8px;}
.pf-balD{animation:pbalD 8.1s ease-in-out infinite alternate;transform-origin:50% -8px;}
.pf-balE{animation:pbalE 6.8s ease-in-out infinite alternate;transform-origin:50% -8px;}

.pf-porte{ position:relative; border-radius:28px; overflow:hidden; margin-top:18px;
  background:linear-gradient(158deg,#F6F2E7 0%,#E9E3D2 48%,#D8D1BA 82%,#CFC7AC 100%);
  box-shadow:0 40px 90px rgba(0,0,0,.65), inset 0 2px 0 rgba(255,255,255,.95), inset 0 -5px 12px rgba(0,0,0,.18); }
.pf-porte::after{ content:""; position:absolute; top:0; bottom:0; width:30%; left:0; pointer-events:none; z-index:6;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.18),transparent); animation:plumiere 11s ease-in-out infinite; }
.pf-congelo{ position:relative; padding:18px 28px 16px; border-bottom:3px solid rgba(42,38,32,.25);
  display:flex; gap:26px; align-items:center; box-shadow:0 3px 5px rgba(42,38,32,.18); }
.pf-congelo::after{ content:""; position:absolute; right:16px; top:50%; margin-top:-6px; width:150px; height:12px; border-radius:6px;
  background:linear-gradient(90deg,#C6BFA9,#8F8875 70%); box-shadow:2px 3px 6px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.6); }
.pf-charniere{ position:absolute; right:0; width:9px; height:34px; background:linear-gradient(90deg,#6E6759,#4A453C); z-index:5; border-radius:3px 0 0 3px; }
.pf-ch1{ top:196px; } .pf-ch2{ top:520px; }
.pf-poignee{ position:absolute; right:14px; top:36px; width:11px; height:210px; border-radius:6px; z-index:4;
  background:linear-gradient(90deg,#C6BFA9,#8F8875 70%); box-shadow:2px 3px 6px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.6); }
.pf-plinthe{ height:14px; background:linear-gradient(180deg,#31363F,#22262E); margin-top:36px; border-radius:2px; }
.pf-sol{ perspective:520px; overflow:hidden; }
.pf-reflet{ height:46px; background:linear-gradient(180deg,rgba(233,227,210,.18),transparent); filter:blur(3px); }
.pf-plancher{ height:120px; transform:rotateX(57deg); transform-origin:top center; margin-top:-20px;
  background:repeating-linear-gradient(90deg,rgba(0,0,0,.28) 0 2px,transparent 2px 190px),repeating-linear-gradient(180deg,rgba(0,0,0,.20) 0 2px,transparent 2px 44px),linear-gradient(180deg,#4A3826,#2C2115); border-radius:4px; }
.pf-coloc .cafe{ position:absolute; right:10px; bottom:6px; width:25px; height:25px; border-radius:50%; opacity:.16; border:3px solid #7A4A21; z-index:1; }
.pf-energuide .fleche{ position:absolute; top:-1px; left:30%; transform:translateX(-50%); width:0; height:0;
  border-left:7px solid transparent; border-right:7px solid transparent; border-top:9px solid #191919; }
.pf-polaroid{ position:relative; }
.pf-polaroid::after{ content:""; position:absolute; inset:0; background:linear-gradient(200deg,rgba(255,255,255,.20),transparent 45%); pointer-events:none; }
.pf-lettres{ display:flex; gap:6px; align-items:center; }
.pf-lettre{ font-family:"Bebas Neue",sans-serif; font-size:34px; line-height:1; width:39px; height:43px; border-radius:8px;
  display:flex; align-items:center; justify-content:center; color:#FFFFFF;
  background-image:radial-gradient(circle at 32% 26%,rgba(255,255,255,.55),rgba(255,255,255,0) 46%);
  text-shadow:0 2px 0 rgba(0,0,0,.25); box-shadow:0 5px 9px rgba(42,38,32,.42), inset 0 -4px 0 rgba(0,0,0,.18); }
.pf-l1{background-color:#D93A2B;transform:rotate(-4deg);} .pf-l2{background-color:#2E7CD6;transform:rotate(3deg);}
.pf-l3{background-color:#E3B505;transform:rotate(-2deg);} .pf-l4{background-color:#2FA84F;transform:rotate(4deg);}
.pf-l5{background-color:#FF7A45;transform:rotate(-3deg);} .pf-l6{background-color:#2ED3C6;transform:rotate(2deg);}
.pf-l7{background-color:#B388FF;transform:rotate(-4deg);}
.pf-plaque{ display:inline-block; background:linear-gradient(180deg,#D5CFBC,#AEA88F); color:#4A453C;
  font-family:"Bebas Neue",sans-serif; font-size:13.5px; letter-spacing:.28em; padding:5px 12px 3px; border-radius:4px;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.75), 0 1px 2px rgba(0,0,0,.25); }
.pf-marque{ position:absolute; top:12px; right:24px; font-family:"Bebas Neue",sans-serif;
  font-size:14px; letter-spacing:.34em; color:#5A5344; }
.pf-polaroid{ background:#FFFFFF; padding:7px 7px 5px; border-radius:3px; width:158px; flex:none;
  box-shadow:0 12px 24px rgba(42,38,32,.4); transform:rotate(2.5deg); }
.pf-polaroid .legende{ font-family:"Caveat",cursive; font-size:18px; color:var(--encre); text-align:center; line-height:1.15; margin-top:2px; }
.pf-clezone{ margin-left:auto; text-align:center; flex:none; padding-right:186px; }
.pf-crochet{ width:17px; height:17px; border-radius:50%; margin:0 auto;
  background:radial-gradient(circle at 35% 30%,#F2EDE0,#8F8875 75%); box-shadow:0 2px 4px rgba(0,0,0,.35); }
.pf-cle{ transform-origin:50% 0; animation:pbalCle 5.5s ease-in-out infinite alternate; filter:drop-shadow(2px 3px 3px rgba(0,0,0,.35)); }
.pf-cle-legende{ font-family:"Caveat",cursive; font-size:18px; color:#5A5344; line-height:1.1; margin-top:2px; }

.pf-principale{ position:relative; padding:24px 28px 28px; }
.pf-grille{ display:grid; gap:18px; grid-template-columns:1.05fr 1fr 1fr;
  grid-template-areas:"solde calendrier calendrier" "croquis croquis liste" "coloc epicerie liste" "energuide energuide vide"; }
.pf-papier{ position:relative; border-radius:3px; padding:15px 17px 13px; color:var(--encre);
  box-shadow:0 12px 24px rgba(42,38,32,.35); }
.pf-papier::before{ content:""; position:absolute; inset:0; border-radius:3px; pointer-events:none; opacity:.05; z-index:0;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3CfeColorMatrix type='saturate' values='0'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E"); }
.pf-papier > *{ position:relative; z-index:1; }
.pf-papier, .pf-papier div, .pf-papier span, .pf-papier td, .pf-papier li, .pf-papier p{ color:var(--encre); }
.pf-papier .pf-autocollant, .pf-papier .pf-autocollant div{ color:#FFFFFF; }
.pf-aimant{ position:absolute; top:-8px; left:50%; margin-left:-8px; width:16px; height:16px; border-radius:50%; z-index:3;
  box-shadow:0 2px 4px rgba(0,0,0,.4), inset 0 -2px 3px rgba(0,0,0,.25); }
.pf-arouge{background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.8),rgba(255,255,255,0) 45%),#D93A2B;}
.pf-ajaune{background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.8),rgba(255,255,255,0) 45%),#E3B505;}
.pf-ableu{background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.8),rgba(255,255,255,0) 45%),#2E7CD6;}
.pf-avert{background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.8),rgba(255,255,255,0) 45%),#2FA84F;}
.pf-ruban{ position:absolute; width:74px; height:20px; top:-9px; left:22px; transform:rotate(-5deg); z-index:3;
  background:linear-gradient(180deg,rgba(255,220,130,.88),rgba(245,205,105,.82));
  clip-path:polygon(2% 6%,7% 0,93% 3%,98% 0,100% 45%,97% 94%,92% 100%,8% 97%,3% 100%,0 55%);
  box-shadow:0 2px 4px rgba(0,0,0,.2); }

.pf-solde{ grid-area:solde; background:linear-gradient(180deg,#FFF3A6,#FFE873); }
.pf-solde::after{ content:""; position:absolute; right:0; bottom:0; width:34px; height:34px; border-radius:0 0 3px 0;
  background:linear-gradient(315deg,rgba(230,220,190,0) 47%,rgba(0,0,0,.16) 50%,#FFF8C4 54%,#F2DC72 100%); }
.pf-solde .main{ font-family:"Caveat",cursive; font-size:27px; line-height:1; }
.pf-solde .montant{ font-family:"Bebas Neue",sans-serif; font-size:50px; line-height:1.02; }
.pf-solde .detail{ font-size:13px; margin-top:2px; }
.pf-solde .depart{ font-family:"Special Elite",monospace;
  font-size:12.5px; letter-spacing:.06em; color:#6B6257; }
.pf-solde .detail b{ color:var(--crayon); }

.pf-cal{ grid-area:calendrier; background:#FFFFFF; }


/* La page Mes sections se pose SUR la porte : un panneau
   d'émail acier qui porte la liste, aimants compris. */
div.st-key-porte_sections{position:relative;border-radius:20px;
  padding:26px 26px 12px;margin-top:6px;
  background:
    radial-gradient(600px 200px at 18% -40px,
      rgba(255,255,255,.55), rgba(255,255,255,0) 70%),
    linear-gradient(168deg,#D9E0E6 0%,#B7C1CA 34%,#9DABB6 68%,
      #8795A1 100%);
  box-shadow:inset 0 2px 0 rgba(255,255,255,.65),
    inset 0 -14px 30px rgba(40,55,70,.25),
    0 24px 50px rgba(0,0,0,.55)}
.porte-aimants{display:flex;gap:14px;margin-bottom:10px}
.porte-aimant{width:22px;height:22px;border-radius:50%;
  box-shadow:inset 0 -3px 5px rgba(0,0,0,.35),
    0 3px 6px rgba(0,0,0,.35)}
.porte-aimant.rouge{background:radial-gradient(circle at 35% 30%,#FF8A80,#C00D18)}
.porte-aimant.bleu{background:radial-gradient(circle at 35% 30%,#82B1FF,#0B5FA5)}
.porte-aimant.jaune{background:radial-gradient(circle at 35% 30%,#FFE082,#E3A008)}
.porte-aimant.vert{background:radial-gradient(circle at 35% 30%,#A5D6A7,#2E7D32)}
/* --- Mes sections : la liste de déménagement épinglée --------- */
.liste-entete{background:linear-gradient(178deg,#FBF7EC,#F3EAD3);
  border-radius:8px;padding:18px 20px 14px;color:#26221A;
  box-shadow:0 10px 24px rgba(0,0,0,.45);margin-bottom:16px}
.liste-entete .mention{font-family:'Special Elite',monospace;
  font-size:12px;letter-spacing:.3em;color:#6E5F3D}
.liste-entete h2{font-family:'Bebas Neue',sans-serif;font-size:40px;
  letter-spacing:.04em;margin:2px 0 6px;color:#26221A}
.liste-segs{display:flex;gap:5px;margin:10px 0 8px}
.liste-segs span{flex:1;height:12px;border-radius:6px;
  background:#DAD0B8;border:1px solid #B9A97F}
.liste-segs span.fait{background:#3E8914;border-color:#2F6B0E}
.liste-chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.liste-chip{font-family:'Work Sans',sans-serif;font-weight:700;
  font-size:13px;border-radius:999px;padding:3px 12px}
.liste-chip.faites{background:#DFF0D2;color:#2F6B0E}
.liste-chip.reste{background:#F6E3B8;color:#7A5200}
.liste-prochaine-txt{font-family:'Caveat',cursive;font-size:21px;
  color:#8C2B1B;margin-top:8px}
div.st-key-sec_s1,div.st-key-sec_s2,div.st-key-sec_s3,
div.st-key-sec_s4,div.st-key-sec_s5,div.st-key-sec_s6,
div.st-key-sec_s7{position:relative;border-radius:8px;
  padding:14px 18px 10px;margin-bottom:14px;color:#26221A;
  background:linear-gradient(178deg,#FBF7EC,#F1E8D0);
  box-shadow:0 8px 20px rgba(0,0,0,.4)}
div.st-key-sec_s1{border-left:12px solid #2E6DA4}
div.st-key-sec_s2{border-left:12px solid #C99700}
div.st-key-sec_s3{border-left:12px solid #D96C27}
div.st-key-sec_s4{border-left:12px solid #B03A2E}
div.st-key-sec_s5{border-left:12px solid #3E8914}
div.st-key-sec_s6{border-left:12px solid #5D6D7E}
div.st-key-sec_s7{border-left:12px solid #1B3B8B}
div[class*="st-key-sec_s"] p,div[class*="st-key-sec_s"] li,
div[class*="st-key-sec_s"] label{color:#26221A}
.sec-titre{font-family:'Bebas Neue',sans-serif;font-size:27px;
  letter-spacing:.03em;color:#26221A;line-height:1.05}
.sec-univers{font-family:'Special Elite',monospace;font-size:12px;
  letter-spacing:.18em;color:#6E5F3D;text-transform:uppercase}
.sec-aide{font-family:'Work Sans',sans-serif;font-size:14.5px;
  color:#4A4230;margin-top:3px}
.sec-chips{display:flex;gap:7px;flex-wrap:wrap;margin-top:8px}
.sec-chip{font-family:'Work Sans',sans-serif;font-size:12.5px;
  font-weight:700;border-radius:999px;padding:2px 10px;
  background:#E7DCC0;color:#5C4F30}
.sec-chip.points{background:#26221A;color:#FFD94D}
.sec-chip.retard{background:#F5C6C6;color:#8C1D1D}
.sec-chip.commencee{background:#F6E3B8;color:#7A5200}
.sec-reste{font-family:'Work Sans',sans-serif;font-size:13.5px;
  color:#7A2E1B;margin-top:7px}
div[class*="st-key-sec_s"] button{
  background:#FFFDF5 !important;color:#26221A !important;
  border:2px solid #26221A !important;font-weight:700}
div[class*="st-key-sec_s"] button:hover{
  background:#FFD94D !important;color:#26221A !important}
.sec-tampon{position:absolute;top:12px;right:16px;
  transform:rotate(-7deg);font-family:'Special Elite',monospace;
  font-size:15px;letter-spacing:.12em;padding:3px 10px;
  border:3px solid #2E7D32;color:#2E7D32;border-radius:4px;
  background:rgba(255,255,255,.35)}
.sec-tampon.retard{border-color:#9A5200;color:#9A5200}
.sec-prochaine{position:absolute;top:12px;right:16px;
  transform:rotate(3deg);font-family:'Special Elite',monospace;
  font-size:13px;letter-spacing:.1em;padding:4px 10px;border-radius:999px;
  background:#C00D18;color:#FFF}
.calvie{ display:grid; grid-template-columns:repeat(7,1fr);
  gap:8px; margin-top:10px; }
.calvie-col{ background:#FFFFFF; border:1.5px solid #D8D2C4;
  border-radius:8px; padding:8px 7px; }
.calvie-col.aujourdhui{ border-color:var(--accent);
  box-shadow:0 0 0 2px rgba(229,9,20,.18); }
.calvie-entete{ font-family:"Bebas Neue",sans-serif; font-size:17px;
  letter-spacing:.04em; }
.calvie-plage{ font-size:11px; color:#6B6257; margin-bottom:6px; }
.calvie-j{ border-top:1px dashed #D8D2C4; padding:4px 0 3px;
  position:relative; }
.calvie-num{ font-weight:800; font-size:13px; }
.calvie-ev{ font-size:11px; line-height:1.25; color:#3D3A33; }
.calvie-j.limite .calvie-num,
.calvie-j.limite .calvie-ev{ color:#C00D18; font-weight:800; }
.calvie-j.ici{ background:#FFF3A6; border-radius:4px; }
.calvie-ici{ font-family:"Special Elite",monospace; font-size:10px;
  color:#C00D18; letter-spacing:.06em; }
.calvie-legende{ font-size:12.5px; color:#6B6257; margin-top:8px; }
.pf-cal-legende{ font-size:12px; color:#6B6257; margin-top:7px; }
.pf-cal-total{ font-size:13.5px; font-weight:700; margin-top:2px; }
.pf-cal .titre{ font-family:"Bebas Neue",sans-serif; font-size:19px; letter-spacing:.14em; display:flex; justify-content:space-between; }
.pf-cal .titre .mois{ color:var(--crayon); }
.pf-cal table{ width:100%; border-collapse:collapse; margin-top:5px; font-size:14px; }
.pf-cal td{ padding:4px 2px; border-bottom:1px dashed #C9C2AE; }
.pf-cal tr:last-child td{ border-bottom:none; }
.pf-cal tr.passe td{ opacity:.5; text-decoration:line-through; }
.pf-cal td.moins{ color:#A93226; font-weight:700; text-align:right; white-space:nowrap; }
.pf-cal td.plus{ text-align:right; white-space:nowrap; }
.pf-cal .rdv{ font-family:"Caveat",cursive; font-size:16.5px; color:#4A4234; margin-top:7px; border-top:1px dashed #C9C2AE; padding-top:5px; }
.pf-cal .jour{ font-family:"Bebas Neue",sans-serif; font-size:16px; width:44px; }
.pf-cal .cercle{ display:inline-block; border:2.5px solid var(--crayon); padding:0 7px; transform:rotate(-3deg);
  border-radius:52% 48% 55% 45%/48% 55% 45% 52%; }
.pf-cal .plus{ color:var(--vert); font-weight:700; text-align:right; }
.pf-cal .avenir{ color:#4A453C; text-align:right; font-size:13px; font-weight:600; }

.pf-croquis{ grid-area:croquis; background:#FFFFFF; }
.pf-croquis svg{ width:100%; height:auto; display:block; }
.pf-polaroid svg{ width:100%; height:auto; display:block; }
.pf-croquis .titre{ font-family:"Caveat",cursive; font-size:26px; line-height:1; }
.pf-croquis .note{ font-size:13px; margin-top:5px; }
.pf-croquis .note b{ color:var(--crayon); }
.pf-autocollant{ position:absolute; right:-12px; bottom:-14px; width:74px; height:74px; border-radius:50%; z-index:4;
  background:radial-gradient(circle at 35% 28%,#4CC96B,#2FA84F 70%); border:3px solid #FFFFFF; transform:rotate(-9deg);
  box-shadow:0 8px 16px rgba(42,38,32,.4); color:#FFFFFF; display:flex; flex-direction:column; align-items:center; justify-content:center;
  font-family:"Bebas Neue",sans-serif; text-align:center; line-height:1; }
.pf-autocollant .gros{ font-size:15px; letter-spacing:.05em; }
.pf-autocollant .petit{ font-size:13px; margin-top:2px; }

.pf-liste{ grid-area:liste; color:var(--encre); padding-top:11px;
  background:repeating-linear-gradient(180deg,#FFFFFF 0 30px,#D8E2F0 30px 31px); }
.pf-liste .titre{ font-family:"Caveat",cursive; font-size:28px; line-height:1; }
.pf-liste ul{ list-style:none; margin-top:7px; }
.pf-liste li{ font-family:"Caveat",cursive; font-size:22px; line-height:30px; display:flex; gap:9px; align-items:baseline; }
.pf-liste .case{ flex:none; width:14px; height:14px; border:2px solid #6E6759; border-radius:3px; position:relative; top:1px; transform:rotate(-1.5deg); }
.pf-liste li.fait .case::after{ content:"✓"; position:absolute; left:0; top:-10px; font-size:19px; color:var(--vert); font-weight:700; transform:rotate(-6deg); }
.pf-liste li.fait{ color:#4A453C; text-decoration:line-through; text-decoration-color:var(--vert); }
.pf-liste li.encours span.nom{ box-shadow:inset 0 -8px 0 rgba(255,210,63,.55); }
.pf-liste .consigne{ font-family:"Work Sans",sans-serif; font-size:12.5px; color:#4A453C; margin-top:7px; line-height:1.45; }

.pf-coloc{ grid-area:coloc; background:linear-gradient(180deg,#DCEBF7,#C9DDF2); }
.pf-coloc .main{ font-family:"Caveat",cursive; font-size:22px; line-height:1.18; }
.pf-coloc .sig{ font-family:"Caveat",cursive; font-size:21px; text-align:right; }
/* Quand le coloc réagit, son post-it bleu s'allume en néon :
   un halo bleu qui pulse doucement, l'effet vivant de la porte.
   Spécification de Mathieu, 31 oct. 2026. */
.pf-coloc.reaction{ animation:neonColoc 1.8s ease-in-out infinite;
  z-index:3; }
.pf-coloc.reaction .main{ font-weight:700; }
.pf-coloc .reaction-mention{ font-family:"Special Elite",monospace;
  font-size:11px; letter-spacing:.25em; color:#0B5FA5; }
@keyframes neonColoc{
 0%,100%{ box-shadow:0 0 6px rgba(53,182,255,.55),
   0 0 18px rgba(53,182,255,.35), 0 14px 30px rgba(0,0,0,.5); }
 50%{ box-shadow:0 0 14px rgba(53,182,255,.95),
   0 0 38px rgba(53,182,255,.65), 0 14px 30px rgba(0,0,0,.5); } }

.pf-epicerie{ grid-area:epicerie; color:var(--encre); padding-top:10px;
  background:repeating-linear-gradient(180deg,#FFFDF4 0 27px,#E4DCC4 27px 28px); }
.pf-epicerie .titre{ font-family:"Caveat",cursive; font-size:25px; line-height:1; }
.pf-epicerie .txt{ font-family:"Caveat",cursive; font-size:20px; line-height:1.3; margin-top:4px; color:#4A453C; }

.pf-energuide{ grid-area:energuide; background:#FFFFFF; display:flex; gap:15px; align-items:center; padding:11px 17px; }
.pf-energuide .bloc-noir{ background:#191919; color:#FFFFFF; font-family:"Bebas Neue",sans-serif; font-size:18px;
  letter-spacing:.14em; padding:8px 12px 6px; border-radius:3px; text-align:center; line-height:1.05; }
.pf-energuide .echelle{ flex:1; }
.pf-energuide .rangee{ display:flex; align-items:center; gap:8px; font-size:12.5px; color:#4A453C; margin-top:3px; }
.pf-energuide .barres-wrap{ flex:1; position:relative; padding-top:9px; }
.pf-energuide .fleche{ position:absolute; top:-1px; left:30%; transform:translateX(-50%); width:0; height:0;
  border-left:7px solid transparent; border-right:7px solid transparent; border-top:9px solid #191919; }
.pf-energuide .barres{ display:flex; gap:3px; }
.pf-energuide .barres i{ height:11px; flex:1; border-radius:2px; }
.pf-energuide .b1{background:#2FA84F;} .pf-energuide .b2{background:#7CC24A;} .pf-energuide .b3{background:#E3B505;}
.pf-energuide .b4{background:#FF7A45;} .pf-energuide .b5{background:#D93A2B;}
.pf-energuide .niveau{ font-family:"Bebas Neue",sans-serif; font-size:29px; color:var(--vert); }
.pf-energuide .explication{ font-size:12.5px; color:#4A453C; line-height:1.4; }

.pf-vide{ grid-area:vide; border:2.5px dashed #8A8172; border-radius:6px; display:flex; flex-direction:column;
  align-items:center; justify-content:center; color:#5A5344; text-align:center; padding:14px; position:relative;
  background:rgba(255,255,255,.45); }
.pf-vide .titre{ font-family:"Bebas Neue",sans-serif; font-size:15px; letter-spacing:.16em; }
.pf-vide .txt{ font-size:12.5px; margin-top:4px; line-height:1.45; }

.pf-mots{ display:flex; gap:8px; margin-top:20px; align-items:center; }
.pf-mot{ background:#FFFFFF; color:#33302A; font-weight:700; font-size:11.5px; letter-spacing:.07em;
  padding:3px 8px; border-radius:2px; box-shadow:0 3px 6px rgba(42,38,32,.35); }
.pf-m1{transform:rotate(-2deg);} .pf-m2{transform:rotate(1.5deg);} .pf-m3{transform:rotate(-1deg);}
.pf-m4{transform:rotate(3deg);background:var(--jaune);}

.s2-bandeau{ position:relative; border-radius:22px; margin-top:16px; padding:20px 26px 16px; overflow:hidden;
  background:linear-gradient(158deg,#F6F2E7,#E9E3D2 55%,#D8D1BA);
  box-shadow:0 24px 50px rgba(0,0,0,.55), inset 0 2px 0 rgba(255,255,255,.9); }
.s2-bandeau .journal{ font-family:"Special Elite",monospace; font-size:13px; letter-spacing:.3em; color:#5A5344; }
.s2-bandeau .titre{ font-family:"Bebas Neue",sans-serif; font-size:44px; line-height:1.02; color:var(--encre); }
.s2-bandeau .titre span{ color:var(--crayon); }
.s2-bandeau .aide{ color:#4A453C; font-size:14px; margin-top:5px; max-width:780px; }
.st-key-s2_carte_0, .st-key-s2_carte_1, .st-key-s2_carte_2{
  position:relative; background:linear-gradient(180deg,#FBF7EA,#F1EAD3); border-radius:2px;
  padding:18px 15px 10px; box-shadow:0 14px 28px rgba(0,0,0,.45); margin-top:24px; }
.st-key-s2_carte_0{ transform:rotate(-.8deg); }
.st-key-s2_carte_1{ transform:rotate(.5deg); }
.st-key-s2_carte_2{ transform:rotate(-.4deg); }
.st-key-s2_carte_0 p, .st-key-s2_carte_1 p, .st-key-s2_carte_2 p{ color:var(--encre); }
.st-key-s2_carte_0 label p, .st-key-s2_carte_1 label p, .st-key-s2_carte_2 label p{
  font-family:"Special Elite",monospace; font-size:11.5px; letter-spacing:.1em;
  text-transform:uppercase; color:#4A453C !important; }
.st-key-s2_carte_0 .stTextInput input, .st-key-s2_carte_1 .stTextInput input, .st-key-s2_carte_2 .stTextInput input{
  background:transparent !important; border:none !important; border-bottom:2px solid #B9B09A !important;
  border-radius:0 !important; box-shadow:none !important; color:var(--encre) !important; font-weight:600; }
.st-key-s2_carte_0 [data-testid="stNumberInput"] > div, .st-key-s2_carte_1 [data-testid="stNumberInput"] > div,
.st-key-s2_carte_2 [data-testid="stNumberInput"] > div{
  background:transparent; border:none; border-bottom:2px solid #B9B09A; border-radius:0; box-shadow:none; }
.st-key-s2_carte_0 [data-testid="stNumberInput"] input, .st-key-s2_carte_1 [data-testid="stNumberInput"] input,
.st-key-s2_carte_2 [data-testid="stNumberInput"] input{ background:transparent !important; color:var(--encre) !important; font-weight:700; }
.s2-photo{ background:#FFFFFF; padding:6px 6px 3px; border-radius:2px; transform:rotate(-1.2deg);
  box-shadow:0 6px 14px rgba(42,38,32,.3); margin-bottom:10px; }
.s2-photo svg{ width:100%; height:auto; display:block; }
.s2-photo .legende{ font-family:"Caveat",cursive; font-size:15.5px; color:#4A453C; text-align:center; line-height:1.15; }
.s2-nom{ font-family:"Bebas Neue",sans-serif; font-size:25px; color:var(--encre); letter-spacing:.06em; }
.pf-encercle{ position:absolute; top:150px; right:12px; z-index:5; transform:rotate(-8deg);
  border:3px solid var(--crayon); border-radius:52% 48% 55% 45%/48% 55% 45% 52%;
  color:var(--crayon); font-family:"Caveat",cursive; font-weight:700; font-size:21px;
  padding:1px 13px 0; background:rgba(255,255,255,.3); }
.st-key-s2_choix_zone{ position:relative; background:#FFFFFF; border-radius:3px; padding:16px 20px 8px;
  box-shadow:0 14px 28px rgba(0,0,0,.45); margin-top:26px; border-left:6px solid var(--crayon); }
.st-key-s2_choix_zone p, .st-key-s2_choix_zone label span{ color:var(--encre) !important; }
.st-key-s2_choix_zone .stRadio label span, .st-key-s2_choix_zone .stRadio label p{ font-family:"Caveat",cursive !important; font-size:21px !important; color:var(--encre) !important; }
.s2-choix-titre{ font-family:"Special Elite",monospace; letter-spacing:.16em; font-size:13px; color:var(--crayon); margin-bottom:2px; }
.st-key-s2_justif{ position:relative; margin-top:20px; padding:14px 18px 6px; border-radius:3px;
  background:repeating-linear-gradient(180deg,#FFFDF4 0 27px,#E4DCC4 27px 28px);
  box-shadow:0 14px 28px rgba(0,0,0,.45); }
.st-key-s2_justif p, .st-key-s2_justif label p{ color:var(--encre) !important; }
.st-key-s2_justif label p{ font-family:"Caveat",cursive !important; font-size:22px !important; }
.st-key-s2_justif [data-baseweb="textarea"]{ background:transparent !important; border:none !important; box-shadow:none !important; }
.st-key-s2_justif .stTextArea > div{ background:transparent !important; border:none !important; }
.st-key-s2_justif [data-baseweb="textarea"] > div{ background:transparent !important; }
.st-key-s2_justif textarea{ background:transparent !important; border:none !important; box-shadow:none !important;
  font-family:"Caveat",cursive !important; font-size:21px !important; line-height:28px !important; color:var(--encre) !important; }
.st-key-s2_capture_zone{ margin-top:20px; padding:14px 18px 4px; border:2.5px dashed #8A8172; border-radius:6px;
  background:rgba(255,255,255,.82); }
.st-key-s2_capture_zone label p{ color:var(--encre) !important; font-family:"Special Elite",monospace;
  font-size:12.5px; letter-spacing:.08em; }
.s2-bail{ background:#FFFFFF; color:var(--encre); border:3px double #4A453C; border-radius:4px;
  padding:16px 22px 12px; margin-top:22px; box-shadow:0 14px 28px rgba(0,0,0,.45); }
.s2-bail .titre{ font-family:"Bebas Neue",sans-serif; font-size:26px; letter-spacing:.08em; color:var(--encre); }
.s2-bail .sig{ font-family:"Caveat",cursive; font-size:21px; margin-top:10px; color:var(--encre); }
.s2-bail .sig .nom{ border-bottom:2px solid #4A453C; padding:0 14px; }

/* ============ S3 : LE JOUR DE L'EMMÉNAGEMENT ============ */
.s3-bandeau{ position:relative; border-radius:14px; margin-top:16px; padding:32px 26px 16px; overflow:hidden;
  background:repeating-linear-gradient(0deg, rgba(90,60,20,.05) 0 2px, transparent 2px 9px),
  linear-gradient(160deg,#DCB57F,#C8A166 55%,#B98F52);
  box-shadow:0 24px 50px rgba(0,0,0,.55), inset 0 2px 0 rgba(255,255,255,.35); }
.s3-bandeau::before{ content:""; position:absolute; top:0; left:6%; right:6%; height:20px;
  background:linear-gradient(180deg,rgba(255,226,150,.85),rgba(240,205,110,.7));
  box-shadow:0 2px 5px rgba(0,0,0,.22); }
.s3-bandeau .chantier{ font-family:"Special Elite",monospace; font-size:13px; letter-spacing:.26em; color:#8C2B1D; }
.s3-bandeau .titre{ font-family:"Bebas Neue",sans-serif; font-size:46px; line-height:1.02; color:#3A2410; }
.s3-bandeau .titre span{ color:#8C2B1D; }
.s3-bandeau .fraf{ position:absolute; right:22px; top:42px; transform:rotate(9deg);
  border:3.5px solid #8C2B1D; color:#8C2B1D; border-radius:6px; padding:2px 12px 0;
  font-family:"Bebas Neue",sans-serif; font-size:21px; letter-spacing:.22em; opacity:.85; }
.s3-bandeau .aide{ color:#43301A; font-size:14.5px; margin-top:6px; max-width:860px; font-weight:600; }
.s3-bandeau .aide b{ color:#8C2B1D; }
.s3-plan{ position:relative; background:#FFFFFF; border-radius:3px; padding:20px 22px 12px; margin-top:28px;
  box-shadow:0 14px 30px rgba(0,0,0,.45); }
.s3-plan .titre{ font-family:"Caveat",cursive; font-size:26px; color:var(--encre); line-height:1; }
.s3-plan svg{ width:100%; height:auto; display:block; }
.s3-plan .note{ font-size:13px; color:#4A453C; margin-top:10px; }
.s3-plan .note b{ color:var(--crayon); }
.s3-grille{ display:grid; margin-top:12px; grid-template-columns:repeat(12,1fr);
  grid-template-areas:
  "chambre chambre chambre chambre chambre chambre coloc coloc coloc coloc coloc coloc"
  "bain bain bain cuisine cuisine cuisine cuisine entree entree entree entree entree"
  "bain bain bain cuisine cuisine cuisine cuisine salon salon salon salon salon"; }
.s3-cellule{ border:3px solid #2A2620; margin:-1.5px; padding:12px 14px 10px;
  background:#FFFFFF; min-height:88px; }
.s3-cellule .nom{ font-family:"Caveat",cursive; font-size:28px; font-weight:700;
  color:var(--encre); line-height:1; }
.s3-cellule .etat{ font-family:"Work Sans",sans-serif; font-size:12px; font-weight:800;
  letter-spacing:.14em; text-transform:uppercase; margin-top:4px; }
.s3-cellule .compte{ font-family:"Special Elite",monospace; font-size:11.5px;
  color:#5A5344; margin-top:2px; }
.s3-cellule.aucun .etat{ color:#6E6759; }
.s3-cellule.minimal{ background:repeating-linear-gradient(45deg,#FFFFFF 0 10px,#F4F1E6 10px 20px); }
.s3-cellule.minimal .etat{ color:#6E6759; }
.s3-cellule.moyen{ background:#EAF6EC; }
.s3-cellule.moyen .etat{ color:#14632F; }
.s3-cellule.maximal{ background:#FBF3D9; }
.s3-cellule.maximal .etat{ color:#8A5A00; }
.s3-cellule.coloc{ background:repeating-linear-gradient(45deg,#FFFFFF 0 10px,#EFEDE6 10px 20px); }
.s3-cellule.coloc .etat{ color:#5A5344; text-transform:none; letter-spacing:0;
  font-weight:600; font-size:13.5px; }
@media (max-width:760px){
  .s3-grille{ grid-template-columns:1fr;
    grid-template-areas:"chambre" "coloc" "bain" "cuisine" "entree" "salon"; }
}
.st-key-s3_piece_0, .st-key-s3_piece_1, .st-key-s3_piece_2,
.st-key-s3_piece_3, .st-key-s3_piece_4, .st-key-s3_piece_5{
  position:relative; border-radius:8px; padding:36px 16px 12px; margin-top:30px;
  background:repeating-linear-gradient(0deg, rgba(90,60,20,.045) 0 2px, transparent 2px 9px),
  linear-gradient(180deg,#E0BE8A,#CEA96C 60%,#C29B5C);
  box-shadow:0 16px 32px rgba(0,0,0,.5), inset 0 2px 0 rgba(255,255,255,.3); }
.st-key-s3_piece_0::before, .st-key-s3_piece_1::before, .st-key-s3_piece_2::before,
.st-key-s3_piece_3::before, .st-key-s3_piece_4::before, .st-key-s3_piece_5::before{
  content:""; position:absolute; top:0; left:50%; transform:translateX(-50%);
  width:150px; height:22px; border-radius:0 0 3px 3px;
  background:linear-gradient(180deg,rgba(255,226,150,.92),rgba(240,205,110,.78));
  box-shadow:0 2px 4px rgba(0,0,0,.2); }
.st-key-s3_piece_0{ transform:rotate(-.4deg); } .st-key-s3_piece_1{ transform:rotate(.35deg); }
.st-key-s3_piece_2{ transform:rotate(-.3deg); } .st-key-s3_piece_3{ transform:rotate(.45deg); }
.st-key-s3_piece_4{ transform:rotate(-.35deg); } .st-key-s3_piece_5{ transform:rotate(.3deg); }
.st-key-s3_piece_0 [data-testid="stMarkdownContainer"] p, .st-key-s3_piece_1 [data-testid="stMarkdownContainer"] p,
.st-key-s3_piece_2 [data-testid="stMarkdownContainer"] p, .st-key-s3_piece_3 [data-testid="stMarkdownContainer"] p,
.st-key-s3_piece_4 [data-testid="stMarkdownContainer"] p, .st-key-s3_piece_5 [data-testid="stMarkdownContainer"] p,
.st-key-s3_piece_0 [data-testid="stMarkdownContainer"] li, .st-key-s3_piece_1 [data-testid="stMarkdownContainer"] li,
.st-key-s3_piece_2 [data-testid="stMarkdownContainer"] li, .st-key-s3_piece_3 [data-testid="stMarkdownContainer"] li,
.st-key-s3_piece_4 [data-testid="stMarkdownContainer"] li, .st-key-s3_piece_5 [data-testid="stMarkdownContainer"] li{ color:#3A2410; }
.st-key-s3_piece_0 [data-testid="stExpander"] summary p, .st-key-s3_piece_1 [data-testid="stExpander"] summary p,
.st-key-s3_piece_2 [data-testid="stExpander"] summary p, .st-key-s3_piece_3 [data-testid="stExpander"] summary p,
.st-key-s3_piece_4 [data-testid="stExpander"] summary p, .st-key-s3_piece_5 [data-testid="stExpander"] summary p,
.st-key-s3_electro_bloc [data-testid="stExpander"] summary p{ color:var(--encre) !important; }
.st-key-s3_piece_0 [data-testid="stExpander"] summary p, .st-key-s3_piece_1 [data-testid="stExpander"] summary p,
.st-key-s3_piece_2 [data-testid="stExpander"] summary p, .st-key-s3_piece_3 [data-testid="stExpander"] summary p,
.st-key-s3_piece_4 [data-testid="stExpander"] summary p, .st-key-s3_piece_5 [data-testid="stExpander"] summary p{ color:#3A2410 !important; }
.st-key-s3_piece_0 .stButton > button p, .st-key-s3_piece_1 .stButton > button p,
.st-key-s3_piece_2 .stButton > button p, .st-key-s3_piece_3 .stButton > button p,
.st-key-s3_piece_4 .stButton > button p, .st-key-s3_piece_5 .stButton > button p,
.st-key-s3_electro_bloc .stButton > button p{ color:var(--texte) !important; }
.st-key-s3_piece_0 label p, .st-key-s3_piece_1 label p, .st-key-s3_piece_2 label p,
.st-key-s3_piece_3 label p, .st-key-s3_piece_4 label p, .st-key-s3_piece_5 label p{
  font-family:"Special Elite",monospace; font-size:11.5px; letter-spacing:.1em;
  text-transform:uppercase; color:#5A4020 !important; }
.st-key-s3_piece_0 .stTextInput input, .st-key-s3_piece_1 .stTextInput input, .st-key-s3_piece_2 .stTextInput input,
.st-key-s3_piece_3 .stTextInput input, .st-key-s3_piece_4 .stTextInput input, .st-key-s3_piece_5 .stTextInput input{
  background:transparent !important; border:none !important; border-bottom:2px solid #8A6B3F !important;
  border-radius:0 !important; box-shadow:none !important; color:#2E1C08 !important; font-weight:600; }
.st-key-s3_piece_0 [data-testid="stNumberInput"] > div, .st-key-s3_piece_1 [data-testid="stNumberInput"] > div,
.st-key-s3_piece_2 [data-testid="stNumberInput"] > div, .st-key-s3_piece_3 [data-testid="stNumberInput"] > div,
.st-key-s3_piece_4 [data-testid="stNumberInput"] > div, .st-key-s3_piece_5 [data-testid="stNumberInput"] > div{
  background:transparent; border:none; border-bottom:2px solid #8A6B3F; border-radius:0; box-shadow:none; }
.st-key-s3_piece_0 [data-testid="stNumberInput"] input, .st-key-s3_piece_1 [data-testid="stNumberInput"] input,
.st-key-s3_piece_2 [data-testid="stNumberInput"] input, .st-key-s3_piece_3 [data-testid="stNumberInput"] input,
.st-key-s3_piece_4 [data-testid="stNumberInput"] input, .st-key-s3_piece_5 [data-testid="stNumberInput"] input{
  background:transparent !important; color:#2E1C08 !important; font-weight:700; }
.s3-piece-nom{ font-family:"Caveat",cursive; font-weight:700; font-size:35px; color:#3A2410;
  letter-spacing:.01em; line-height:1; }
.s3-facture-nom{ font-family:"Bebas Neue",sans-serif; font-size:26px; color:var(--encre);
  letter-spacing:.05em; line-height:1.05; }
.s3-compte{ font-family:"Special Elite",monospace; font-size:12px; letter-spacing:.06em;
  color:#5A4020; margin-top:3px; }
.s3-compte .sans{ color:#B3271A; font-weight:700; }
.s3-tampon{ display:inline-block; transform:rotate(-7deg); border:3px solid; border-radius:6px;
  padding:1px 11px 0; font-family:"Bebas Neue",sans-serif; font-size:18px; letter-spacing:.14em;
  white-space:nowrap; }
.s3-tampon.minimal{ color:#5A5344; border-color:#5A5344; }
.s3-tampon.moyen{ color:#14632F; border-color:#1E9E4A; }
.s3-tampon.maximal{ color:#7A5410; border-color:#B07B1E; background:rgba(255,210,63,.22); }
.s3-sous{ display:flex; justify-content:space-between; gap:16px; border-top:2px dashed #8A6B3F;
  padding-top:8px; margin-top:2px; font-size:14.5px; color:#3A2410; }
.st-key-s3_electro_bloc .s3-sous{ border-top:2px dashed #B9B09A; color:var(--encre); }
.s3-sous .part{ font-weight:800; }
.s3-preuves{ display:flex; flex-wrap:wrap; gap:6px; margin-top:10px; align-items:center; }
.s3-preuves .titre{ font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.1em; color:#5A4020; }
.st-key-s3_electro_bloc .s3-preuves .titre{ color:#4A453C; }
.s3-preuve{ font-family:"Special Elite",monospace; font-size:11.5px; letter-spacing:.02em;
  padding:2px 9px; border-radius:999px; border:1.8px solid; }
.s3-preuve.ok{ color:#14532D; border-color:#1E9E4A; background:rgba(30,158,74,.15); }
.s3-preuve.ko{ color:#8C1D12; border-color:#B3271A; background:rgba(179,39,26,.13); }
.st-key-s3_electro_bloc{ position:relative; background:#FFFFFF; border:3px double #4A453C; border-radius:4px;
  padding:18px 18px 10px; margin-top:30px; box-shadow:0 14px 28px rgba(0,0,0,.45); }
.st-key-s3_electro_bloc [data-testid="stMarkdownContainer"] p,
.st-key-s3_electro_bloc [data-testid="stMarkdownContainer"] li{ color:var(--encre); }
.st-key-s3_electro_bloc label p{ font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.1em; text-transform:uppercase; color:#4A453C !important; }
.st-key-s3_electro_bloc .stTextInput input{
  background:transparent !important; border:none !important; border-bottom:2px solid #B9B09A !important;
  border-radius:0 !important; box-shadow:none !important; color:var(--encre) !important; font-weight:600; }
.st-key-s3_electro_bloc [data-testid="stNumberInput"] > div{
  background:transparent; border:none; border-bottom:2px solid #B9B09A; border-radius:0; box-shadow:none; }
.st-key-s3_electro_bloc [data-testid="stNumberInput"] input{
  background:transparent !important; color:var(--encre) !important; font-weight:700; }
.st-key-s3_electro_bloc .stButton > button{ padding-left:.5rem; padding-right:.5rem; }
.s3-recu{ background:#FFFFFF; color:var(--encre); border-radius:2px; padding:20px 24px 26px;
  margin:32px auto 34px; max-width:560px; position:relative;
  filter:drop-shadow(0 14px 16px rgba(0,0,0,.45)); }
.s3-recu::after{ content:""; position:absolute; left:0; right:0; bottom:-10px; height:10px;
  background:linear-gradient(45deg, transparent 33.333%, #FFFFFF 33.333%, #FFFFFF 66.667%, transparent 66.667%),
  linear-gradient(-45deg, transparent 33.333%, #FFFFFF 33.333%, #FFFFFF 66.667%, transparent 66.667%);
  background-size:20px 40px; background-position:0 -20px; }
.s3-recu .magasin{ text-align:center; font-family:"Special Elite",monospace; font-size:12px;
  letter-spacing:.22em; color:#4A453C; }
.s3-recu .titre{ font-family:"Special Elite",monospace; text-align:center; font-size:20px;
  letter-spacing:.12em; color:var(--encre); margin-top:2px; }
.s3-recu .ligne{ font-family:"Special Elite",monospace; font-size:13.5px; }
.s3-sanspreuve{ color:#B3271A; font-weight:700; font-size:13.5px; margin-top:10px; }
.s3-codebarre{ height:32px; margin-top:14px;
  background:repeating-linear-gradient(90deg,#2A2620 0 2px,transparent 2px 5px,#2A2620 5px 6px,transparent 6px 10px,#2A2620 10px 13px,transparent 13px 16px,#2A2620 16px 17px,transparent 17px 21px,#2A2620 21px 24px,transparent 24px 27px); }
.s3-recu .merci{ text-align:center; font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.14em; color:#4A453C; margin-top:6px; }
.s3-jauge{ height:18px; border-radius:999px; background:#E7E0CB; overflow:hidden;
  margin-top:12px; border:1.5px solid #B9B09A; }
.s3-jauge .remplissage{ height:100%; background:linear-gradient(90deg,#2FA84F,#7CC24A); }
.s3-jauge .remplissage.presque{ background:linear-gradient(90deg,#E3B505,#FF7A45); }
.s3-jauge .remplissage.depasse{ background:linear-gradient(90deg,#D93A2B,#B01E12); }
.st-key-s3_avant{ background:linear-gradient(165deg,#FFFDF6,#F6EEDA);
  border:1.5px solid #B9B09A; border-radius:12px; padding:14px 16px;
  box-shadow:0 10px 24px rgba(0,0,0,.35); margin-top:12px; }
.s3-question{ font-family:"Special Elite",monospace; font-size:13.5px;
  color:#8C2B1D; margin:2px 0 6px; }
.s3-legende{ font-size:14.5px; line-height:1.5; color:#2A2620; }
.s3-jauge-carte{ background:linear-gradient(165deg,#FFFDF6,#F6EEDA);
  border:1.5px solid #B9B09A; border-radius:12px; padding:12px 16px;
  box-shadow:0 10px 24px rgba(0,0,0,.35); margin-top:10px; }
.s3-jauge-carte .s3-jauge{ margin-top:2px; }
.s3-jauge-txt{ font-size:15px; color:#2A2620; margin-top:7px; font-weight:600; }
.s3-jauge-txt b{ color:var(--crayon); }
.st-key-s3_piece_0 [data-testid="stCaptionContainer"] p, .st-key-s3_piece_1 [data-testid="stCaptionContainer"] p,
.st-key-s3_piece_2 [data-testid="stCaptionContainer"] p, .st-key-s3_piece_3 [data-testid="stCaptionContainer"] p,
.st-key-s3_piece_4 [data-testid="stCaptionContainer"] p, .st-key-s3_piece_5 [data-testid="stCaptionContainer"] p{
  color:#43301A !important; font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.1em; text-transform:uppercase; }
.st-key-s3_electro_bloc [data-testid="stCaptionContainer"] p{
  color:#4A453C !important; font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.1em; text-transform:uppercase; }

/* S4 : le pic à factures. Chaque facture est un bon de commande comme
   chez Ti-Paul : papier crème en dégradé, trou du pic en haut au centre,
   en-tête centré à la machine à écrire, le reste tapé au kilomètre.
   Chaque service garde sa couleur (en-tête et pastille de l'addition). */
.s4-bandeau{ background:linear-gradient(175deg,#F7F1E3,#EEE4CE); color:var(--encre);
  border-radius:4px; padding:30px 34px 20px; margin:30px 0 6px; position:relative;
  transform:rotate(-.4deg); box-shadow:0 20px 44px rgba(0,0,0,.55); text-align:center; }
.s4-bandeau::before{ content:""; position:absolute; top:10px; left:50%;
  transform:translateX(-50%); width:20px; height:20px; border-radius:50%;
  background:#14161C; box-shadow:inset 0 2px 5px rgba(0,0,0,.85), 0 1px 0 rgba(255,255,255,.35); }
.s4-bandeau .entete{ font-family:"Special Elite",monospace; font-size:12.5px;
  letter-spacing:.3em; color:#6B6257; margin-top:8px; }
.s4-bandeau .titre{ font-family:"Bebas Neue",sans-serif; font-size:46px;
  letter-spacing:.03em; line-height:1.02; color:var(--encre); margin-top:6px; }
.s4-bandeau .titre span{ color:#B3271A; }
.s4-bandeau .aide{ font-size:14.5px; color:#4A4234; margin:8px auto 0; max-width:68ch;
  text-align:left; }
.st-key-s4_facture_elec, .st-key-s4_facture_internet,
.st-key-s4_facture_cell, .st-key-s4_facture_ass{
  background:linear-gradient(175deg,#F7F1E3,#EEE4CE); color:var(--encre);
  border-radius:4px; position:relative; padding:34px 22px 14px; margin-top:34px;
  box-shadow:0 20px 44px rgba(0,0,0,.55); }
.st-key-s4_facture_elec{ transform:rotate(-.45deg); }
.st-key-s4_facture_internet{ transform:rotate(.5deg); }
.st-key-s4_facture_cell{ transform:rotate(-.55deg); }
.st-key-s4_facture_ass{ transform:rotate(.4deg); }
.st-key-s4_facture_elec::before, .st-key-s4_facture_internet::before,
.st-key-s4_facture_cell::before, .st-key-s4_facture_ass::before{
  content:""; position:absolute; top:10px; left:50%; transform:translateX(-50%);
  width:20px; height:20px; border-radius:50%; background:#14161C;
  box-shadow:inset 0 2px 5px rgba(0,0,0,.85), 0 1px 0 rgba(255,255,255,.35); z-index:3; }
.st-key-s4_facture_elec label p, .st-key-s4_facture_internet label p,
.st-key-s4_facture_cell label p, .st-key-s4_facture_ass label p{
  font-family:"Special Elite",monospace; font-size:11.5px; letter-spacing:.1em;
  text-transform:uppercase; color:#6B6257 !important; }
.st-key-s4_facture_elec [data-testid="stMarkdownContainer"] p,
.st-key-s4_facture_internet [data-testid="stMarkdownContainer"] p,
.st-key-s4_facture_cell [data-testid="stMarkdownContainer"] p,
.st-key-s4_facture_ass [data-testid="stMarkdownContainer"] p,
.st-key-s4_facture_elec [data-testid="stMarkdownContainer"] li,
.st-key-s4_facture_internet [data-testid="stMarkdownContainer"] li,
.st-key-s4_facture_cell [data-testid="stMarkdownContainer"] li,
.st-key-s4_facture_ass [data-testid="stMarkdownContainer"] li{ color:var(--encre); }
.st-key-s4_facture_elec .stTextInput input, .st-key-s4_facture_internet .stTextInput input,
.st-key-s4_facture_cell .stTextInput input, .st-key-s4_facture_ass .stTextInput input{
  background:transparent !important; border:none !important; border-bottom:2px solid #C9BFA5 !important;
  border-radius:0 !important; box-shadow:none !important; color:var(--encre) !important; font-weight:600; }
.st-key-s4_facture_elec [data-testid="stNumberInput"] > div,
.st-key-s4_facture_internet [data-testid="stNumberInput"] > div,
.st-key-s4_facture_cell [data-testid="stNumberInput"] > div,
.st-key-s4_facture_ass [data-testid="stNumberInput"] > div{
  background:transparent; border:none; border-bottom:2px solid #C9BFA5; border-radius:0; box-shadow:none; }
.st-key-s4_facture_elec [data-testid="stNumberInput"] input,
.st-key-s4_facture_internet [data-testid="stNumberInput"] input,
.st-key-s4_facture_cell [data-testid="stNumberInput"] input,
.st-key-s4_facture_ass [data-testid="stNumberInput"] input{
  background:transparent !important; color:var(--encre) !important; font-weight:700; }
.st-key-s4_facture_elec [data-testid="stSelectbox"] > div > div{
  background:transparent !important; border:none !important; border-bottom:2px solid #C9BFA5 !important;
  border-radius:0 !important; box-shadow:none !important; color:var(--encre) !important; font-weight:600; }
.s4-mention{ font-family:"Special Elite",monospace; font-size:12px; letter-spacing:.3em;
  text-transform:uppercase; text-align:center; }
.s4-service{ font-family:"Bebas Neue",sans-serif; font-size:29px; letter-spacing:.04em;
  color:var(--encre); line-height:1.05; text-align:center; margin-top:2px; }
.s4-pied{ display:flex; justify-content:space-between; font-family:"Special Elite",monospace;
  font-size:11.5px; letter-spacing:.14em; color:#6B6257; margin-top:12px;
  border-top:1.5px dashed #C9BFA5; padding-top:8px; text-transform:uppercase; }
.s4-part{ font-family:"Special Elite",monospace; font-size:13.5px; color:#4A4234;
  border-top:2px dashed #C9BFA5; margin-top:10px; padding-top:8px; }
.s4-part b{ color:var(--encre); font-size:15px; }
.s4-tampon{ position:absolute; top:-16px; right:-4px; transform:rotate(-11deg);
  font-family:"Special Elite",monospace; font-weight:700; font-size:14px;
  letter-spacing:.18em; color:#2E7D32; border:3px double #2E7D32; border-radius:4px;
  padding:3px 10px; background:rgba(247,241,227,.65); z-index:4; }
.s4-demarche{ margin-top:6px; }
.s4-demarche .ligne{ display:flex; justify-content:space-between; gap:14px;
  font-family:"Special Elite",monospace; font-size:13.5px; color:#3A352B;
  border-bottom:1px dotted #B4A888; padding:4px 0; }
.s4-demarche .ligne.total{ font-weight:700; color:var(--encre); font-size:15px;
  border-bottom:3px double #3A352B; }
.s4-demarche .part{ background:#FFE066; color:var(--encre); font-weight:700;
  font-family:"Special Elite",monospace; font-size:15px; display:flex;
  justify-content:space-between; gap:14px; padding:7px 10px; margin-top:10px;
  transform:rotate(-.6deg); box-shadow:0 3px 6px rgba(0,0,0,.25); }
.s4-total{ background:linear-gradient(175deg,#F7F1E3,#EEE4CE); color:var(--encre);
  border-radius:4px; padding:36px 26px 24px; margin:40px auto 34px; max-width:520px;
  position:relative; filter:drop-shadow(0 16px 18px rgba(0,0,0,.5)); }
.s4-total::before{ content:""; position:absolute; top:10px; left:50%;
  transform:translateX(-50%); width:20px; height:20px; border-radius:50%;
  background:#14161C; box-shadow:inset 0 2px 5px rgba(0,0,0,.85), 0 1px 0 rgba(255,255,255,.35); }
.s4-total::after{ content:""; position:absolute; left:0; right:0; bottom:-10px; height:10px;
  background:linear-gradient(45deg, transparent 33.333%, #EEE4CE 33.333%, #EEE4CE 66.667%, transparent 66.667%),
  linear-gradient(-45deg, transparent 33.333%, #EEE4CE 33.333%, #EEE4CE 66.667%, transparent 66.667%);
  background-size:20px 40px; background-position:0 -20px; }
.s4-total .titre{ font-family:"Special Elite",monospace; text-align:center; font-size:19px;
  letter-spacing:.12em; color:var(--encre); }
.s4-total .ligne{ display:flex; justify-content:space-between; gap:14px;
  font-family:"Special Elite",monospace; font-size:13.5px; color:#3A352B;
  border-bottom:1px dotted #B4A888; padding:5px 0; }
.s4-total .ligne .pastille{ display:inline-block; width:10px; height:10px; border-radius:50%;
  margin-right:8px; }
.s4-total .total{ display:flex; justify-content:space-between; gap:14px;
  font-family:"Special Elite",monospace; font-weight:700; font-size:16.5px; color:var(--encre);
  border-top:3px double #3A352B; margin-top:8px; padding-top:8px; }
.s4-total .note{ text-align:center; font-size:12.5px; color:#4A4234; margin-top:10px; }

/* S5 : le panier et la passe. Le transport est une vraie passe plastifiée
   (bande magnétique en haut, bandeau de couleur selon le mode choisi) ;
   l'épicerie est une liste de semainier : papier ligné, marge rouge à
   gauche, jours en onglets au-dessus. Rien à voir avec les boîtes de la
   S3 ni avec les bons de la S4. */
.s5-bandeau{ position:relative; background:#FFFDF4; color:var(--encre);
  border:3px solid #B02A20; box-shadow:0 0 0 5px #FFFDF4, 0 0 0 7px #B02A20,
  0 18px 44px rgba(0,0,0,.5); border-radius:4px; padding:22px 26px 18px;
  transform:rotate(-.3deg); margin:26px 0 8px; }
.s5-bandeau p, .s5-bandeau div{ color:var(--encre); }
.s5-bandeau .magasin{ font-family:"Special Elite",monospace; font-size:13px;
  letter-spacing:.3em; color:#B02A20; text-align:center; }
.s5-bandeau h2{ text-align:center; font-size:clamp(28px,3.4vw,42px);
  margin:6px 0 8px; color:var(--encre); }
.s5-bandeau .aide{ color:#3A352B; max-width:640px; margin:0 auto;
  text-align:left; }
.s5-burst{ position:absolute; top:-24px; right:-14px; width:104px; height:104px;
  border-radius:50%; background:var(--jaune); color:#14161C;
  transform:rotate(12deg); display:flex; align-items:center;
  justify-content:center; text-align:center; font-family:"Bebas Neue",sans-serif;
  font-size:17px; line-height:1.15; padding:10px;
  box-shadow:0 8px 20px rgba(0,0,0,.45); }
.st-key-s5_passe{ position:relative; border-radius:16px; color:#E8EEF2;
  background:linear-gradient(#0D1114,#0D1114) top/100% 26px no-repeat,
  linear-gradient(135deg,#2A4A63,#16222C);
  padding:44px 24px 18px; box-shadow:0 16px 40px rgba(0,0,0,.55);
  margin-top:26px; }
.st-key-s5_passe p, .st-key-s5_passe label, .st-key-s5_passe div{ color:#E8EEF2; }
.st-key-s5_passe .passe-titre{ font-family:"Special Elite",monospace;
  font-size:13px; letter-spacing:.28em; color:#9FB6C4; }
.s5-mode-band{ border-radius:10px; padding:10px 16px; margin:10px 0 4px;
  display:flex; justify-content:space-between; align-items:baseline; gap:14px; }
.s5-mode-band .mode{ font-family:"Bebas Neue",sans-serif; font-size:30px;
  letter-spacing:.04em; }
.s5-mode-band .prix{ font-family:"Special Elite",monospace; font-size:19px;
  font-weight:700; }
.st-key-s5_liste{ position:relative; margin-top:8px;
  background:
   linear-gradient(90deg, transparent 0 52px, rgba(200,60,50,.55) 52px 54px, transparent 54px),
   repeating-linear-gradient(#FBF6E9 0 33px, #DCD2B8 33px 34px);
  border-radius:4px; box-shadow:0 16px 40px rgba(0,0,0,.5);
  padding:20px 26px 22px 72px; color:var(--encre); }
.st-key-s5_liste label,
.st-key-s5_liste [data-testid="stWidgetLabel"] p,
.st-key-s5_liste [data-testid="stMarkdownContainer"],
.st-key-s5_liste [data-testid="stMarkdownContainer"] p{ color:var(--encre); }
.st-key-s5_passe [data-testid="stTextArea"] textarea{
  background:#F2F6F9 !important; color:#14202A !important; }
.st-key-s5_liste .stButton > button,
.st-key-s5_liste .stButton > button p,
.st-key-s5_liste .stButton > button [data-testid="stMarkdownContainer"]{
  color:var(--texte) !important; }
.st-key-s5_liste .stButton > button:hover,
.st-key-s5_liste .stButton > button:hover p{ color:var(--jaune) !important; }
.st-key-s5_liste [data-testid="stWidgetLabel"] p,
.st-key-s5_liste [data-baseweb="input"] input,
.st-key-s5_liste [data-testid="stNumberInput"] input{
  color:var(--encre) !important; }
.st-key-s5_liste [data-baseweb="input"],
.st-key-s5_liste [data-testid="stNumberInput"] > div{
  background:rgba(255,255,255,.55) !important; border:none !important;
  border-bottom:2px solid #8A7B5C !important; border-radius:6px 6px 0 0 !important;
  box-shadow:none !important; }
.s5-jour-titre{ font-family:"Caveat",cursive; font-size:38px; font-weight:700;
  color:var(--encre); line-height:1; }
.s5-repas-titre{ font-family:"Special Elite",monospace; font-size:15px;
  letter-spacing:.18em; color:#7A2E22; border-bottom:2px dashed #B4A888;
  padding-bottom:4px; margin:18px 0 2px; }
.s5-repas-cout{ font-family:"Special Elite",monospace; font-size:14px;
  color:#3A352B; text-align:right; }
.s5-totaux{ border-top:3px double #3A352B; margin-top:22px; padding-top:10px; }
.s5-totaux .ligne{ display:flex; justify-content:space-between; gap:14px;
  font-family:"Special Elite",monospace; font-size:14.5px; color:#3A352B;
  padding:4px 0; }
.s5-totaux .grand{ font-size:18px; font-weight:700; color:var(--encre);
  border-top:2px solid #3A352B; margin-top:6px; padding-top:8px; }
.s5-alerte{ font-family:"Special Elite",monospace; font-size:13.5px;
  color:#8A5A00; margin-top:8px; }

/* Ma vie : le journal de bord reste sur la porte, mais chaque rendez-vous
   devient un objet différent. La décision est un post-it jaune à trancher ;
   le bilan s'écrit dans un cahier ligné ; le journal tombe en reçus. */
.vie-bandeau{ position:relative; margin-top:18px; padding:28px 30px 22px;
  border-radius:6px; color:var(--encre); transform:rotate(-.25deg);
  background:linear-gradient(168deg,#FAF5E8,#E9DFC6);
  box-shadow:0 20px 44px rgba(0,0,0,.55); }
.vie-bandeau::before{ content:""; position:absolute; top:-9px; left:50%;
  margin-left:-10px; width:20px; height:20px; border-radius:50%;
  background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.85),rgba(255,255,255,0) 46%),#D93A2B;
  box-shadow:0 3px 6px rgba(0,0,0,.45), inset 0 -2px 3px rgba(0,0,0,.25); }
.vie-bandeau .mention{ font-family:"Special Elite",monospace; font-size:12px;
  letter-spacing:.3em; color:#6B6257; text-align:center; }
.vie-bandeau h2{ font-family:"Bebas Neue",sans-serif; font-weight:400;
  font-size:clamp(34px,4vw,52px); letter-spacing:.03em; line-height:1;
  color:var(--encre); text-align:center; margin:7px 0 8px; }
.vie-bandeau .phrase{ max-width:720px; margin:0 auto; color:#3A352B;
  font-size:15.5px; }
.vie-etats{ display:flex; gap:8px; flex-wrap:wrap; justify-content:center;
  margin-top:15px; }
.vie-etat{ border:1.5px solid #B9AE94; background:rgba(255,255,255,.58);
  padding:7px 11px; border-radius:999px; font-size:13px; font-weight:700;
  color:var(--encre); }
.vie-etat b{ color:#A93226; }
.vie-etat.fait b{ color:var(--vert); }
.st-key-vie_decision{ position:relative; margin-top:26px; padding:30px 28px 20px;
  border-radius:3px; color:var(--encre); transform:rotate(-.65deg);
  background:linear-gradient(180deg,#FFF3A6,#FFE873);
  box-shadow:0 18px 38px rgba(0,0,0,.5); }
.st-key-vie_decision::before{ content:""; position:absolute; top:-9px; left:50%;
  margin-left:-10px; width:20px; height:20px; border-radius:50%;
  background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.85),rgba(255,255,255,0) 46%),#2E7CD6;
  box-shadow:0 3px 6px rgba(0,0,0,.45), inset 0 -2px 3px rgba(0,0,0,.25); }
.st-key-vie_decision [data-testid="stMarkdownContainer"] p,
.st-key-vie_decision [data-testid="stMarkdownContainer"] li,
.st-key-vie_decision [data-testid="stWidgetLabel"] p,
.st-key-vie_decision .stRadio label span{ color:var(--encre) !important; }
.st-key-vie_decision .stButton > button[kind="primary"]{
  background:#1C1F27; border-color:#1C1F27; color:var(--jaune);
  box-shadow:0 10px 22px rgba(28,31,39,.28); }
.st-key-vie_decision .stButton > button[kind="primary"]:hover{
  color:var(--jaune); opacity:.92; }
.st-key-vie_decision .stButton > button[kind="primary"] p{ color:var(--jaune); }
.st-key-vie_decision .stButton > button[kind="primary"] *,
.st-key-vie_decision .stButton > button[kind="primary"] [data-testid="stMarkdownContainer"],
.st-key-vie_decision .stButton > button[kind="primary"] [data-testid="stMarkdownContainer"] p{
  color:var(--jaune) !important; }
.vie-objet-mention{ font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.26em; color:#6B6257; text-transform:uppercase; }
.vie-objet-titre{ font-family:"Bebas Neue",sans-serif; font-size:32px;
  letter-spacing:.03em; line-height:1.05; color:var(--encre); margin-top:3px; }
.vie-scenario{ font-family:"Caveat",cursive; font-size:29px; font-weight:700;
  line-height:1.08; color:var(--encre); margin-top:12px; }
.vie-texte{ font-size:15px; color:#3A352B; margin-top:6px; }
.vie-tampon{ display:inline-block; transform:rotate(-8deg);
  font-family:"Special Elite",monospace; font-weight:700; font-size:14px;
  letter-spacing:.18em; color:#2E7D32; border:3px double #2E7D32;
  border-radius:4px; padding:3px 10px; background:rgba(255,255,255,.35);
  margin-top:12px; }
.vie-fait-ligne{ border-top:2px dashed rgba(42,38,32,.28); margin-top:11px;
  padding-top:9px; font-size:15px; color:var(--encre); }
.st-key-vie_bilan{ position:relative; margin-top:28px; color:var(--encre);
  border-radius:4px; box-shadow:0 18px 38px rgba(0,0,0,.5);
  padding:28px 28px 20px 74px;
  background:
   linear-gradient(90deg, transparent 0 52px, rgba(200,60,50,.55) 52px 54px, transparent 54px),
   repeating-linear-gradient(#FFFDF6 0 33px, #DCD2B8 33px 34px); }
.st-key-vie_bilan [data-testid="stMarkdownContainer"] p,
.st-key-vie_bilan [data-testid="stMarkdownContainer"] li,
.st-key-vie_bilan [data-testid="stWidgetLabel"] p,
.st-key-vie_bilan .stRadio label span{ color:var(--encre) !important; }
.st-key-vie_bilan .stTextInput input{
  background:rgba(255,255,255,.6) !important; border:none !important;
  border-bottom:2px solid #8A7B5C !important; border-radius:6px 6px 0 0 !important;
  box-shadow:none !important; color:var(--encre) !important; }
.vie-recu{ position:relative; margin-top:20px; color:var(--encre);
  border-radius:4px 4px 0 0; padding:24px 26px 20px;
  background:linear-gradient(175deg,#F7F1E3,#EEE4CE);
  filter:drop-shadow(0 16px 18px rgba(0,0,0,.5)); }
.vie-recu::after{ content:""; position:absolute; left:0; right:0; bottom:-10px;
  height:10px;
  background:linear-gradient(45deg, transparent 33.333%, #EEE4CE 33.333%, #EEE4CE 66.667%, transparent 66.667%),
  linear-gradient(-45deg, transparent 33.333%, #EEE4CE 33.333%, #EEE4CE 66.667%, transparent 66.667%);
  background-size:20px 40px; background-position:0 -20px; }
.vie-recu h2{ font-family:"Special Elite",monospace; font-weight:400;
  font-size:22px; letter-spacing:.12em; color:var(--encre);
  text-align:center; margin:0 0 8px; }
.vie-journal-pourquoi{ font-size:12.5px; color:#6B6257;
  font-style:italic; margin-top:2px; max-width:46ch; }
.bloc-accent .vie-journal-pourquoi{ color:#D8D2BE; }
/* P4 : l'étiquette du score de vie, façon ÉnerGuide épinglée sur la
   porte ; le classement en liste de frigo ; la S6 en cahier de
   comptes au crayon ; la S7 en mot de la fin épinglé. */
.score-etiquette{ position:relative; margin-top:20px; background:#FDFDFB;
  color:var(--encre); border:3px solid #20242E; border-radius:6px;
  padding:0 0 20px; box-shadow:0 20px 44px rgba(0,0,0,.55);
  transform:rotate(-.4deg); overflow:hidden; }
.score-etiquette .bande{ background:#20242E; color:#F5F2EA;
  font-family:"Special Elite",monospace; font-size:12px;
  letter-spacing:.24em; padding:9px 18px; display:flex;
  justify-content:space-between; }
.score-etiquette .corps{ padding:16px 24px 0; text-align:center; }
.score-etiquette .titre{ font-family:"Bebas Neue",sans-serif;
  font-size:26px; letter-spacing:.06em; color:#20242E; }
.score-etiquette .nombre{ font-family:"Bebas Neue",sans-serif;
  font-size:96px; line-height:.95; color:#20242E; }
.score-etiquette .nombre small{ font-size:30px; color:#6B6257; }
.score-echelle{ position:relative; height:20px; margin:14px 24px 4px;
  border:2px solid #20242E; border-radius:10px;
  background:linear-gradient(90deg,#C0392B 0%,#E67E22 30%,
    #F2C224 55%,#7FB069 78%,#2E7D32 100%); }
.score-echelle .curseur{ position:absolute; top:-9px; width:4px;
  height:34px; background:#20242E; border-radius:2px; }
.score-echelle .curseur::after{ content:""; position:absolute;
  top:-8px; left:-6px; border:8px solid transparent;
  border-top:10px solid #20242E; }
.score-bornes{ display:flex; justify-content:space-between;
  margin:0 26px; font-family:"Special Elite",monospace;
  font-size:11.5px; color:#6B6257; }
.score-note{ text-align:center; font-size:13.5px; color:#3A352B;
  padding:8px 24px 0; }
.score-carte{ position:relative; margin-top:18px; color:var(--encre);
  padding:20px 22px 16px; border-radius:3px;
  background:linear-gradient(175deg,#F7F1E3,#EEE4CE);
  box-shadow:0 16px 36px rgba(0,0,0,.5); }
.score-carte .tete{ display:flex; justify-content:space-between;
  align-items:baseline; border-bottom:2px dashed rgba(42,38,32,.25);
  padding-bottom:8px; }
.score-carte h3{ font-family:"Bebas Neue",sans-serif; font-weight:400;
  font-size:27px; letter-spacing:.04em; margin:0; color:var(--encre); }
.score-carte .points{ font-family:"Bebas Neue",sans-serif;
  font-size:34px; color:#A93226; }
.score-carte .points small{ font-size:16px; color:#6B6257; }
.score-carte p{ color:#3A352B; font-size:14.5px; margin:10px 0 2px; }
.score-jauge{ height:10px; border-radius:5px; margin-top:10px;
  background:rgba(42,38,32,.14); overflow:hidden; }
.score-jauge i{ display:block; height:100%; background:var(--vert);
  border-radius:5px; }
.classement-titre{ font-family:"Bebas Neue",sans-serif; font-size:30px;
  letter-spacing:.05em; color:var(--texte); margin:30px 0 4px; }
.classement-ligne{ display:flex; gap:14px; align-items:baseline;
  background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.14);
  border-radius:8px; padding:10px 16px; margin-top:8px; color:var(--texte); }
.classement-ligne.moi{ border-color:var(--jaune);
  background:rgba(242,194,36,.12); }
.classement-ligne .rang{ font-family:"Bebas Neue",sans-serif;
  font-size:24px; color:var(--jaune); min-width:34px; }
.classement-ligne .nom{ font-weight:700; font-size:16px; }
.classement-ligne .ctx{ color:#B9BECB; font-size:13px; }
.classement-ligne .pts{ margin-left:auto; font-family:"Bebas Neue",
  sans-serif; font-size:24px; }
.s6-cahier{ position:relative; margin-top:20px; color:var(--encre);
  border-radius:4px; padding:24px 26px 18px 64px;
  background:repeating-linear-gradient(#FBF7EC 0 31px,
    #D8D2BE 31px 32px);
  box-shadow:0 18px 40px rgba(0,0,0,.55); }
.s6-cahier::before{ content:""; position:absolute; top:0; bottom:0;
  left:46px; width:2px; background:rgba(169,50,38,.5); }
.s6-cahier h2{ font-family:"Caveat",cursive; font-size:34px;
  font-weight:700; margin:0 0 4px; color:#2B2620; }
.s6-ligne{ display:grid; grid-template-columns:1.5fr .8fr .8fr .8fr;
  gap:10px; padding:7px 0; border-bottom:1px solid rgba(42,38,32,.18);
  font-size:14.5px; align-items:baseline; }
.s6-ligne.entete{ font-family:"Special Elite",monospace; font-size:12px;
  letter-spacing:.08em; color:#6B6257; }
.s6-ligne .chiffre{ text-align:right; font-variant-numeric:tabular-nums; }
.s6-ligne .ecart-positif{ color:var(--vert); font-weight:700; }
.s6-ligne .ecart-negatif{ color:#A93226; font-weight:700; }
.s6-pourquoi{ font-size:13px; color:#5A5344; font-style:italic;
  padding:2px 0 8px; max-width:75ch; }
.s7-mot{ position:relative; margin-top:20px; color:var(--encre);
  padding:26px 28px 20px; border-radius:3px; transform:rotate(.5deg);
  background:linear-gradient(175deg,#FFFDF4,#F4ECD4);
  box-shadow:0 18px 40px rgba(0,0,0,.55); }
.s7-mot::before{ content:""; position:absolute; top:-9px; left:50%;
  width:20px; height:20px; margin-left:-10px; border-radius:50%;
  background:#0A0A0E; box-shadow:inset 0 2px 5px rgba(255,255,255,.35); }
.s7-mot h2{ font-family:"Caveat",cursive; font-size:36px;
  font-weight:700; margin:0; color:#2B2620; }
.s7-citation{ font-family:"Caveat",cursive; font-size:23px;
  font-weight:600; color:#3A352B; margin:8px 0; }
/* Mes imprévus : les cartes pigées en classe, épinglées sur la
   porte au fur et à mesure. */
/* La case du numéro d'imprévu : petite boîte où le numéro
   paraît, sans les flèches + et - (Mathieu, 31 oct. 2026). */
.st-key-imp_saisie [data-testid="stNumberInput"]{ max-width:150px; }
.st-key-imp_saisie [data-testid="stNumberInputStepUp"],
.st-key-imp_saisie [data-testid="stNumberInputStepDown"]{
  display:none; }
.st-key-imp_saisie [data-testid="stNumberInput"] input{
  text-align:center; font-size:21px; font-weight:700; }
.imp-carte{ position:relative; margin-top:18px; color:var(--encre);
  padding:22px 26px 16px; border-radius:3px; transform:rotate(-.6deg);
  background:linear-gradient(175deg,#FFFDF4,#F4ECD4);
  box-shadow:0 14px 32px rgba(0,0,0,.5); }
.imp-carte::before{ content:""; position:absolute; top:-9px; left:50%;
  width:20px; height:20px; margin-left:-10px; border-radius:50%;
  background:#B02A20; box-shadow:inset 0 2px 5px rgba(255,255,255,.35); }
.imp-entete{ font-family:"Special Elite",monospace; font-size:12px;
  letter-spacing:.3em; color:#6B6257; text-align:center; }
.imp-carte h3{ font-family:"Bebas Neue",sans-serif; font-size:27px;
  letter-spacing:.04em; margin:6px 0 4px; color:#2B2620; }
.imp-montant{ font-family:"Bebas Neue",sans-serif; font-size:30px;
  color:#A93226; }
.imp-reponse{ font-family:"Caveat",cursive; font-size:21px;
  color:#3A352B; margin-top:6px; }
/* Le guide : le mode d'emploi du jeu, une grande fiche épinglée.
   Chaque pas de la marche à suivre y est numéroté, en langage
   simple, pour que personne ne devine comment jouer. */
.guide-fiche{ position:relative; margin-top:20px; color:var(--encre);
  padding:26px 30px 20px; border-radius:3px;
  background:linear-gradient(175deg,#FDFBF4,#F1EAD6);
  box-shadow:0 18px 40px rgba(0,0,0,.55); }
.guide-fiche::before{ content:""; position:absolute; top:-9px;
  left:50%; width:20px; height:20px; margin-left:-10px;
  border-radius:50%; background:#0A0A0E;
  box-shadow:inset 0 2px 5px rgba(255,255,255,.35); }
.guide-fiche .mention{ font-family:"Special Elite",monospace;
  font-size:12px; letter-spacing:.3em; color:#6B6257;
  text-align:center; }
.guide-fiche h2{ font-family:"Bebas Neue",sans-serif; font-weight:400;
  font-size:40px; letter-spacing:.03em; text-align:center;
  margin:6px 0 2px; color:var(--encre); }
.guide-fiche .intro{ text-align:center; font-size:15px; color:#3A352B;
  max-width:62ch; margin:0 auto; }
.guide-etape{ display:grid; grid-template-columns:52px 1fr; gap:14px;
  padding:14px 0; border-bottom:1.5px dashed rgba(42,38,32,.25); }
.guide-etape:last-child{ border-bottom:none; }
.guide-num{ font-family:"Bebas Neue",sans-serif; font-size:26px;
  color:#FFF7E0; background:#A93226; border-radius:50%;
  width:44px; height:44px; line-height:44px; text-align:center;
  box-shadow:0 4px 10px rgba(0,0,0,.3); }
.guide-etape h3{ font-family:"Bebas Neue",sans-serif; font-weight:400;
  font-size:24px; letter-spacing:.03em; margin:6px 0 4px;
  color:var(--encre); }
.guide-etape p{ font-size:14.5px; color:#3A352B; margin:0;
  max-width:78ch; }
.guide-etape p b{ color:var(--encre); }
/* S1 : la fiche du cas épinglée, une carte d'identité du personnage.
   En-tête officiel à la machine à écrire, champs en formulaire,
   talon d'argent détachable en pointillés, tampons atout et
   handicap, et le mot du coloc en papier bleu à côté. */
.s1-fiche{ position:relative; margin-top:20px; color:var(--encre);
  border-radius:8px; padding:0 0 18px; overflow:hidden;
  background:linear-gradient(168deg,#FDFDF8,#EFEAD8);
  border:2.5px solid #2B3440;
  box-shadow:0 20px 44px rgba(0,0,0,.55); transform:rotate(-.3deg); }
.s1-fiche .bande{ background:#2B3440; color:#F5F2EA;
  font-family:"Special Elite",monospace; font-size:12px;
  letter-spacing:.22em; padding:10px 18px; display:flex;
  justify-content:space-between; gap:10px; flex-wrap:wrap; }
.s1-fiche .corps{ padding:18px 24px 0; display:grid;
  grid-template-columns:150px 1fr; gap:20px; }
.s1-photo{ border:2px solid #2B3440; border-radius:4px;
  background:repeating-linear-gradient(45deg,#E8E2CE 0 10px,
    #DFD7BE 10px 20px); min-height:170px; display:flex;
  flex-direction:column; align-items:center; justify-content:center;
  gap:2px; padding:10px 6px; text-align:center; }
.s1-photo .initiale{ font-family:"Bebas Neue",sans-serif;
  font-size:64px; line-height:1; color:#2B3440; }
.s1-photo .qui{ font-family:"Caveat",cursive; font-size:24px;
  font-weight:700; color:#2B3440; }
.s1-photo .num{ font-family:"Special Elite",monospace;
  font-size:12px; letter-spacing:.14em; color:#6B6257; }
.s1-champs{ display:grid; grid-template-columns:1fr 1fr;
  gap:10px 22px; align-content:start; }
.s1-champ .etiquette{ font-family:"Special Elite",monospace;
  font-size:11px; letter-spacing:.16em; color:#6B6257; }
.s1-champ .valeur-champ{ font-size:16.5px; font-weight:600;
  color:var(--encre); border-bottom:1.5px dotted rgba(42,38,32,.45);
  padding-bottom:2px; }
.s1-champ.plein{ grid-column:1 / -1; }
.s1-champ.plein .valeur-champ{ font-weight:400; font-size:15px; }
.s1-tampon-pige{ position:absolute; top:52px; right:16px;
  transform:rotate(9deg); border:3px double #A93226; color:#A93226;
  font-family:"Special Elite",monospace; font-size:13px;
  letter-spacing:.18em; padding:5px 10px; border-radius:4px;
  background:rgba(253,253,248,.55); }
.s1-tampon-lu{ position:absolute; bottom:16px; right:18px;
  transform:rotate(-8deg); border:3px double var(--vert);
  color:var(--vert); font-family:"Special Elite",monospace;
  font-size:14px; letter-spacing:.16em; padding:5px 12px;
  border-radius:4px; background:rgba(253,253,248,.6); }
.s1-talon{ margin:18px 24px 0; border-top:2.5px dashed
  rgba(42,38,32,.4); padding-top:14px; }
.s1-talon .titre-talon{ font-family:"Special Elite",monospace;
  font-size:12px; letter-spacing:.24em; color:#6B6257;
  text-align:center; margin-bottom:8px; }
.s1-talon .ligne{ display:flex; justify-content:space-between;
  gap:14px; padding:5px 0; border-bottom:1px solid
  rgba(42,38,32,.14); color:#3A352B; font-size:15px; }
.s1-talon .ligne .valeur{ font-weight:700; color:var(--encre);
  font-variant-numeric:tabular-nums; }
.s1-talon .ligne.total{ border-bottom:2.5px solid #A93226;
  font-size:16.5px; }
.s1-talon .ligne.total .valeur{ color:#A93226; }
.s1-tags{ display:grid; grid-template-columns:1fr 1fr; gap:16px;
  margin:18px 24px 0; }
.s1-tag{ border-radius:3px; padding:14px 16px 12px;
  box-shadow:0 10px 24px rgba(0,0,0,.35); font-size:14.5px;
  color:#2B2620; }
.s1-tag .titre-tag{ font-family:"Special Elite",monospace;
  font-size:12px; letter-spacing:.22em; margin-bottom:6px; }
.s1-tag.atout{ background:linear-gradient(170deg,#DDEBD2,#CBE0BC);
  transform:rotate(-.8deg); }
.s1-tag.atout .titre-tag{ color:#2E6B2E; }
.s1-tag.handicap{ background:linear-gradient(170deg,#F6DCD2,#EFC9B8);
  transform:rotate(.8deg); }
.s1-tag.handicap .titre-tag{ color:#A93226; }
.s1-coloc{ position:relative; margin-top:18px; color:#1E2A38;
  border-radius:3px; padding:20px 24px 16px;
  background:linear-gradient(170deg,#DCE9F5,#C4D9EE);
  box-shadow:0 16px 36px rgba(0,0,0,.5); transform:rotate(.4deg); }
.s1-coloc::before{ content:""; position:absolute; top:-9px; left:50%;
  width:20px; height:20px; margin-left:-10px; border-radius:50%;
  background:#0A0A0E; box-shadow:inset 0 2px 5px rgba(255,255,255,.35); }
.s1-coloc h3{ font-family:"Caveat",cursive; font-size:32px;
  font-weight:700; margin:0 0 2px; color:#1E2A38; }
.s1-coloc .desc{ font-size:14.5px; color:#33475E; }
.s1-coloc .ligne{ display:flex; justify-content:space-between;
  gap:14px; padding:5px 0; border-bottom:1px solid
  rgba(30,42,56,.18); font-size:15px; color:#22334A; }
.s1-coloc .ligne .valeur{ font-weight:700; color:#1E2A38; }
.s1-coloc .son-handicap{ margin-top:10px; font-size:14.5px; }
/* Les visages des cas (portraits illustrés) */
.s1-photo img.visage{ width:100%; height:118px; object-fit:cover;
  object-position:top center; border-radius:2px; display:block;
  margin-bottom:5px; }
.insc-visage{ float:right; width:96px; height:96px; object-fit:cover;
  object-position:top center; border-radius:4px;
  border:2px solid rgba(255,255,255,.25); margin:2px 0 8px 14px; }
.pf-polaroid img.pf-photo-img{ width:100%; height:118px;
  object-fit:cover; object-position:top center; display:block; }
.vie-attente{ background:#FFFFFF; color:var(--encre); padding:19px 21px;
  border-left:6px solid var(--jaune); border-radius:4px; margin-top:18px;
  box-shadow:0 14px 30px rgba(0,0,0,.45); font-size:15px; }
.vie-suite{ background:#2B2F3A; border:1.5px solid #454B5C;
  border-left:6px solid var(--jaune); color:var(--texte);
  padding:21px 23px; margin-top:26px; border-radius:6px;
  box-shadow:0 16px 34px rgba(0,0,0,.4); }
.vie-suite h2{ font-family:"Bebas Neue",sans-serif; font-weight:400;
  font-size:29px; letter-spacing:.04em; color:var(--texte); margin:0; }
.vie-suite div{ color:#E7EAF0; margin-top:4px; font-size:15px; }
.note-crayon{ font-family:"Caveat",cursive; font-size:21px; font-weight:600;
  color:#EDE4C8; text-align:center; margin:24px 0 4px;
  transform:rotate(-1deg); }
/* Le cadran : panneau de contrôle du frigo, sombre et émaillé, où
   l'élève règle son prochain mois (heures, épicerie, électricité). */
.st-key-vie_reglages{ position:relative; margin-top:28px;
  padding:52px 28px 20px; border-radius:14px; color:#E8EEF2;
  background:linear-gradient(150deg,#2E3442,#171B23);
  border:1.5px solid #454B5C;
  box-shadow:0 18px 38px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.12); }
.st-key-vie_reglages::before{ content:"ARCTIQUE · PANNEAU DE CONTRÔLE";
  position:absolute; top:0; left:0; right:0; height:30px;
  border-radius:14px 14px 0 0; background:#0D1114;
  font-family:"Special Elite",monospace; font-size:11.5px;
  letter-spacing:.26em; color:#9FB6C4; line-height:30px;
  padding-left:18px; }
.st-key-vie_reglages .vie-objet-mention{ color:#9FB6C4; }
.st-key-vie_reglages .ligne{ color:#E8EEF2;
  border-bottom:1px dashed #454B5C; }
.st-key-vie_reglages .ligne .valeur{ color:#FFD94D; font-weight:700; }
.st-key-vie_reglages .vie-objet-titre{ color:#F5F2EA; }
.st-key-vie_reglages .vie-texte{ color:#C9CEDA; }
.st-key-vie_reglages [data-testid="stWidgetLabel"] p{
  color:var(--jaune) !important; font-family:"Special Elite",monospace;
  letter-spacing:.1em; }
.st-key-vie_reglages .stRadio label span{ color:#E8EEF2 !important; }
.vie-projection{ background:var(--jaune); color:var(--encre);
  border-radius:8px; padding:12px 16px; margin-top:14px; font-size:15px;
  box-shadow:0 8px 18px rgba(0,0,0,.3); }
.vie-projection div, .vie-projection b{ color:var(--encre); }

/* La console du prof : un vrai panneau de contrôle posé sur le mur.
   Plaque sombre, modules enfoncés, voyants d'état, tuiles de lecture. */
.st-key-console_panneau{
  background:linear-gradient(180deg,#272C38,#1B1F28);
  border:1.5px solid #3D4457; border-radius:20px;
  padding:26px 30px 30px; margin-top:6px;
  box-shadow:0 30px 60px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.07);
}
.console-tete{ display:flex; align-items:center; gap:16px;
  border-bottom:2px solid #3D4457; padding-bottom:16px; margin-bottom:20px; }
.console-titre{ font-family:"Bebas Neue",sans-serif; font-size:42px;
  letter-spacing:.05em; color:var(--texte); line-height:.95; }
.console-sous{ color:var(--gris); font-size:13.5px; margin-top:2px; }
.led{ width:11px; height:11px; border-radius:50%; display:inline-block;
  flex:none; position:relative; top:1px; }
.led.vert{ background:#2BD576; box-shadow:0 0 10px #2BD576; }
.led.rouge{ background:#FF5A4E; box-shadow:0 0 10px #FF5A4E; }
.led.orange{ background:#FFB020; box-shadow:0 0 10px #FFB020; }
.led.gris{ background:#6B7280; box-shadow:none; }
.led.gros{ width:16px; height:16px; }
.st-key-console_panneau [data-baseweb="tab-list"]{
  background:#14171E; border:1px solid #343B4C; border-radius:12px;
  padding:6px; gap:6px; }
.st-key-console_panneau [data-baseweb="tab"]{
  border-radius:8px; color:var(--gris); font-weight:700; padding:8px 14px; }
.st-key-console_panneau [data-baseweb="tab"][aria-selected="true"]{
  background:#2E3442; color:var(--jaune); }
.st-key-console_panneau [data-baseweb="tab-highlight"]{
  background-color:var(--jaune) !important; }
.st-key-console_panneau [data-baseweb="tab-border"]{ display:none; }
.mod-head{ display:flex; align-items:center; gap:11px; margin-bottom:12px; }
.mod-titre{ font-family:"Bebas Neue",sans-serif; font-size:24px;
  letter-spacing:.07em; color:var(--texte); }
.mod-aide{ color:var(--gris); font-size:13px; margin:-6px 0 12px; }
.st-key-mod_alertes, .st-key-mod_classe, .st-key-mod_fiche,
.st-key-mod_cartes, .st-key-mod_gel, .st-key-mod_mdp,
.st-key-mod_imp, .st-key-mod_evt, .st-key-mod_corr,
.st-key-mod_temps, .st-key-mod_classement, .st-key-mod_journal{
  background:#20242E; border:1px solid #343B4C; border-radius:14px;
  padding:18px 20px 20px; margin-top:18px;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.04); }
.tuile{ background:#14171E; border:1px solid #343B4C; border-radius:14px;
  padding:14px 18px 12px; }
.tuile .n{ font-family:"Bebas Neue",sans-serif; font-size:40px;
  line-height:1; color:var(--texte); }
.tuile .l{ color:var(--gris); font-size:12px; font-weight:700;
  text-transform:uppercase; letter-spacing:.09em; margin-top:5px; }
.tuile.jaune .n{ color:var(--jaune); }
.tuile.alerte .n{ color:#FF7A59; }
.alerte-ligne{ display:flex; align-items:baseline; gap:11px;
  padding:7px 0; border-bottom:1px dashed #343B4C; font-size:15px; }
.alerte-ligne:last-child{ border-bottom:none; }

@media (max-width:980px){
  .pf-grille{ grid-template-columns:1fr; grid-template-areas:"solde" "calendrier" "croquis" "liste" "coloc" "epicerie" "energuide" "vide"; }
  .pf-congelo{ flex-wrap:wrap; }
  .pf-clezone{ padding-right:0; }
}
</style>
"""
CSS = CSS.replace("__FOND_CUISINE__", FOND_CUISINE_JPG_B64)
st.markdown(CSS, unsafe_allow_html=True)

# ------------------------------------------------------- base de données
@st.cache_resource
def init_db():
    """Crée les tables appart2_ si la connexion Postgres est configurée.

    Même patron que la simulation boursière. Sans secrets (test local),
    l'étape est sautée et le magasin mémoire prend le relais.
    """
    try:
        from sqlalchemy import text
        conn = st.connection("postgres", type="sql")
        with conn.session as session:
            for instruction in donnees.SQL_CREATION:
                session.execute(text(instruction))
            session.commit()
    except Exception:
        pass


@st.cache_resource
def obtenir_magasin():
    config = {}
    try:
        config = {
            "APPART2_SUPABASE_URL": st.secrets.get("APPART2_SUPABASE_URL"),
            "APPART2_SUPABASE_KEY": st.secrets.get("APPART2_SUPABASE_KEY"),
        }
    except Exception:
        config = {}
    return donnees.creer_magasin(config)


init_db()
MAGASIN = obtenir_magasin()
# Le magasin est mis en cache par processus : après un déploiement qui
# ajoute des méthodes au magasin, l'ancienne instance survit au
# rechargement du module. Si une méthode récente manque, on vide le
# cache et on recrée le magasin à partir du code à jour.
if not hasattr(MAGASIN, "comptes_du_groupe"):
    obtenir_magasin.clear()
    MAGASIN = obtenir_magasin()
PROFILS = {int(p["numero"]): p for p in donnees.charger_profils()}

# ------------------------------------------------------------------- utilitaires
def fmt_montant(valeur, signe=False):
    """2 100,00 $ : format français simple. Avec signe : +2 100,00 $."""
    texte = f"{abs(float(valeur)):,.2f}".replace(",", " ").replace(".", ",") + " $"
    if signe:
        return ("+" if float(valeur) >= 0 else "−") + texte
    return texte


@st.cache_data(show_spinner=False)
def _visage_uri(numero):
    """Le portrait illustré d'un cas, en URI de données pour
    l'insérer dans le HTML. Source : le module visages_data (les
    images voyagent en base64, l'outil de poussée GitHub ne
    transporte que du texte) ; repli sur le fichier visages/cas-XX
    en local. None si absent : l'interface retombe sur l'initiale."""
    try:
        import visages_data
        code = visages_data.VISAGES_B64.get(int(numero))
        if not code:
            # Après un déploiement, le processus en ligne peut garder
            # l'ancien module en mémoire (piège vécu le 28 nov. 2026 :
            # le cas 31 existait dans le fichier, pas dans le module
            # chargé). Un rechargement suffit à le rafraîchir.
            import importlib
            importlib.reload(visages_data)
            code = visages_data.VISAGES_B64.get(int(numero))
        if code:
            return "data:image/webp;base64," + code
    except Exception:
        pass
    chemin = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "visages",
        f"cas-{int(numero):02d}.webp")
    try:
        with open(chemin, "rb") as fichier:
            return ("data:image/webp;base64,"
                    + base64.b64encode(fichier.read()).decode())
    except OSError:
        return None


def aller(page):
    st.session_state["page"] = page
    # La page est aussi préparée pour le cookie « appart2_page » : après
    # un rafraîchissement, l'élève revient sur la page où il était, pas
    # à l'accueil (demande de Mathieu, 28 oct. 2026). Dépôt différé au
    # début de l'exécution suivante, comme le jeton de session.
    st.session_state["_page_a_deposer"] = page
    st.rerun()


NOM_COOKIE_JETON = "appart2_jeton"
NOM_COOKIE_PAGE = "appart2_page"
PAGES_CONNUES = {"accueil", "vie", "score", "imprevus", "sections", "console",
                 "guide", "s1", "s2", "s3", "s4", "s5", "s6", "s7"}


def deconnecter():
    st.session_state["_cookie_a_supprimer"] = True
    identifiant = st.session_state.get("identifiant")
    if identifiant:
        donnees.revoquer_jeton_session(MAGASIN, identifiant)
    for cle in ("identifiant", "compte", "page", "console_ok",
                "_annonces_montre", "_nouveaux_mouvements"):
        st.session_state.pop(cle, None)
    st.rerun()


def ouvrir_session(identifiant):
    """Ouvre la session de l'élève et prépare son jeton de session
    persistante (cookie de 90 jours) : un rafraîchissement de la page
    ne le déconnecte plus. Le jeton est seulement PRÉPARÉ ici ; main()
    le dépose dans le cookie au début de l'exécution suivante, parce
    qu'un st.rerun() immédiat jetterait le composant d'écriture avant
    que le navigateur ait enregistré le cookie (constaté en test).
    Le jeton dans l'adresse a été abandonné le 28 oct. 2026 : sur
    Streamlit Cloud, l'application ne reçoit pas les paramètres de
    l'adresse après un vrai rechargement (vérifié en production)."""
    st.session_state["identifiant"] = identifiant
    st.session_state["page"] = "accueil"
    # Connexion fraîche par mot de passe : on repart de l'accueil, et le
    # cookie de page est écrasé pour ne pas restaurer la page d'un autre
    # compte sur le même navigateur.
    st.session_state["_page_a_deposer"] = "accueil"
    jeton = donnees.nouveau_jeton_session(MAGASIN, identifiant)
    if jeton:
        st.session_state["_jeton_a_deposer"] = jeton
    try:
        donnees.journaliser_connexion(MAGASIN, identifiant,
                                      "mot de passe")
    except Exception:
        pass  # le journal ne bloque jamais une connexion


def _traiter_cookie_en_attente(cm):
    """Au début de chaque exécution, avant toute restauration : supprime
    le cookie si une déconnexion l'a demandé (ce qui le retire aussi du
    relevé local du gestionnaire), puis dépose le jeton en attente."""
    if cm is None:
        return
    if st.session_state.pop("_cookie_a_supprimer", False):
        for nom_cookie in (NOM_COOKIE_JETON, NOM_COOKIE_PAGE):
            try:
                cm.delete(nom_cookie)
            except Exception:
                pass
    jeton = st.session_state.pop("_jeton_a_deposer", None)
    if jeton:
        try:
            cm.set(NOM_COOKIE_JETON, jeton,
                   expires_at=datetime.datetime.now()
                   + datetime.timedelta(days=90),
                   max_age=90 * 24 * 3600)
        except Exception:
            pass
    page = st.session_state.pop("_page_a_deposer", None)
    if page in PAGES_CONNUES:
        try:
            cm.set(NOM_COOKIE_PAGE, page,
                   expires_at=datetime.datetime.now()
                   + datetime.timedelta(days=90),
                   max_age=90 * 24 * 3600)
        except Exception:
            pass


def restaurer_session(cm):
    """Si le cookie du navigateur porte un jeton valide, rouvre le
    dossier sans redemander le mot de passe (rafraîchissement, retour
    sur la page). Le jeton est révoqué à la déconnexion et à chaque
    réinitialisation du mot de passe par le prof."""
    if st.session_state.get("identifiant"):
        return
    jeton = None
    if cm is not None:
        try:
            jeton = cm.get(NOM_COOKIE_JETON)
        except Exception:
            jeton = None
    if jeton:
        identifiant = donnees.identifiant_par_jeton(MAGASIN, jeton)
        if identifiant:
            st.session_state["identifiant"] = identifiant
            try:
                donnees.journaliser_connexion(MAGASIN, identifiant,
                                              "session")
            except Exception:
                pass  # le journal ne bloque jamais une connexion
            # Restaurer aussi la page où l'élève était (cookie de page),
            # pas seulement sa session : un rafraîchissement le ramène
            # à sa section, jamais à l'accueil par défaut.
            page = None
            try:
                page = cm.get(NOM_COOKIE_PAGE)
            except Exception:
                page = None
            st.session_state["page"] = page if page in PAGES_CONNUES else "accueil"


def entete_marque(sous_titre):
    st.markdown(
        "<div class='pf-lampe'><div class='fil'></div><div class='abat'></div>"
        "<div class='ampoule'></div></div>"
        f"<div class='marque'>PARTIR EN <span>APPART!</span></div>"
        f"<div class='sous'>{sous_titre}</div>",
        unsafe_allow_html=True)


SVG_POLAROID = (
    "<svg viewBox='0 0 156 96' width='100%' height='auto' aria-label='Photo de l immeuble'>"
    "<defs><linearGradient id='pfciel' x1='0' y1='0' x2='0' y2='1'>"
    "<stop offset='0' stop-color='#A8CCE8'/><stop offset='1' stop-color='#D8EAF5'/></linearGradient></defs>"
    "<rect x='0' y='0' width='156' height='96' fill='url(#pfciel)'/>"
    "<circle cx='133' cy='17' r='10' fill='#FFD23F'/>"
    "<rect x='16' y='24' width='68' height='72' fill='#8A8172'/>"
    "<g fill='#FFF3A6'><rect x='24' y='36' width='10' height='10'/><rect x='42' y='36' width='10' height='10'/>"
    "<rect x='60' y='36' width='10' height='10'/><rect x='24' y='54' width='10' height='10'/>"
    "<rect x='42' y='54' width='10' height='10'/><rect x='60' y='54' width='10' height='10'/>"
    "<rect x='24' y='72' width='10' height='10'/><rect x='42' y='72' width='10' height='10'/></g>"
    "<g><rect x='97' y='58' width='3' height='26' fill='#6E6759'/>"
    "<rect x='88' y='44' width='22' height='15' fill='#FFFFFF' stroke='#D93A2B' stroke-width='1.6'/>"
    "<text x='99' y='55' font-family='Bebas Neue, sans-serif' font-size='8.5' fill='#D93A2B' text-anchor='middle'>À LOUER</text></g>"
    "<rect x='118' y='68' width='20' height='15' fill='#B07B4F'/><rect x='136' y='72' width='15' height='11' fill='#C98F5F'/>"
    "<rect x='0' y='90' width='156' height='6' fill='#7A9A5B'/></svg>")

SVG_CLE = (
    "<svg class='pf-cle' width='48' height='64' viewBox='0 0 52 70' aria-label='Ta clé'>"
    "<defs><linearGradient id='pfor' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#E8C95A'/><stop offset='.55' stop-color='#C9A227'/>"
    "<stop offset='1' stop-color='#9A7B1A'/></linearGradient></defs>"
    "<circle cx='17' cy='15' r='10.5' fill='none' stroke='url(#pfor)' stroke-width='5.5'/>"
    "<rect x='14.5' y='24' width='5' height='32' fill='url(#pfor)'/>"
    "<rect x='19.5' y='43' width='8.5' height='4.5' fill='url(#pfor)'/>"
    "<rect x='19.5' y='51' width='6.5' height='4.5' fill='url(#pfor)'/>"
    "<g transform='rotate(14 38 34)'><rect x='29' y='22' width='19' height='25' rx='4' fill='#2E7CD6'/>"
    "<circle cx='38.5' cy='27.5' r='2.4' fill='#E9E3D2'/>"
    "<text x='38.5' y='41' font-family='Caveat, cursive' font-size='11.5' font-weight='700' fill='#FFFFFF' text-anchor='middle'>402</text></g></svg>")


def bandeau_frigo(plaque, legende_cle):
    """Le haut de la porte : lettres aimantées, polaroid, clé. Sur l'accès
    comme sur l'accueil, c'est la signature de l'univers."""
    lettres = "".join(
        f"<span class='pf-lettre pf-l{i}'>{c}</span>"
        for i, c in enumerate("APPART!", start=1))
    st.markdown(
        "<div class='pf-porte' style='margin-top:14px;'><div class='pf-congelo'>"
        "<div class='pf-marque'>ARCTIQUE</div>"
        f"<div><div class='pf-lettres'>{lettres}</div>"
        f"<div style='margin-top:9px;'><span class='pf-plaque'>{plaque}</span></div></div>"
        f"<div class='pf-polaroid'>{SVG_POLAROID}"
        "<div class='legende'>Le jour des clés!</div></div>"
        f"<div class='pf-clezone'><div class='pf-crochet'></div>{SVG_CLE}"
        f"<div class='pf-cle-legende'>{legende_cle}</div></div>"
        "</div></div>",
        unsafe_allow_html=True)


AIDES_ETAPES = {
    "S1": "Lis ton profil en entier : tes revenus, ton atout, ton handicap et ton coloc.",
    "S2": "Compare 3 annonces de 4 et demi à Trois-Rivières.",
    "S3": "Choisis un niveau pour chaque élément, entre 1 800 $ et 2 750 $ (ta part), puis explique tes 3 concessions.",
    "S4": "Choisis tes forfaits et fais ton calcul d'électricité.",
    "S5": "Planifie ton transport et ta semaine d'épicerie.",
    "S6": "Ton budget, assemblé par l'application : identifie ton plus gros poste et ajuste si tu es déficitaire.",
    "S7": "Raconte ce que ton premier appartement t'a appris.",
}

# ------------------------------------------------------------- écrans publics
def ecran_acces():
    entete_marque("Ton premier appartement, pour vrai. Trois-Rivières, en colocation.")
    bandeau_frigo("BIENVENUE · TON PREMIER APPART",
                  "Ta clé arrive<br>à la fin de la S2")
    choix = st.session_state.get("ecran_acces", "connexion")
    with st.container(key="acces_bar"):
        col_conn, col_insc = st.columns(2)
        with col_conn:
            if st.button("Je me connecte", key="acces_conn",
                         type="primary" if choix == "connexion" else "secondary",
                         use_container_width=True):
                st.session_state["ecran_acces"] = "connexion"
                st.rerun()
        with col_insc:
            if st.button("Je m'inscris (première fois)", key="acces_insc",
                         type="primary" if choix == "inscription" else "secondary",
                         use_container_width=True):
                st.session_state["ecran_acces"] = "inscription"
                st.rerun()
    with st.container(key="acces_zone"):
        if choix == "inscription":
            formulaire_inscription()
        else:
            formulaire_connexion()


def formulaire_inscription():
    st.subheader("Inscription")
    st.write("Inscris-toi avec le cas que tu as pigé en classe. "
             "Choisis un mot de passe que tu vas retenir : sans lui, "
             "tu ne pourras pas rouvrir ton dossier.")
    prenom = st.text_input("Ton prénom", key="insc_prenom")
    nom = st.text_input("Ton nom de famille", key="insc_nom")
    # Aucune valeur par défaut, ni pour le groupe ni pour le cas
    # (audit de l'élève perdu, 31 oct. 2026) : un menu pré-rempli
    # inscrivait l'élève distrait dans le mauvais groupe ou avec le
    # mauvais cas pour tout le projet, en silence. Il doit choisir
    # lui-même, puis voir son cas avant de confirmer.
    groupe = st.selectbox("Ton groupe", donnees.GROUPES, index=None,
                          placeholder="Choisis ton groupe",
                          key="insc_groupe")
    # Les numéros déjà pris DANS CE GROUPE disparaissent du menu
    # (demande de Mathieu, 28 nov. 2026) : aucun doublon possible,
    # et l'élève ne découvre pas un refus après avoir tout rempli.
    # Le refus côté données (donnees.inscrire) reste en deuxième
    # ligne de défense.
    if groupe is None:
        cas_disponibles = sorted(PROFILS)
    else:
        pris = {int(c["cas_numero"])
                for c in MAGASIN.comptes_du_groupe(groupe)}
        cas_disponibles = [n for n in sorted(PROFILS)
                           if n not in pris]
    if groupe is not None and not cas_disponibles:
        st.error("Tous les profils de ton groupe sont déjà pris. "
                 "Parle à ton enseignant.")
        cas = None
    else:
        cas = st.selectbox("Le numéro de ton cas pigé en classe",
                           cas_disponibles, index=None,
                           placeholder="Choisis le numéro de ton cas",
                           key="insc_cas")
        if groupe is not None:
            st.caption("Tu ne trouves pas ton numéro ? Il est "
                       "peut-être déjà pris dans ton groupe, ou ce "
                       "n'est pas le bon groupe.")
    if cas is None:
        st.markdown(
            "<div class='carte'><h2>Ton cas va paraître ici</h2>"
            "<div class='aide'>Choisis le numéro du cas que tu as "
            "pigé en classe : le personnage va s'afficher pour que "
            "tu vérifies que c'est le bon avant de créer ton "
            "compte.</div></div>",
            unsafe_allow_html=True)
        st.caption("Choisis ton cas pour pouvoir confirmer que "
                   "c'est le bon.")
        confirme = False
        st.checkbox("C'est bien mon cas.", key="insc_confirme",
                    disabled=True)
    else:
        profil = PROFILS[int(cas)]
        uri_cas = _visage_uri(profil["numero"])
        st.markdown(
            "<div class='carte'>"
            + (f"<img class='insc-visage' src='{uri_cas}' "
               f"alt='Portrait de {profil['prenom']}'>" if uri_cas else "")
            + "<h2>Ton cas : " + profil["prenom"] + "</h2>"
            "<div class='aide'>" + profil["situation_detail"] + "</div>"
            "<div>C'est le cas numéro " + str(profil["numero"]) +
            ". Si ce n'est pas ton cas, change le numéro ci-dessus.</div></div>",
            unsafe_allow_html=True)
        confirme = st.checkbox("C'est bien mon cas.", key="insc_confirme")
    mot_de_passe = st.text_input(
        "Choisis un mot de passe (au moins 6 caractères)",
        type="password", key="insc_mdp", autocomplete="new-password")
    if mot_de_passe:
        st.caption(f"{len(mot_de_passe)} caractères saisis. "
                   "Ne dis ton mot de passe à personne.")
    else:
        st.caption("Ne dis ton mot de passe à personne.")
    confirmation = st.text_input(
        "Écris ton mot de passe une deuxième fois",
        type="password", key="insc_mdp2", autocomplete="new-password")
    if not confirme:
        st.caption("Le bouton reste fermé tant que tu n'as pas "
                   "choisi ton cas et coché « C'est bien mon cas » "
                   "plus haut.")
    if st.button("Créer mon compte", type="primary", disabled=not confirme):
        res = donnees.inscrire(MAGASIN, prenom, nom, groupe, cas,
                               mot_de_passe, confirmation)
        if res["ok"]:
            ouvrir_session(res["identifiant"])
            st.success(res["message"])
            st.rerun()
        else:
            st.error(res["message"])


def formulaire_connexion():
    st.subheader("Connexion")
    st.write("Entre ton nom et ton mot de passe pour rouvrir ton dossier, "
             "là où tu l'avais laissé.")
    prenom = st.text_input("Ton prénom", key="conn_prenom")
    nom = st.text_input("Ton nom de famille", key="conn_nom")
    mot_de_passe = st.text_input("Ton mot de passe",
                                 type="password", key="conn_mdp")
    if st.button("Ouvrir mon dossier", type="primary"):
        res = donnees.connecter(MAGASIN, prenom, nom, mot_de_passe)
        if res["ok"]:
            ouvrir_session(res["compte"]["identifiant"])
            st.success(res["message"])
            st.rerun()
        else:
            st.error(res["message"])


# ------------------------------------------------------------- écrans élève
def barre_navigation(page):
    onglets = [("accueil", "Accueil"),
               ("sections", "Mes sections S1 à S7"),
               ("guide", "Guide")]
    actif = "sections" if page in ("s1", "s2", "s3", "s4", "s5",
                                   "s6", "s7") else page
    with st.container(key="nav_bar"):
        cols = st.columns([1.1, 1.9, 0.9, 1.5])
        for col, (code, nom) in zip(cols, onglets):
            with col:
                if st.button(nom, key=f"nav_{code}",
                             type="primary" if code == actif else "secondary",
                             use_container_width=True):
                    if code != actif:
                        aller(code)
        with cols[3]:
            if st.button("Me déconnecter", key="nav_deco",
                         use_container_width=True):
                deconnecter()


def entete_eleve(compte, profil):
    entete_marque("Ton premier appartement, pour vrai. "
                  f"Trois-Rivières, en colocation avec {profil['coloc']['prenom']}.")
    st.markdown(
        "<div class='puces'>"
        f"<div class='puce'>{compte['nom_affiche']} · <b>Cas {compte['cas_numero']} : {profil['prenom']}</b></div>"
        f"<div class='puce'>Groupe {compte['groupe']}</div>"
        "</div>",
        unsafe_allow_html=True)


def html_liste_sections(dossier):
    courante = donnees.section_courante(dossier)
    progression = dossier.get("progression", {})
    morceaux = []
    for code, nom in donnees.SECTIONS:
        etat = progression.get(code, "a_faire")
        if etat == "fait":
            classe = "fait"
        elif code == courante:
            classe = "encours"
        else:
            classe = ""
        morceaux.append(
            f"<li class='{classe}'><span class='case'></span>"
            f"<span class='nom'>{code} · {nom}</span></li>")
    return "".join(morceaux)


def _reste_a_faire(dossier, profil):
    """La section courante et ce qu'il y reste à faire : le guidage
    permanent de la refonte (décision du 27 novembre 2026)."""
    courante = donnees.section_courante(dossier)
    if not courante:
        return None, []
    if courante == "S1":
        return courante, ["Lis ton profil en entier, puis termine "
                          "la section."]
    if courante == "S2":
        return courante, donnees.s2_manquants(donnees.obtenir_s2(dossier))
    if courante == "S3":
        return courante, donnees.s3_manquants(donnees.obtenir_s3(dossier))
    if courante == "S4":
        return courante, donnees.s4_manquants(donnees.obtenir_s4(dossier))
    if courante == "S5":
        return courante, donnees.s5_manquants(donnees.obtenir_s5(dossier))
    if courante == "S6":
        s6 = donnees.obtenir_s6(dossier)
        budget = donnees.budget_mensuel(dossier, profil)
        return courante, donnees.s6_manquants(s6, budget)
    return courante, donnees.s7_manquants(donnees.obtenir_s7(dossier))


def html_porte_accueil(compte, dossier, profil):
    """La porte de frigo de l'accueil, remplie avec les vraies données
    de l'élève : son épargne de départ, son coloc, ses sections et
    ce qu'il lui reste à faire."""
    coloc = profil["coloc"]
    progression = dossier.get("progression", {})
    lettres = "".join(
        f"<span class='pf-lettre pf-l{i}'>{c}</span>"
        for i, c in enumerate("APPART!", start=1))
    nb_faites = sum(1 for c, _ in donnees.SECTIONS
                    if progression.get(c) == "fait")
    sections_html = "".join(
        "<div class='rangee'><span>"
        + ("✓ " if progression.get(code) == "fait" else "")
        + f"{code} · {nom}</span></div>"
        for code, nom in donnees.SECTIONS)
    courante, reste = _reste_a_faire(dossier, profil)
    if courante:
        reste_html = (
            f"<div class='titre'>CE QU'IL TE RESTE À FAIRE · {courante}</div>"
            + "".join(f"<div class='txt'>· {html.escape(r)}</div>"
                      for r in reste[:3])
            + (f"<div class='txt'>· et {len(reste) - 3} autre"
               f"{'s' if len(reste) - 3 > 1 else ''} chose"
               f"{'s' if len(reste) - 3 > 1 else ''} (détail dans "
               "la section)</div>" if len(reste) > 3 else ""))
    else:
        reste_html = ("<div class='titre'>CE QU'IL TE RESTE À FAIRE</div>"
                      "<div class='txt'>Tout est terminé. "
                      "Beau travail!</div>")
    coloc_html = (
        "<div class='pf-papier pf-coloc'>"
        "<div class='pf-aimant pf-ableu'></div>"
        f"<div class='main'>{coloc['description']}</div>"
        f"<div class='sig'>- {coloc['prenom']}, ton coloc</div>"
        "<div class='cafe'></div></div>")
    croquis = (
        "<svg viewBox='0 0 320 168' width='100%' height='auto' aria-label='Croquis de l appartement'>"
        "<g fill='none' stroke='#2A2620' stroke-width='3'>"
        "<rect x='4' y='4' width='312' height='160'/><rect x='4' y='4' width='150' height='82'/>"
        "<rect x='154' y='4' width='162' height='82'/><rect x='4' y='86' width='66' height='78'/>"
        "<rect x='70' y='86' width='118' height='78'/><rect x='188' y='86' width='128' height='40'/>"
        "<rect x='188' y='126' width='128' height='38'/></g>"
        "<g font-family='Caveat, cursive' font-size='19' fill='#2A2620' text-anchor='middle'>"
        "<text x='79' y='50'>ma chambre</text>"
        f"<text x='235' y='50'>{coloc['prenom']}</text>"
        "<text x='37' y='130'>bain</text><text x='129' y='130'>cuisine</text>"
        "<text x='252' y='111'>entrée</text><text x='252' y='150'>salon</text></g></svg>")
    return (
        "<div class='pf-porte'>"
        "<div class='pf-charniere pf-ch1'></div><div class='pf-charniere pf-ch2'></div>"
        "<div class='pf-congelo'><div class='pf-marque'>ARCTIQUE</div>"
        f"<div><div class='pf-lettres'>{lettres}</div>"
        f"<div style='margin-top:9px;'><span class='pf-plaque'>BIENVENUE CHEZ {profil['prenom'].upper()}</span></div></div>"
        f"<div class='pf-polaroid'>"
        + (f"<img class='pf-photo-img' src='{_visage_uri(profil['numero'])}' "
           f"alt='Portrait de {profil['prenom']}'>"
           if _visage_uri(profil["numero"]) else SVG_POLAROID)
        + "<div class='legende'>Le jour des clés!</div></div>"
        f"<div class='pf-clezone'><div class='pf-crochet'></div>{SVG_CLE}"
        + ("<div class='pf-cle-legende'>Ta clé<br>est arrivée!</div>"
           if progression.get("S2") == "fait"
           else "<div class='pf-cle-legende'>Ta clé arrive<br>à la fin de la S2</div>")
        + "</div>"
        "</div>"
        "<div class='pf-principale'><div class='pf-poignee'></div><div class='pf-grille'>"

        "<div class='pf-papier pf-solde pf-balA'><div class='pf-aimant pf-arouge'></div>"
        "<div class='main'>Ton épargne de départ</div>"
        f"<div class='montant'>{fmt_montant(profil['epargne_depart'])}</div>"
        "<div class='depart'>Ton coussin pour t'installer : "
        "l'installation de la S3 sort de là.</div>"
        "<div class='detail'>Ton budget de la S6 montrera ce qu'il "
        "te reste chaque mois.</div></div>"

        "<div class='pf-papier pf-mois'><div class='pf-aimant pf-avert'></div>"
        "<div class='titre'>TES SECTIONS</div>"
        f"{sections_html}"
        "<div class='note'>Avance à ton rythme, dans l'ordre : "
        "aucune date imposée, aucune pénalité.</div></div>"

        "<div class='pf-papier pf-croquis'><div class='pf-ruban'></div>"
        "<div class='titre'>L'appart, vu d'en haut</div>"
        f"{croquis}"
        "<div class='note'>S3, meubler : un niveau par élément dans "
        "les menus, entre <b>1 800 $ et 2 750 $</b> pour ta part "
        "(ta part).</div>"
        "<div class='pf-autocollant'><div class='gros'>BAC VERT</div>"
        "<div class='petit'>MARDI</div></div></div>"

        "<div class='pf-papier pf-liste'><div class='pf-aimant pf-ajaune'></div>"
        "<div class='titre'>Mon déménagement</div>"
        f"<ul>{html_liste_sections(dossier)}</ul>"
        "<div class='consigne'>Coche au crayon, comme pour vrai. "
        "Travaille section par section, dans l'ordre.</div></div>"

        + coloc_html

        + "<div class='pf-papier pf-epicerie'><div class='pf-aimant pf-avert'></div>"
        "<div class='titre'>Épicerie de la semaine</div>"
        "<div class='txt'>Ta première liste apparaîtra ici, à la S5.</div></div>"

        "<div class='pf-papier pf-energuide'><div class='pf-aimant pf-ajaune'></div>"
        "<div class='bloc-noir'>TON<br>AVANCEMENT</div>"
        "<div class='echelle'>"
        f"<div class='rangee'><span><b>{nb_faites} section"
        f"{'s' if nb_faites > 1 else ''} terminée"
        f"{'s' if nb_faites > 1 else ''} sur 7</b></span></div>"
        "<div class='rangee'><span>La prochaine étape est toujours "
        "écrite sous ta porte, avec ce qu'il te reste à faire.</span></div>"
        "</div></div>"

        f"<div class='pf-vide'><div class='pf-aimant pf-arouge'></div>"
        f"{reste_html}</div>"

        "</div>"
        "<div class='pf-mots'><span class='pf-mot pf-m1'>PAYER</span>"
        "<span class='pf-mot pf-m2'>LE</span><span class='pf-mot pf-m3'>LOYER</span>"
        "<span class='pf-mot pf-m4'>LE 1ER !</span></div>"
        "</div></div>")


def _barre_sections(courante, dossier, avant_depart=None):
    """La barre des sections, en haut de chaque section : l'élève
    saute directement d'une section à l'autre, sans repasser par
    l'accueil (demande de Mathieu, 28 novembre 2026). La section
    courante est désactivée ; un crochet marque les sections
    terminées. `avant_depart` : fonction à appeler avant de quitter
    la page (la S5 photographie sa saisie en partant)."""
    progression = (dossier or {}).get("progression", {})
    codes = ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]
    cols = st.columns([1.3] + [1] * len(codes))
    with cols[0]:
        if st.button("Accueil", key=f"nav_{courante}_accueil"):
            if avant_depart is not None:
                avant_depart()
            aller("accueil")
    for i, code in enumerate(codes):
        with cols[i + 1]:
            etiquette = code + (" ✓" if progression.get(code) == "fait"
                                else "")
            if code == courante:
                st.button(etiquette, key=f"nav_{courante}_{code}",
                          disabled=True)
            elif st.button(etiquette, key=f"nav_{courante}_{code}"):
                if avant_depart is not None:
                    avant_depart()
                aller(code.lower())


def page_accueil(compte, dossier, profil):
    st.markdown(html_porte_accueil(compte, dossier, profil),
                unsafe_allow_html=True)
    st.markdown(
        "<div class='pf-plinthe'></div><div class='pf-sol'>"
        "<div class='pf-reflet'></div><div class='pf-plancher'></div></div>",
        unsafe_allow_html=True)

    courante = donnees.section_courante(dossier)
    if courante:
        nom = donnees.nom_section(courante)
        st.markdown(
            "<div class='etape-titre'>MA PROCHAINE ÉTAPE</div>"
            f"<div class='etape-aide'>{AIDES_ETAPES[courante]}</div>",
            unsafe_allow_html=True)
        with st.container(key="etape_bar"):
            if st.button(f"{courante} · {nom} →", type="primary",
                         use_container_width=True):
                aller(courante.lower())
    else:
        st.success("Tu as terminé toutes tes sections. Beau travail!")
    if st.button("Comment ça marche ? Le guide du jeu",
                 key="accueil_guide"):
        aller("guide")


def rang(label, valeur):
    return (f"<div class='ligne'><div>{label}</div>"
            f"<div class='valeur'>{valeur}</div></div>")


def page_s1(compte, dossier, profil):
    _barre_sections("S1", dossier)
    coloc = profil["coloc"]
    total_mois = (float(profil["revenu_net_mensuel"])
                  + float(profil["aide_parents_mensuelle"])
                  + float(profil["autre_revenu_mensuel"]))

    deja_fait = dossier.get("progression", {}).get("S1") == "fait"
    esc = html.escape
    situation_lisible = {"etudes": "Aux études",
                         "emploi": "En emploi"}.get(
        profil["situation"], profil["situation"])
    champs = [
        ("Personnage", esc(profil["prenom"])),
        ("Situation", esc(situation_lisible)),
    ]
    if profil.get("ecole"):
        champs.append(("École", esc(profil["ecole"])))
    if profil.get("programme"):
        champs.append(("Programme", esc(profil["programme"])))
    champs += [
        ("Ville d'origine", esc(profil["ville_origine"])),
        ("Transport", esc(profil["transport"])),
        ("Son histoire", esc(profil["situation_detail"])),
    ]
    html_champs = "".join(
        f"<div class='s1-champ{' plein' if etiquette == 'Son histoire' else ''}'>"
        f"<div class='etiquette'>{etiquette}</div>"
        f"<div class='valeur-champ'>{valeur}</div></div>"
        for etiquette, valeur in champs)
    lignes = [
        rang("Ton travail", esc(profil["employeur"])),
        rang("Ton taux horaire", fmt_montant(profil["taux_horaire"]) + " de l'heure"),
        rang("Tes heures de travail", f"{profil['heures_semaine']} h par semaine"),
        rang("Ton revenu brut par mois", fmt_montant(profil["revenu_brut_mensuel"])),
        rang("Ton revenu net par mois", fmt_montant(profil["revenu_net_mensuel"])),
        rang("L'aide de tes parents par mois", fmt_montant(profil["aide_parents_mensuelle"])),
        rang("Ton autre revenu par mois", fmt_montant(profil["autre_revenu_mensuel"])),
        "<div class='ligne total'><div>Total qui entre chaque mois</div>"
        f"<div class='valeur'>{fmt_montant(total_mois)}</div></div>",
        rang("Ton épargne de départ", fmt_montant(profil["epargne_depart"])),
    ]
    st.markdown(
        "<div class='s1-fiche'>"
        "<div class='bande'><span>PARTIR EN APPART! · CARTE DU CAS</span>"
        f"<span>CAS Nº {profil['numero']}</span></div>"
        "<div class='s1-tampon-pige'>PIGÉ EN CLASSE</div>"
        "<div class='corps'>"
        "<div class='s1-photo'>"
        + (f"<img class='visage' src='{_visage_uri(profil['numero'])}' "
           f"alt='Portrait de {esc(profil['prenom'])}'>"
           if _visage_uri(profil["numero"]) else
           f"<div class='initiale'>{esc(profil['prenom'][:1])}</div>")
        + f"<div class='qui'>{esc(profil['prenom'])}</div>"
        f"<div class='num'>CAS Nº {profil['numero']} · S1</div></div>"
        f"<div class='s1-champs'>{html_champs}</div></div>"
        "<div class='s1-talon'>"
        "<div class='titre-talon'>TALON DE L'ARGENT · À CONSERVER</div>"
        + "".join(lignes) + "</div>"
        "<div class='s1-tags'>"
        "<div class='s1-tag atout'><div class='titre-tag'>TON ATOUT</div>"
        f"<div>{esc(profil['atout'])}</div></div>"
        "<div class='s1-tag handicap'><div class='titre-tag'>"
        "TON HANDICAP</div>"
        f"<div>{esc(profil['handicap'])}</div></div></div>"
        + ("<div class='s1-tampon-lu'>LU ET COMPRIS</div>"
           if deja_fait else "")
        + "</div>",
        unsafe_allow_html=True)

    lignes_coloc = [
        rang("Son travail", esc(coloc["occupation"])),
        rang("Son revenu par mois, environ", fmt_montant(coloc["revenu_mensuel_approx"])),
        rang("Les coûts partagés", "50 % chacun, toujours"),
    ]
    st.markdown(
        "<div class='s1-coloc'>"
        f"<h3>Ton coloc : {esc(coloc['prenom'])}</h3>"
        f"<div class='desc'>{esc(coloc['description'])}</div>"
        + "".join(lignes_coloc)
        + f"<div class='son-handicap'>Son handicap : "
        f"{esc(coloc['handicap'])}</div></div>",
        unsafe_allow_html=True)
    s1 = donnees.obtenir_s1(dossier)
    if deja_fait:
        st.success("Tu as déjà lu et compris ton profil. "
                   "La S1 est terminée.")
        if (s1.get("entente") or "").strip():
            st.markdown(
                "<div class='s1-coloc'><h3>Ton entente de "
                "colocation</h3>"
                f"<div class='desc'>{esc(s1['entente'])}</div></div>",
                unsafe_allow_html=True)
    else:
        st.markdown(
            "<div class='s1-coloc'><h3>Ton entente de colocation</h3>"
            "<div class='desc'>Après avoir lu ton profil et celui "
            "de ton coloc, écris votre entente : les heures de "
            "silence, le partage des tâches, les invités, les "
            "dépenses communes. Le point clé : une règle précise, "
            "noir sur blanc, qui règle la particularité de "
            f"{esc(coloc['prenom'])} ({esc(coloc['handicap'])}). "
            "Une entente, ce n'est pas un sentiment, c'est une "
            "règle.</div></div>", unsafe_allow_html=True)
        entente = st.text_area(
            "Ton entente de colocation",
            value=s1.get("entente") or "", key="s1_entente",
            height=180,
            placeholder="Exemple : silence de 22 h à 7 h en "
                        "semaine ; la vaisselle se fait le soir "
                        "même ; ...")
        saisie = {"entente": entente}
        col_enr, col_fin = st.columns(2)
        with col_enr:
            if st.button("Enregistrer mon entente",
                         key="s1_enregistrer",
                         use_container_width=True):
                donnees.enregistrer_s1(MAGASIN,
                                       compte["identifiant"], saisie)
                st.success("Entente enregistrée.")
        with col_fin:
            if st.button("J'ai lu mon profil et terminé ma S1",
                         type="primary", key="s1_terminer",
                         use_container_width=True):
                donnees.enregistrer_s1(MAGASIN,
                                       compte["identifiant"], saisie)
                manques = donnees.s1_manquants(saisie)
                if manques:
                    for manque in manques:
                        st.error(manque)
                else:
                    donnees.marquer_section_faite(
                        MAGASIN, compte["identifiant"], "S1")
                    st.success("S1 terminée. Bienvenue dans "
                               "ton appart!")
                    aller("accueil")


def _recueillir_s2():
    """Lit les widgets de la page S2 et reconstruit la structure S2."""
    annonces = []
    for i in range(3):
        annonces.append({
            "adresse": st.session_state.get(f"s2_a{i}_adresse", ""),
            "loyer": st.session_state.get(f"s2_a{i}_loyer"),
            "inclusions": st.session_state.get(f"s2_a{i}_inclusions", ""),
            "distance_km": st.session_state.get(f"s2_a{i}_distance"),
            "remarque": st.session_state.get(f"s2_a{i}_remarque", ""),
        })
    return {
        "annonces": annonces,
        "choix": st.session_state.get("s2_choix"),
        "justification": st.session_state.get("s2_justification", ""),
        "capture": st.session_state.get("s2_capture", ""),
    }


def page_s2(compte, dossier, profil):
    _barre_sections("S2", dossier)
    s2 = donnees.obtenir_s2(dossier)
    deja_fait = dossier.get("progression", {}).get("S2") == "fait"
    choix_affiche = st.session_state.get("s2_choix", s2.get("choix"))

    st.markdown(
        "<div class='s2-bandeau'>"
        "<div class='journal'>LES PETITES ANNONCES · TROIS-RIVIÈRES · 4 ET DEMI SEULEMENT</div>"
        "<div class='titre'>S2 · TROUVER <span>SON LOGEMENT</span></div>"
        "<div class='aide'>Compare 3 annonces réelles. Repère de prix : loyer entre "
        "950 $ et 1 200 $ par mois. Découpe tes 3 annonces, épingle-les ici, puis "
        "encercle celle que tu choisis au crayon rouge. Même si une annonce dit "
        "« chauffé », note-la telle quelle : le calcul d'électricité se fait "
        "à la S4, pour tout le monde.</div></div>",
        unsafe_allow_html=True)
    if deja_fait:
        st.success("Tu as déjà choisi ton logement : ta clé est arrivée. "
                   "Tu peux quand même modifier tes annonces et réenregistrer.")

    aimants = ["pf-arouge", "pf-ableu", "pf-ajaune"]
    colonnes = st.columns(3)
    for i, annonce in enumerate(s2["annonces"]):
        with colonnes[i]:
            with st.container(key=f"s2_carte_{i}"):
                st.markdown(
                    f"<div class='pf-aimant {aimants[i]}'></div>"
                    "<div class='s2-photo'>" + SVG_POLAROID +
                    "<div class='legende'>Ta capture remplacera cette photo</div></div>"
                    f"<div class='s2-nom'>ANNONCE {i + 1}</div>",
                    unsafe_allow_html=True)
                if choix_affiche == i:
                    st.markdown("<div class='pf-encercle'>Choisie!</div>",
                                unsafe_allow_html=True)
                st.text_input("Adresse ou secteur", value=annonce.get("adresse") or "",
                              key=f"s2_a{i}_adresse")
                st.number_input("Loyer ($)", value=annonce.get("loyer"),
                                min_value=0.0, step=1.0, format="%.2f",
                                key=f"s2_a{i}_loyer")
                st.number_input("Distance de l'école ou du travail (km)",
                                value=annonce.get("distance_km"),
                                min_value=0.0, step=0.1, format="%.1f",
                                key=f"s2_a{i}_distance")
                st.text_input("Inclusions", value=annonce.get("inclusions") or "",
                              key=f"s2_a{i}_inclusions",
                              placeholder="Ex. chauffé, déneigement, stationnement")
                st.text_input("Remarque", value=annonce.get("remarque") or "",
                              key=f"s2_a{i}_remarque",
                              placeholder="Étage, état, bruit, sous-sol...")

    def libelle_choix(i):
        a = s2["annonces"][i]
        adresse = (a.get("adresse") or "").strip()
        if adresse and a.get("loyer"):
            return f"Annonce {i + 1} : {adresse} ({fmt_montant(a['loyer'])})"
        return f"Annonce {i + 1}"

    with st.container(key="s2_choix_zone"):
        st.markdown("<div class='s2-choix-titre'>TON CHOIX, AU CRAYON ROUGE</div>"
                    "<p style='font-size:13.5px;color:#4A453C'>Le loyer est un coût "
                    "partagé : ton coloc paie l'autre moitié.</p>",
                    unsafe_allow_html=True)
        choix_initial = s2.get("choix")
        st.radio("Quelle annonce choisis-tu ?", [0, 1, 2],
                 index=int(choix_initial) if choix_initial is not None else None,
                 format_func=libelle_choix, key="s2_choix")

    with st.container(key="s2_justif"):
        st.markdown("<div class='pf-aimant pf-avert'></div>", unsafe_allow_html=True)
        st.text_area("Justification du choix", value=s2.get("justification") or "",
                     key="s2_justification", height=112,
                     placeholder="Pourquoi cette annonce-là plutôt que les deux autres? "
                     "Parle du prix, des inclusions, du secteur et de la distance.")

    with st.container(key="s2_capture_zone"):
        st.text_input("Référence de la capture de l'annonce choisie",
                      value=s2.get("capture") or "", key="s2_capture",
                      placeholder="Nom du fichier de capture déposé dans Classroom")

    choix_vif = st.session_state.get("s2_choix")
    if choix_vif is not None:
        loyer_vif = st.session_state.get(f"s2_a{int(choix_vif)}_loyer")
        adresse_vive = (st.session_state.get(f"s2_a{int(choix_vif)}_adresse") or "").strip()
        if loyer_vif:
            st.markdown(
                "<div class='s2-bail'><div class='titre'>TON BAIL · BROUILLON</div>"
                + rang("L'appartement choisi", adresse_vive or "Adresse à compléter")
                + rang("Loyer total, par mois", fmt_montant(loyer_vif))
                + "<div class='ligne total'><div>Ta part (50 %)</div>"
                + f"<div class='valeur'>{fmt_montant(float(loyer_vif) / 2)}</div></div>"
                + "<div class='sig'>Signé : <span class='nom'>" + profil["prenom"]
                + "</span> et <span class='nom'>" + profil["coloc"]["prenom"]
                + "</span>, ton coloc. Le vrai bail se signe dans ta tête : "
                + "à partir de la S6, ce loyer sort de ton compte chaque mois.</div></div>",
                unsafe_allow_html=True)

    col_enr, col_fin = st.columns(2)
    with col_enr:
        if st.button("Enregistrer", use_container_width=True):
            donnees.enregistrer_s2(MAGASIN, compte["identifiant"], _recueillir_s2())
            st.success("Tes annonces sont enregistrées.")
    with col_fin:
        if st.button("J'ai terminé mon logement", type="primary",
                     use_container_width=True):
            saisie = _recueillir_s2()
            donnees.enregistrer_s2(MAGASIN, compte["identifiant"], saisie)
            manques = donnees.s2_manquants(saisie)
            if manques:
                for manque in manques:
                    st.error(manque)
            else:
                donnees.marquer_section_faite(MAGASIN, compte["identifiant"], "S2")
                st.success("S2 terminée. Ta clé est arrivée, bienvenue chez toi!")
                aller("accueil")


# ------------------------------------------------------------------ S3
# Refonte simplifiée (27 novembre 2026) : le catalogue à menus
# déroulants. Un niveau par élément, prix affichés, jauge du
# fourchette de 1 800 $ à 2 750 $ (part de l'élève) toujours visible, et les
# 3 concessions expliquées à la fin.

def _s3_pieces():
    """Les pièces facturables, dans l'ordre canonique."""
    return [p for p in donnees.PIECES if p in donnees.CATALOGUE_S3]


def _recueillir_s3(stocke):
    """Reconstruit la S3 depuis les widgets, avec repli sur le
    dossier pour ce qui n'a pas encore de widget à l'écran."""
    choix = {}
    for i, piece in enumerate(_s3_pieces()):
        choix[piece] = {}
        elements = donnees.CATALOGUE_S3[piece]["elements"]
        for j, (nom, _prix, _opt) in enumerate(elements):
            choix[piece][nom] = st.session_state.get(
                f"s3_p{i}_e{j}", (stocke.get("choix") or {})
                .get(piece, {}).get(nom))
    electro = {}
    for i, (nom, _prix, _opt) in enumerate(donnees.CATALOGUE_ELECTRO):
        electro[nom] = st.session_state.get(
            f"s3_el{i}", (stocke.get("electro") or {}).get(nom))
    concessions = []
    for i in range(3):
        concessions.append({
            "quoi": st.session_state.get(
                f"s3_con{i}_quoi",
                (stocke.get("concessions") or
                 [{"quoi": "", "explication": ""}] * 3)[i]["quoi"]),
            "explication": st.session_state.get(
                f"s3_con{i}_exp",
                (stocke.get("concessions") or
                 [{"quoi": "", "explication": ""}] * 3)[i]["explication"]),
        })
    priorites = []
    for i in range(3):
        stockees = stocke.get("priorites") or ["", "", ""]
        priorites.append(st.session_state.get(
            f"s3_prio{i}", stockees[i] if i < len(stockees) else ""))
    return {"choix": choix, "electro": electro,
            "estimation": st.session_state.get(
                "s3_estimation", stocke.get("estimation")),
            "priorites": priorites,
            "note_coloc": st.session_state.get(
                "s3_note_coloc", stocke.get("note_coloc") or ""),
            "concessions": concessions}


def _jauge_s3_html(total):
    plafond = donnees.PLAFOND_INSTALLATION
    pct = min(total / plafond * 100, 100) if plafond else 0
    classe = "depasse" if total > plafond else (
        "pleine" if total >= plafond * 0.9 else "")
    return (
        "<div class='s3-jauge-carte'>"
        f"<div class='s3-jauge'><div class='remplissage {classe}' "
        f"style='width:{pct:.0f}%'></div></div>"
        f"<div class='s3-jauge-txt'>{fmt_montant(total)} sur "
        f"{fmt_montant(plafond)} de plafond (ta part)"
        + (f" · <b>dépassé de {fmt_montant(total - plafond)} : "
           "redescends quelque part</b>" if total > plafond else "")
        + (f" · <b>sous le plancher de "
           f"{fmt_montant(donnees.PLANCHER_INSTALLATION)} : améliore "
           "quelques éléments</b>"
           if 0 < total < donnees.PLANCHER_INSTALLATION else "")
        + "</div></div>")


QUESTIONS_S3 = {
    "Ma chambre": "Où dors-tu, concrètement ?",
    "Cuisine": "Avec quoi cuisines-tu, du déjeuner au souper ?",
    "Salon": "Où vous asseyez-vous pour relaxer ou recevoir "
             "quelqu'un ?",
    "Salle de bain": "Comment organises-tu la salle de bain pour "
                     "deux personnes le matin ?",
    "Entrée et rangement": "Où mets-tu les manteaux, les bottes et "
                           "les souliers en entrant, surtout "
                           "l'hiver ?",
}


def page_s3(compte, dossier, profil):
    _barre_sections("S3", dossier)
    identifiant = compte["identifiant"]
    s3 = donnees.obtenir_s3(dossier)
    if dossier.get("progression", {}).get("S3") == "fait":
        st.success("Ton installation est déjà terminée. Tu peux "
                   "quand même ajuster tes choix et réenregistrer.")

    st.markdown(
        "<div class='s3-bandeau'><h2>S3 · TON INSTALLATION</h2>"
        "<div>Pour chaque élément, choisis un niveau dans le menu : "
        "Économique (usagé), Standard (neuf d'entrée de gamme) ou "
        "Confort (neuf supérieur). Les éléments marqués « au choix » "
        "peuvent aussi être laissés de côté. Dans les pièces "
        "communes, le prix affiché est le prix total : ta part "
        "(50 %) se calcule toute seule. Ta chambre, c'est 100 % "
        "pour toi. Ta part doit rester entre <b>1 800 $ et 2 750 $</b> : "
        "la jauge te suit partout, et si tu dépasses, tu dois "
        "redescendre quelque part avant de terminer. Deux règles "
        "simples : <b>maximum 3 éléments Confort</b> dans tout "
        "l'appartement, et les essentiels (literie, panier à linge, "
        "cintres, produits de départ et autres) ne se laissent pas "
        "de côté.</div></div>",
        unsafe_allow_html=True)

    st.markdown(
        "<div class='s3-jauge-carte s3-legende'>"
        "<b>Ce que les niveaux veulent dire</b><br>"
        "<b>Économique (usagé)</b> : le moins cher, mais c'est "
        "usagé : ça peut briser dans l'année, sans garantie.<br>"
        "<b>Standard (neuf d'entrée de gamme)</b> : neuf, avec "
        "garantie, tient quelques années sans souci.<br>"
        "<b>Confort (neuf supérieur)</b> : plus durable et plus "
        "agréable, mais chaque Confort mange une grosse part de "
        "ton budget. Maximum 3.</div>",
        unsafe_allow_html=True)

    with st.container(key="s3_avant"):
        st.markdown(
            "<div class='s3-piece-nom'>AVANT DE CHOISIR</div>"
            "<div class='s3-sous'>Engage-toi avant de regarder les "
            "prix : ton estimation et tes 3 priorités, les choses "
            "où tu ne veux pas couper. À la fin, tes concessions "
            "devront tenir avec tes priorités.</div>",
            unsafe_allow_html=True)
        st.number_input(
            "Ton estimation : combien coûtera ton installation "
            "au total, pour ta part, selon toi ?",
            min_value=0.0, step=50.0,
            value=(float(s3["estimation"])
                   if s3.get("estimation") else None),
            placeholder="Écris un montant, ex. 2 000",
            key="s3_estimation")
        for i in range(3):
            stockees = s3.get("priorites") or ["", "", ""]
            st.text_input(
                f"Priorité {i + 1} : une chose où tu ne veux pas "
                "couper",
                value=stockees[i] if i < len(stockees) else "",
                placeholder="Ex. : bien dormir, donc un vrai lit "
                            "et un bon matelas",
                key=f"s3_prio{i}")

    saisie = _recueillir_s3(s3)
    totaux = donnees.totaux_s3(saisie)
    st.markdown(_jauge_s3_html(totaux["total"]), unsafe_allow_html=True)
    nb_confort = donnees.compter_confort(saisie)
    st.markdown(
        f"<div class='s3-jauge-carte s3-jauge-txt'>Éléments Confort : "
        f"<b>{nb_confort} / {donnees.MAX_CONFORT_S3}</b>"
        + (" · <b>trop de Confort : baisse le niveau d'un élément</b>"
           if nb_confort > donnees.MAX_CONFORT_S3 else "")
        + "</div>", unsafe_allow_html=True)
    if saisie.get("estimation"):
        st.markdown(
            f"<div class='s3-jauge-carte s3-jauge-txt'>Ton "
            f"estimation, avant les prix : "
            f"{fmt_montant(saisie['estimation'])} · ton total en "
            f"ce moment : {fmt_montant(totaux['total'])}</div>",
            unsafe_allow_html=True)

    for i, piece in enumerate(_s3_pieces()):
        infos = donnees.CATALOGUE_S3[piece]
        partage = infos["partage"]
        with st.container(key=f"s3_piece_{i}"):
            st.markdown(
                f"<div class='s3-piece-nom'>{piece.upper()}</div>"
                f"<div class='s3-sous'>"
                + ("Pièce commune : prix total affiché, ta part = "
                   "la moitié." if partage else
                   "Ta pièce à toi : 100 % à ta charge.")
                + "</div>", unsafe_allow_html=True)
            if QUESTIONS_S3.get(piece):
                st.markdown(
                    f"<div class='s3-question'>À réfléchir : "
                    f"{QUESTIONS_S3[piece]}</div>",
                    unsafe_allow_html=True)
            for j, (nom, prix, optionnel) in enumerate(infos["elements"]):
                possibles = donnees.choix_possibles(prix, optionnel)
                options = list(possibles)
                stocke = (s3.get("choix") or {}).get(piece, {}).get(nom)
                st.selectbox(
                    nom + (" (au choix)" if optionnel else ""),
                    options,
                    index=options.index(stocke) if stocke in options
                    else None,
                    placeholder="Choisis un niveau",
                    format_func=lambda n, d=possibles:
                        f"{n} · {fmt_montant(d[n])}",
                    key=f"s3_p{i}_e{j}")
            total_piece, part_piece = donnees.totaux_piece(
                _recueillir_s3(s3), piece)
            if total_piece:
                st.markdown(
                    f"<div class='s3-compte'>{piece} : total "
                    f"{fmt_montant(total_piece)} · <b>ta part : "
                    f"{fmt_montant(part_piece)}</b></div>",
                    unsafe_allow_html=True)

    with st.container(key="s3_electro"):
        st.markdown(
            "<div class='s3-piece-nom'>ÉLECTROMÉNAGERS</div>"
            "<div class='s3-sous'>Partagés : ta part = la moitié. "
            "Regarde ton annonce de la S2 : si l'appareil est inclus "
            "dans le logement (ou s'il y a une buanderie dans "
            "l'immeuble), choisis la ligne à 0 $.</div>",
            unsafe_allow_html=True)
        for i, (nom, prix, _opt) in enumerate(donnees.CATALOGUE_ELECTRO):
            options = list(prix)
            stocke = (s3.get("electro") or {}).get(nom)
            st.selectbox(
                nom, options,
                index=options.index(stocke) if stocke in options
                else None,
                placeholder="Choisis une option",
                format_func=lambda n, d=prix:
                    f"{n} · {fmt_montant(d[n])}",
                key=f"s3_el{i}")
        total_e, part_e = donnees.totaux_electro(_recueillir_s3(s3))
        if total_e:
            st.markdown(
                f"<div class='s3-compte'>Électroménagers : total "
                f"{fmt_montant(total_e)} · <b>ta part : "
                f"{fmt_montant(part_e)}</b></div>",
                unsafe_allow_html=True)

    st.markdown(
        "<div class='s3-sous'><b>La chambre de ton coloc</b> : il "
        "apporte ses propres meubles, ça ne te coûte rien. Tu peux "
        "écrire une note si tu veux la décrire en une ligne.</div>",
        unsafe_allow_html=True)
    st.text_input("Note sur la chambre du coloc (optionnel)",
                  value=s3.get("note_coloc") or "", key="s3_note_coloc",
                  placeholder="Ex. Le coloc apporte ses meubles.")

    saisie = _recueillir_s3(s3)
    totaux = donnees.totaux_s3(saisie)
    st.markdown(
        "<div class='s3-recu'><div class='titre'>TON REÇU "
        "D'INSTALLATION (TA PART)</div>"
        + "".join(
            f"<div class='ligne'><span>{piece}</span><span>"
            f"{fmt_montant(totaux['pieces'][piece])}</span></div>"
            for piece in _s3_pieces())
        + f"<div class='ligne'><span>Électroménagers</span><span>"
          f"{fmt_montant(totaux['electro_part'])}</span></div>"
        + f"<div class='ligne total'><span>TOTAL</span><span>"
          f"{fmt_montant(totaux['total'])}</span></div></div>",
        unsafe_allow_html=True)
    st.markdown(_jauge_s3_html(totaux["total"]), unsafe_allow_html=True)

    prios = [p for p in saisie.get("priorites") or []
             if (p or "").strip()]
    if prios:
        st.markdown(
            "<div class='s3-sous'><b>Tes priorités, écrites avant "
            "les prix :</b> " + " · ".join(prios) + ". Tes "
            "concessions doivent tenir avec elles.</div>",
            unsafe_allow_html=True)
    st.markdown(
        "<div class='s3-sous'><b>Tes 3 concessions.</b> Pour "
        "respecter ton budget, tu as sûrement baissé le niveau d'un "
        "élément ou laissé tomber un optionnel. Nomme 3 de ces "
        "choix et explique chacun en tes mots : c'est ton jugement "
        "qui compte ici, pas juste le total.</div>",
        unsafe_allow_html=True)
    for i in range(3):
        stocke_c = (s3.get("concessions") or
                    [{"quoi": "", "explication": ""}] * 3)[i]
        st.text_input(
            f"Concession {i + 1} : l'élément baissé ou laissé tomber",
            value=stocke_c.get("quoi") or "", key=f"s3_con{i}_quoi",
            placeholder="Ex. Le divan : Confort → Économique")
        st.text_area(
            f"Concession {i + 1} : pourquoi ce choix ?",
            value=stocke_c.get("explication") or "",
            key=f"s3_con{i}_exp",
            placeholder="Ex. Un divan usagé propre fait la même job, "
                        "et ça me laisse du budget pour un vrai lit.")

    col_enr, col_fin = st.columns(2)
    with col_enr:
        if st.button("Enregistrer", use_container_width=True,
                     key="s3_enregistrer"):
            donnees.enregistrer_s3(MAGASIN, identifiant,
                                   _recueillir_s3(s3))
            st.success("Ton installation est enregistrée.")
    with col_fin:
        if st.button("J'ai terminé mon installation", type="primary",
                     use_container_width=True, key="s3_terminer"):
            saisie = _recueillir_s3(s3)
            donnees.enregistrer_s3(MAGASIN, identifiant, saisie)
            manques = donnees.s3_manquants(saisie)
            if manques:
                for manque in manques:
                    st.error(manque)
            else:
                donnees.marquer_section_faite(MAGASIN, identifiant, "S3")
                st.success("S3 terminée. Ton installation tient dans "
                           "ton plafond, concessions comprises.")
                aller("accueil")


# ------------------------------------------------------------------------ S4
LIBELLES_TAILLE = {
    "": "Choisis la taille de ton appartement",
    "petit": "Petit (3 et demi ou petit 4 et demi) : 1 050 kWh par mois",
    "moyen": "Moyen (4 et demi standard) : 1 350 kWh par mois",
    "grand": "Grand (grand 4 et demi ou 5 et demi) : 1 700 kWh par mois",
    "manuel": "Je saisis ma consommation moi-même (kWh)",
}


def _recueillir_s4(estimation_repli=None):
    """Lit les widgets de la page S4 et reconstruit la structure S4.
    L'estimation verrouillée n'a plus de champ : le repli la reprend
    du dossier (et enregistrer_s4 la protège de toute façon)."""
    return {
        "electricite": {
            "taille": st.session_state.get("s4_taille", ""),
            "kwh_manuel": st.session_state.get("s4_kwh_manuel"),
            "estimation": st.session_state.get("s4_elec_estimation",
                                               estimation_repli),
        },
        "explication_elec": st.session_state.get("s4_explication_elec",
                                                 ""),
        "internet": {
            "fournisseur": st.session_state.get("s4_internet_fournisseur", ""),
            "prix": st.session_state.get("s4_internet_prix"),
            "capture": st.session_state.get("s4_internet_capture", ""),
        },
        "cellulaire": {
            "fournisseur": st.session_state.get("s4_cell_fournisseur", ""),
            "prix": st.session_state.get("s4_cell_prix"),
            "capture": st.session_state.get("s4_cell_capture", ""),
        },
        "assurance": {
            "compagnie": st.session_state.get("s4_ass_compagnie", ""),
            "prix": st.session_state.get("s4_ass_prix"),
        },
    }


def page_s4(compte, dossier, profil):
    _barre_sections("S4", dossier)
    s4 = donnees.obtenir_s4(dossier)
    deja_fait = dossier.get("progression", {}).get("S4") == "fait"

    st.markdown(
        "<div class='s4-bandeau'>"
        "<div class='entete'>PARTIR EN APPART! · BLOC DE FACTURES Nº 4</div>"
        "<div class='titre'>S4 · TES FACTURES, <span>SUR LE PIC</span></div>"
        "<div class='aide'>À côté du frigo, il y a le pic à factures : "
        "chaque facture s'y accroche, comme un bon de commande en cuisine. "
        "D'abord, estime ta part d'électricité par mois, sans "
        "calculer : ton estimation se verrouille, débloque tout le "
        "reste et ne pourra plus être changée. Choisis ensuite la "
        "taille de ton appartement : "
        "ton électricité se calcule toute seule, au tarif D "
        "d'Hydro-Québec, ligne par ligne, et tu expliques l'écart "
        "avec ton estimation. Magasine "
        "ensuite tes forfaits (repères : internet 55 $ à 85 $, cellulaire "
        "35 $ à 60 $, assurance 20 $ à 35 $) et garde une capture de chaque "
        "forfait comme preuve. L'électricité et internet se partagent avec "
        "ton coloc ; le cellulaire et l'assurance, c'est 100 % à toi. "
        "Quand une facture est complète, elle reçoit son tampon.</div></div>",
        unsafe_allow_html=True)
    if deja_fait:
        st.success("Tes factures sont déjà sur le pic. Tu peux quand même "
                   "les modifier et réenregistrer.")

    # --- Porte d'entrée : l'estimation d'abord, verrouillée, ou
    # rien d'autre (demande de Mathieu, 28 nov. 2026). ---
    if s4["electricite"].get("estimation") is None:
        with st.container(key="s4_facture_elec"):
            st.markdown(
                "<div class='s4-mention' style='color:#00549A'>Bon nº 01 · À partager</div>"
                "<div class='s4-service'>ÉLECTRICITÉ · TARIF D D'HYDRO-QUÉBEC</div>"
                "<div class='s4-part'>Avant tout le reste, estime, "
                "sans calculer : ta part d'électricité coûtera "
                "combien par mois ? Dès que tu la verrouilles, le "
                "reste de la section se débloque, et ton estimation "
                "ne pourra plus être changée. C'est ce qui prouve "
                "que tu as estimé avant de connaître le vrai "
                "calcul.</div>",
                unsafe_allow_html=True)
            st.number_input(
                "Ta part d'électricité par mois coûtera environ "
                "combien ? ($)",
                value=None, min_value=0.0, step=1.0, format="%.2f",
                key="s4_elec_estimation",
                placeholder="Ex. 40")
            if st.button("Verrouiller mon estimation",
                         type="primary", key="s4_verrouiller_est"):
                valeur = st.session_state.get("s4_elec_estimation")
                if not valeur or float(valeur) <= 0:
                    st.error("Écris un montant plus grand que 0 $ : "
                             "c'est ton estimation, elle compte.")
                else:
                    s4_ver = donnees.obtenir_s4(dossier)
                    s4_ver["electricite"]["estimation"] = float(valeur)
                    donnees.enregistrer_s4(MAGASIN,
                                           compte["identifiant"],
                                           s4_ver)
                    st.rerun()
            st.markdown("<div class='s4-pied'><span>Hydro-Québec · Tarif D</span>"
                        "<span>Partir en appart!</span></div>",
                        unsafe_allow_html=True)
        return

    # --- Bon nº 1 : l'électricité, le calcul se fait devant l'élève. ---
    elec = s4["electricite"]
    taille_stockee = elec.get("taille") or ""
    # Valeurs vives (session, sinon le dossier) : elles servent au tampon
    # de l'en-tête, rendu avant les champs mais lu sur l'état courant.
    taille_vive = st.session_state.get("s4_taille", taille_stockee)
    elec_vive = {"taille": taille_vive,
                 "kwh_manuel": st.session_state.get(
                     "s4_kwh_manuel", elec.get("kwh_manuel"))}
    calcul = donnees.calculer_electricite(donnees.resoudre_kwh(elec_vive))
    with st.container(key="s4_facture_elec"):
        st.markdown(
            "<div class='s4-mention' style='color:#00549A'>Bon nº 01 · À partager</div>"
            "<div class='s4-service'>ÉLECTRICITÉ · TARIF D D'HYDRO-QUÉBEC</div>"
            + ("<div class='s4-tampon'>VÉRIFIÉE</div>"
               if calcul["kwh"] > 0 else ""),
            unsafe_allow_html=True)
        st.markdown(
            "<div class='s4-part'>TON ESTIMATION (verrouillée) : <b>"
            + fmt_montant(elec.get("estimation"))
            + "</b> : écrite avant le calcul, elle ne peut plus "
              "changer.</div>",
            unsafe_allow_html=True)
        options_taille = ["", "petit", "moyen", "grand", "manuel"]
        st.selectbox("Taille de l'appartement", options_taille,
                     index=options_taille.index(taille_stockee)
                     if taille_stockee in options_taille else 0,
                     format_func=lambda t: LIBELLES_TAILLE[t],
                     key="s4_taille")
        taille_vive = st.session_state.get("s4_taille", taille_stockee)
        if taille_vive == "manuel":
            st.number_input("Ta consommation mensuelle (kWh)",
                            value=elec.get("kwh_manuel"),
                            min_value=0.0, step=10.0, format="%.0f",
                            key="s4_kwh_manuel")
        elec_vive = {"taille": taille_vive,
                     "kwh_manuel": st.session_state.get(
                         "s4_kwh_manuel", elec.get("kwh_manuel"))}
        calcul = donnees.calculer_electricite(donnees.resoudre_kwh(elec_vive))
        if calcul["kwh"] > 0:
            lignes = [
                ("Redevance d'accès (30 jours × 0,46154 $)",
                 fmt_montant(calcul["acces"])),
                (f"Tranche 1 : {calcul['tranche1_kwh']} kWh × 0,07065 $",
                 fmt_montant(calcul["tranche1"])),
            ]
            if calcul["tranche2_kwh"] > 0:
                lignes.append(
                    (f"Tranche 2 : {calcul['tranche2_kwh']} kWh × 0,11142 $",
                     fmt_montant(calcul["tranche2"])))
            lignes.append(("Sous-total", fmt_montant(calcul["sous_total"])))
            lignes.append(("Taxes (14,975 %)", fmt_montant(calcul["taxes"])))
            html = "<div class='s4-demarche'>"
            html += "".join(
                f"<div class='ligne'><div>{lib}</div><div>{val}</div></div>"
                for lib, val in lignes)
            html += ("<div class='ligne total'><div>TOTAL POUR L'APPARTEMENT</div>"
                     f"<div>{fmt_montant(calcul['total'])}</div></div>"
                     "<div class='part'><div>TA PART (50 %)</div>"
                     f"<div>{fmt_montant(calcul['part'])}</div></div></div>")
            st.markdown(html, unsafe_allow_html=True)
            estimation_vive = elec.get("estimation")
            if estimation_vive is not None:
                st.markdown(
                    "<div class='s4-part'>TON ESTIMATION : <b>"
                    + fmt_montant(estimation_vive)
                    + "</b> · LE CALCUL : <b>"
                    + fmt_montant(calcul["part"])
                    + "</b> · ÉCART : <b>"
                    + fmt_montant(calcul["part"]
                                  - float(estimation_vive), signe=True)
                    + "</b></div>", unsafe_allow_html=True)
            st.text_area(
                "Explique l'écart entre ton estimation et le calcul "
                "(ou réponds : et si ton appartement était deux fois "
                "plus grand, qu'est-ce qui changerait ?)",
                value=s4.get("explication_elec", ""),
                key="s4_explication_elec",
                placeholder="Ex. Je pensais que l'électricité coûtait "
                            "moins cher, mais le chauffage l'hiver "
                            "fait monter la facture.")
        else:
            st.markdown("<div class='s4-part'>Choisis ta taille : ton calcul "
                        "apparaîtra ici, ligne par ligne, comme sur une "
                        "vraie facture.</div>", unsafe_allow_html=True)
        st.markdown("<div class='s4-pied'><span>Hydro-Québec · Tarif D</span>"
                    "<span>Partir en appart!</span></div>",
                    unsafe_allow_html=True)

    # --- Bons nº 02 à 04 : internet, cellulaire, assurance, côte à côte. ---
    def _vif(cle, defaut):
        return st.session_state.get(cle, defaut)

    internet = s4["internet"]
    cellulaire = s4["cellulaire"]
    assurance = s4["assurance"]
    internet_ok = bool(
        (_vif("s4_internet_fournisseur", internet.get("fournisseur") or "") or "").strip()
        and _vif("s4_internet_prix", internet.get("prix"))
        and (_vif("s4_internet_capture", internet.get("capture") or "") or "").strip())
    cell_ok = bool(
        (_vif("s4_cell_fournisseur", cellulaire.get("fournisseur") or "") or "").strip()
        and _vif("s4_cell_prix", cellulaire.get("prix"))
        and (_vif("s4_cell_capture", cellulaire.get("capture") or "") or "").strip())
    ass_ok = bool(
        (_vif("s4_ass_compagnie", assurance.get("compagnie") or "") or "").strip()
        and _vif("s4_ass_prix", assurance.get("prix")))
    colonnes = st.columns(3)
    with colonnes[0]:
        with st.container(key="s4_facture_internet"):
            st.markdown(
                "<div class='s4-mention' style='color:#0E7C66'>Bon nº 02 · À partager</div>"
                "<div class='s4-service'>INTERNET</div>"
                + ("<div class='s4-tampon'>VÉRIFIÉE</div>" if internet_ok else ""),
                unsafe_allow_html=True)
            st.text_input("Fournisseur", value=internet.get("fournisseur") or "",
                          key="s4_internet_fournisseur",
                          placeholder="Ex. Bell, Vidéotron, Fizz, Oricom...")
            st.number_input("Prix mensuel pour l'appartement ($)",
                            value=internet.get("prix"),
                            min_value=0.0, step=1.0, format="%.2f",
                            key="s4_internet_prix")
            st.text_input("Référence de la capture du forfait",
                          value=internet.get("capture") or "",
                          key="s4_internet_capture",
                          placeholder="Nom du fichier déposé dans Classroom")
            prix_vif = st.session_state.get("s4_internet_prix",
                                            internet.get("prix"))
            if prix_vif:
                st.markdown(
                    "<div class='s4-part'>TOTAL APPARTEMENT : <b>"
                    + fmt_montant(prix_vif) + "</b><br>TA PART (50 %) : <b>"
                    + fmt_montant(float(prix_vif) / 2) + "</b></div>",
                    unsafe_allow_html=True)
            st.markdown("<div class='s4-pied'><span>Internet</span>"
                        "<span>Partir en appart!</span></div>",
                        unsafe_allow_html=True)

    cellulaire = s4["cellulaire"]
    with colonnes[1]:
        with st.container(key="s4_facture_cell"):
            st.markdown(
                "<div class='s4-mention' style='color:#B25F00'>Bon nº 03 · Personnel</div>"
                "<div class='s4-service'>CELLULAIRE</div>"
                + ("<div class='s4-tampon'>VÉRIFIÉE</div>" if cell_ok else ""),
                unsafe_allow_html=True)
            st.text_input("Fournisseur", value=cellulaire.get("fournisseur") or "",
                          key="s4_cell_fournisseur",
                          placeholder="Ex. Fizz, Public Mobile, Koodo...")
            st.number_input("Prix mensuel ($)", value=cellulaire.get("prix"),
                            min_value=0.0, step=1.0, format="%.2f",
                            key="s4_cell_prix")
            st.text_input("Référence de la capture du forfait",
                          value=cellulaire.get("capture") or "",
                          key="s4_cell_capture",
                          placeholder="Nom du fichier déposé dans Classroom")
            st.markdown("<div class='s4-pied'><span>Cellulaire</span>"
                        "<span>Partir en appart!</span></div>",
                        unsafe_allow_html=True)

    assurance = s4["assurance"]
    with colonnes[2]:
        with st.container(key="s4_facture_ass"):
            st.markdown(
                "<div class='s4-mention' style='color:#4C7321'>Bon nº 04 · Personnel</div>"
                "<div class='s4-service'>ASSURANCE HABITATION</div>"
                + ("<div class='s4-tampon'>VÉRIFIÉE</div>" if ass_ok else ""),
                unsafe_allow_html=True)
            st.text_input("Compagnie", value=assurance.get("compagnie") or "",
                          key="s4_ass_compagnie",
                          placeholder="Ex. Beneva, Desjardins, Intact, Sonnet...")
            st.number_input("Prix mensuel ($)", value=assurance.get("prix"),
                            min_value=0.0, step=1.0, format="%.2f",
                            key="s4_ass_prix")
            st.markdown("<div class='s4-part'>Elle te protège si tu mets le "
                        "feu, si tu inondes le voisin ou si on te vole. "
                        "Aucune capture demandée pour celle-ci.</div>",
                        unsafe_allow_html=True)
            st.markdown("<div class='s4-pied'><span>Assurance locataire</span>"
                        "<span>Partir en appart!</span></div>",
                        unsafe_allow_html=True)

    # --- L'addition du mois : ce qui sortira du compte. ---
    saisie_vive = _recueillir_s4(elec.get("estimation"))
    totaux = donnees.totaux_s4(saisie_vive)
    st.markdown(
        "<div class='s4-total'><div class='titre'>L'ADDITION DU MOIS</div>"
        "<div class='ligne'><div><span class='pastille' style='background:#00549A'>"
        "</span>Électricité (ta part)</div><div>"
        + fmt_montant(totaux["electricite_part"]) + "</div></div>"
        "<div class='ligne'><div><span class='pastille' style='background:#0E7C66'>"
        "</span>Internet (ta part)</div><div>"
        + fmt_montant(totaux["internet_part"]) + "</div></div>"
        "<div class='ligne'><div><span class='pastille' style='background:#E07B00'>"
        "</span>Cellulaire</div><div>"
        + fmt_montant(totaux["cellulaire"]) + "</div></div>"
        "<div class='ligne'><div><span class='pastille' style='background:#5B8C2A'>"
        "</span>Assurance habitation</div><div>"
        + fmt_montant(totaux["assurance"]) + "</div></div>"
        "<div class='total'><div>CE QUI SORT DE TON COMPTE</div><div>"
        + fmt_montant(totaux["total_mensuel_part"]) + "</div></div>"
        "<div class='note'>Chaque mois, ces factures sortent de ton "
        "compte. Mieux vaut les choisir que les subir."
        "<br>MERCI · PARTIR EN APPART!</div></div>",
        unsafe_allow_html=True)

    col_enr, col_fin = st.columns(2)
    with col_enr:
        if st.button("Enregistrer", use_container_width=True):
            donnees.enregistrer_s4(MAGASIN, compte["identifiant"],
                                   _recueillir_s4(elec.get("estimation")))
            st.success("Tes factures sont enregistrées.")
    with col_fin:
        if st.button("J'ai terminé mes services", type="primary",
                     use_container_width=True):
            saisie = _recueillir_s4(elec.get("estimation"))
            donnees.enregistrer_s4(MAGASIN, compte["identifiant"], saisie)
            manques = donnees.s4_manquants(saisie)
            if manques:
                for manque in manques:
                    st.error(manque)
            else:
                donnees.marquer_section_faite(MAGASIN, compte["identifiant"], "S4")
                st.success("S4 terminée. Toutes tes factures sont sur le pic!")
                aller("accueil")


# ---------------------------------------------------------------- page S5
def _copie_menus(menus):
    import copy
    copie = copy.deepcopy(menus)
    for jour in copie:
        for code, _ in donnees.TYPES_REPAS:
            repas = jour.setdefault(code, {"nom": "", "ingredients": []})
            if not repas.get("ingredients"):
                repas["ingredients"] = [
                    {"nom": "", "prix": None, "portionsAchat": None,
                     "portionsUtilisees": None}]
    return copie


def _snapshot_s5():
    """Relit les champs visibles du jour courant (seul jour affiché) et
    les range dans le brouillon des menus gardé en session."""
    brouillon = st.session_state.get("_s5_brouillon")
    if brouillon is None:
        return
    gen = st.session_state.get("_s5_gen", 0)
    j = st.session_state.get("_s5_jour", 0)
    jour = brouillon[j]
    for code, _ in donnees.TYPES_REPAS:
        repas = jour[code]
        cle_nom = f"s5_nom_{j}_{code}_g{gen}"
        if cle_nom in st.session_state:
            repas["nom"] = st.session_state[cle_nom]
        n = max(len(repas.get("ingredients") or []), 1)
        lignes = []
        for i in range(n):
            lignes.append({
                "nom": st.session_state.get(
                    f"s5_i_{j}_{code}_{i}_nom_g{gen}", ""),
                "prix": st.session_state.get(
                    f"s5_i_{j}_{code}_{i}_prix_g{gen}"),
                "portionsAchat": st.session_state.get(
                    f"s5_i_{j}_{code}_{i}_pa_g{gen}"),
                "portionsUtilisees": st.session_state.get(
                    f"s5_i_{j}_{code}_{i}_pu_g{gen}"),
            })
        repas["ingredients"] = lignes


def _aller_jour_s5(j):
    _snapshot_s5()
    st.session_state["_s5_jour"] = j


def _ajouter_ingredient_s5(j, code):
    _snapshot_s5()
    st.session_state["_s5_brouillon"][j][code]["ingredients"].append(
        {"nom": "", "prix": None, "portionsAchat": None,
         "portionsUtilisees": None})
    st.session_state["_s5_gen"] = st.session_state.get("_s5_gen", 0) + 1


def _retirer_ingredient_s5(j, code, i):
    _snapshot_s5()
    lignes = st.session_state["_s5_brouillon"][j][code]["ingredients"]
    if 0 <= i < len(lignes):
        del lignes[i]
    st.session_state["_s5_gen"] = st.session_state.get("_s5_gen", 0) + 1


def _menus_nettoyes(brouillon):
    """Retire les lignes d'ingrédients restées complètement vides avant
    l'enregistrement (le dossier reste fidèle à la v1)."""
    import copy
    menus = copy.deepcopy(brouillon)
    for jour in menus:
        for code, _ in donnees.TYPES_REPAS:
            repas = jour[code]
            repas["ingredients"] = [
                l for l in repas.get("ingredients") or []
                if (l.get("nom") or "").strip()
                or (l.get("prix") or 0) > 0
                or (l.get("portionsAchat") or 0) > 0
                or (l.get("portionsUtilisees") or 0) > 0]
    return menus


def _jour_complet(jour):
    for code, _ in donnees.TYPES_REPAS:
        repas = jour.get(code) or {}
        if not (repas.get("nom") or "").strip():
            return False
        lignes = [l for l in repas.get("ingredients") or []
                  if (l.get("nom") or "").strip()]
        if not lignes:
            return False
    return True


def page_s5(compte, dossier, profil):
    _barre_sections("S5", dossier, avant_depart=_snapshot_s5)
    identifiant = compte["identifiant"]
    s5 = donnees.obtenir_s5(dossier)
    if st.session_state.get("_s5_charge") != identifiant:
        st.session_state["_s5_brouillon"] = _copie_menus(s5["menus"])
        st.session_state["_s5_gen"] = 0
        st.session_state["_s5_jour"] = 0
        st.session_state["_s5_charge"] = identifiant
    brouillon = st.session_state["_s5_brouillon"]
    gen = st.session_state["_s5_gen"]
    jour_idx = st.session_state["_s5_jour"]
    transport = s5["transport"]

    if dossier.get("progression", {}).get("S5") == "fait":
        st.success("Ton transport et tes menus sont déjà planifiés. "
                   "Tu peux quand même les corriger ici.")

    st.markdown(
        "<div class='s5-bandeau'>"
        "<div class='magasin'>MARCHÉ DE LA COLOC · CIRCULAIRE DE LA SEMAINE</div>"
        "<h2>S5 · TON TRANSPORT ET TES MENUS</h2>"
        "<div class='aide'>Deux planifications qui reviennent chaque mois : "
        "comment tu te déplaces, et ce que tu manges. Tu commences par "
        "tes deux estimations : elles se verrouillent et débloquent "
        "tout le reste. Choisis ensuite ta "
        "passe de transport. Ensuite, remplis ton semainier : 7 jours, "
        "4 repas par jour, aucune case vide. Pour chaque repas, écris son "
        "nom, puis ses ingrédients : le prix de l'article au magasin, le "
        "nombre de portions dans l'achat et le nombre de portions "
        "utilisées pour ce repas. L'outil divise le prix selon les "
        "portions utilisées : c'est le coût réel de la nourriture mangée. "
        "Si un même article sert dans deux repas (un pain, un bloc de "
        "fromage), inscris-le dans chaque repas où tu l'utilises.</div>"
        "<div class='s5-burst'>7 JOURS<br>28 REPAS</div></div>",
        unsafe_allow_html=True)

    # --- La boucle en 3 temps, volet prédiction. Les deux
    # estimations se verrouillent et débloquent le reste de la
    # section (même règle que la S4, 28 nov. 2026). ---
    estimations = s5.get("estimations") or {}
    verrouillees = (estimations.get("epicerie_semaine") is not None
                    and estimations.get("transport_mois") is not None)
    with st.container(key="s5_estimations"):
        st.markdown(
            "<div class='passe-titre'>AVANT DE PLANIFIER : TES "
            "ESTIMATIONS</div>"
            "<div class='pf-note'>Écris tes estimations d'abord, "
            "sans calculer. Dès que tu les verrouilles, le reste de "
            "la section se débloque, et elles ne pourront plus être "
            "changées. À la fin de la section, tu les compareras "
            "aux vrais totaux et tu expliqueras l'écart.</div>",
            unsafe_allow_html=True)
        if verrouillees:
            st.markdown(
                "<div class='pf-note'>TES ESTIMATIONS (verrouillées) : "
                "épicerie, une semaine pour 2 : <b>"
                + fmt_montant(estimations.get("epicerie_semaine"))
                + "</b> · transport, un mois : <b>"
                + fmt_montant(estimations.get("transport_mois"))
                + "</b> : écrites avant de planifier, elles ne "
                  "peuvent plus changer.</div>",
                unsafe_allow_html=True)
        else:
            col_est1, col_est2 = st.columns(2)
            with col_est1:
                st.number_input(
                    "Une semaine d'épicerie pour 2 personnes coûtera "
                    "environ combien ? ($)",
                    value=estimations.get("epicerie_semaine"),
                    min_value=0.0, step=5.0, format="%.2f",
                    key="s5_est_epicerie")
            with col_est2:
                st.number_input(
                    "Te déplacer pendant un mois te coûtera environ "
                    "combien ? ($)",
                    value=estimations.get("transport_mois"),
                    min_value=0.0, step=5.0, format="%.2f",
                    key="s5_est_transport")
            if st.button("Verrouiller mes estimations",
                         type="primary", key="s5_verrouiller_est"):
                epi = st.session_state.get("s5_est_epicerie")
                tra = st.session_state.get("s5_est_transport")
                if (not epi or float(epi) <= 0
                        or not tra or float(tra) <= 0):
                    st.error("Écris tes deux estimations, chacune "
                             "plus grande que 0 $ : elles comptent.")
                else:
                    s5_ver = donnees.obtenir_s5(dossier)
                    s5_ver["estimations"] = {
                        "epicerie_semaine": float(epi),
                        "transport_mois": float(tra)}
                    donnees.enregistrer_s5(MAGASIN, identifiant,
                                           s5_ver)
                    st.rerun()
    if not verrouillees:
        return

    # --- La passe de transport. ---
    modes = list(donnees.MODES_TRANSPORT)
    mode_stocke = transport.get("mode") or ""
    with st.container(key="s5_passe"):
        st.markdown("<div class='passe-titre'>LAISSEZ-PASSER · "
                    "TROIS-RIVIÈRES</div>", unsafe_allow_html=True)
        mode_vif = st.session_state.get("s5_mode", mode_stocke)
        couleurs_mode = {"a-pied": ("#2E7D32", "#FFFFFF"),
                         "velo": ("#F2A007", "#14161C"),
                         "autobus-sttr": ("#00549A", "#FFFFFF"),
                         "auto": ("#546E7A", "#FFFFFF")}
        fond, encre = couleurs_mode.get(mode_vif, ("#37474F", "#FFFFFF"))
        cout_vif = st.session_state.get("s5_cout", transport.get("cout"))
        prix_txt = (fmt_montant(cout_vif) + " / mois"
                    if cout_vif else "À CHOISIR")
        nom_mode = donnees.MODES_TRANSPORT.get(
            mode_vif, "CHOISIS TA PASSE")
        st.markdown(
            f"<div class='s5-mode-band' style='background:{fond};color:{encre}'>"
            f"<span class='mode'>{nom_mode.upper()}</span>"
            f"<span class='prix'>{prix_txt}</span></div>",
            unsafe_allow_html=True)
        st.selectbox(
            "Choisis ta passe (ton mode de transport)",
            modes,
            index=modes.index(mode_stocke) if mode_stocke in modes else None,
            placeholder="Choisis ton mode de transport",
            format_func=lambda m: donnees.MODES_TRANSPORT[m],
            key="s5_mode")
        st.number_input(
            "Coût mensuel de ton transport ($)",
            min_value=0.0, step=1.0,
            value=float(transport["cout"]) if transport.get("cout") else None,
            placeholder="Ex. 81",
            help="Repère STTR : laissez-passer mensuel général 81 $ par "
                 "mois en 2026. À pied, ça peut être 0 $.",
            key="s5_cout")
        st.text_area(
            "Pourquoi ce transport ? (justification)",
            value=transport.get("justification") or "",
            placeholder="Ex. Le cégep est à 25 minutes à pied, "
                        "l'autobus passe aux 30 minutes...",
            key="s5_justif")

    def _lire_transport():
        return {
            "mode": st.session_state.get("s5_mode", mode_stocke) or "",
            "cout": st.session_state.get("s5_cout", transport.get("cout")),
            "justification": st.session_state.get(
                "s5_justif", transport.get("justification") or ""),
        }

    # --- Le semainier : un onglet par jour. ---
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    colonnes_jours = st.columns(7)
    for j, nom_jour in enumerate(donnees.JOURS):
        with colonnes_jours[j]:
            coche = " ✓" if _jour_complet(brouillon[j]) else ""
            st.button(f"{nom_jour}{coche}", key=f"s5_jour_btn_{j}",
                      type="primary" if j == jour_idx else "secondary",
                      on_click=_aller_jour_s5, args=(j,),
                      use_container_width=True)

    # --- La liste du jour, sur le papier ligné. ---
    jour = brouillon[jour_idx]
    with st.container(key="s5_liste"):
        remplis = sum(1 for c, _ in donnees.TYPES_REPAS
                      if (jour[c].get("nom") or "").strip())
        st.markdown(
            f"<div class='s5-jour-titre'>{donnees.JOURS[jour_idx]}</div>"
            f"<div class='pf-note'>{remplis} repas sur 4 nommés pour "
            "cette journée.</div>",
            unsafe_allow_html=True)
        for code, libelle in donnees.TYPES_REPAS:
            repas = jour[code]
            st.markdown(f"<div class='s5-repas-titre'>{libelle.upper()}</div>",
                        unsafe_allow_html=True)
            st.text_input(
                f"Nom du repas ({libelle.lower()})",
                value=repas.get("nom") or "",
                placeholder="Ex. Spaghetti sauce à la viande",
                key=f"s5_nom_{jour_idx}_{code}_g{gen}")
            lignes = repas.get("ingredients") or []
            if not lignes:
                lignes = [{"nom": "", "prix": None, "portionsAchat": None,
                           "portionsUtilisees": None}]
            lignes_lues = []
            for i, ligne in enumerate(lignes):
                c_nom, c_prix, c_pa, c_pu, c_cout, c_ret = st.columns(
                    [3.1, 1.25, 1.3, 1.3, 1.15, 0.95])
                with c_nom:
                    st.text_input(
                        "Ingrédient", value=ligne.get("nom") or "",
                        placeholder="Ex. Pâtes (boîte)",
                        key=f"s5_i_{jour_idx}_{code}_{i}_nom_g{gen}",
                        label_visibility="collapsed" if i else "visible")
                with c_prix:
                    st.number_input(
                        "Prix ($)", min_value=0.0, step=0.25,
                        value=(float(ligne["prix"])
                               if ligne.get("prix") else None),
                        placeholder="0,00",
                        key=f"s5_i_{jour_idx}_{code}_{i}_prix_g{gen}",
                        label_visibility="collapsed" if i else "visible")
                with c_pa:
                    st.number_input(
                        "Portions achetées", min_value=0.0, step=1.0,
                        value=(float(ligne["portionsAchat"])
                               if ligne.get("portionsAchat") else None),
                        placeholder="Ex. 6",
                        key=f"s5_i_{jour_idx}_{code}_{i}_pa_g{gen}",
                        label_visibility="collapsed" if i else "visible")
                with c_pu:
                    st.number_input(
                        "Portions utilisées", min_value=0.0, step=1.0,
                        value=(float(ligne["portionsUtilisees"])
                               if ligne.get("portionsUtilisees") else None),
                        placeholder="Ex. 2",
                        key=f"s5_i_{jour_idx}_{code}_{i}_pu_g{gen}",
                        label_visibility="collapsed" if i else "visible")
                with c_cout:
                    lu = {"prix": st.session_state.get(
                              f"s5_i_{jour_idx}_{code}_{i}_prix_g{gen}",
                              ligne.get("prix")),
                          "portionsAchat": st.session_state.get(
                              f"s5_i_{jour_idx}_{code}_{i}_pa_g{gen}",
                              ligne.get("portionsAchat")),
                          "portionsUtilisees": st.session_state.get(
                              f"s5_i_{jour_idx}_{code}_{i}_pu_g{gen}",
                              ligne.get("portionsUtilisees"))}
                    lignes_lues.append(lu)
                    st.markdown(
                        "<div class='s5-repas-cout'>"
                        + ("Coût" if i == 0 else "") + "<br>"
                        + fmt_montant(donnees.cout_ingredient(lu)) + "</div>",
                        unsafe_allow_html=True)
                with c_ret:
                    if i == 0:
                        st.markdown("<div class='s5-repas-cout'> </div>",
                                    unsafe_allow_html=True)
                    st.button("Retirer", key=f"s5_ret_{jour_idx}_{code}_{i}",
                              on_click=_retirer_ingredient_s5,
                              args=(jour_idx, code, i))
            cout_repas = sum(
                donnees.cout_ingredient(l) for l in lignes_lues)
            col_vide, col_btn, col_cout = st.columns([2.2, 1.6, 1.4])
            with col_btn:
                st.button("+ Un ingrédient de plus",
                          key=f"s5_ajout_{jour_idx}_{code}",
                          on_click=_ajouter_ingredient_s5,
                          args=(jour_idx, code))
            with col_cout:
                st.markdown(
                    "<div class='s5-repas-cout'>Coût de ce repas "
                    f"(2 pers.) : {fmt_montant(cout_repas)}</div>",
                    unsafe_allow_html=True)
        # Totaux de la semaine, lus sur les menus fusionnés.
        _snapshot_s5()
        totaux = donnees.calculer_epicerie(
            _menus_nettoyes(st.session_state["_s5_brouillon"]))
        bas, haut = donnees.FOURCHETTE_EPICERIE
        alerte = ""
        if 0 < totaux["achats_totale"] and not (
                bas <= totaux["achats_totale"] <= haut):
            alerte = ("<div class='s5-alerte'>Repère : les achats d'une "
                      "semaine pour 2 personnes coûtent entre 120 $ et "
                      "190 $. Vérifie ta liste.</div>")
        st.markdown(
            "<div class='s5-totaux'>"
            "<div class='ligne'><span>Achats inscrits dans les menus "
            f"(2 personnes)</span><span>{fmt_montant(totaux['achats_totale'])}</span></div>"
            "<div class='ligne'><span>Nourriture utilisée dans la semaine "
            f"(2 personnes)</span><span>{fmt_montant(totaux['semaine_utilisee'])}</span></div>"
            "<div class='ligne'><span>Ta part de nourriture utilisée "
            f"(50 %)</span><span>{fmt_montant(totaux['semaine_part'])}</span></div>"
            "<div class='ligne grand'><span>Ta part pour le mois "
            f"(semaine utilisée x 4,33)</span><span>{fmt_montant(totaux['mois_part'])}</span></div>"
            "</div>" + alerte,
            unsafe_allow_html=True)
        explications = s5.get("explications") or {}
        st.text_area(
            "Épicerie : explique l'écart entre ton estimation et le "
            "total de ta semaine type (ou réponds : et si ton coloc "
            "mangeait deux fois plus de viande, qu'est-ce qui "
            "changerait ?)",
            value=explications.get("epicerie") or "",
            key="s5_exp_epicerie",
            placeholder="Ex. J'avais sous-estimé les collations et "
                        "les produits ménagers qui se glissent dans "
                        "le panier.")
        st.text_area(
            "Transport : explique l'écart entre ton estimation et "
            "le coût de la passe choisie (ou réponds : et si le "
            "cégep était à 40 minutes de route, quel mode "
            "choisirais-tu ?)",
            value=explications.get("transport") or "",
            key="s5_exp_transport",
            placeholder="Ex. Je pensais marcher partout, mais "
                        "l'hiver à Trois-Rivières, la passe "
                        "d'autobus vaut son prix.")

    def _enregistrer():
        _snapshot_s5()
        s5_neuf = {
            "transport": _lire_transport(),
            "estimations": {
                "epicerie_semaine": st.session_state.get(
                    "s5_est_epicerie",
                    (s5.get("estimations") or {}).get(
                        "epicerie_semaine")),
                "transport_mois": st.session_state.get(
                    "s5_est_transport",
                    (s5.get("estimations") or {}).get(
                        "transport_mois")),
            },
            "explications": {
                "epicerie": st.session_state.get(
                    "s5_exp_epicerie",
                    (s5.get("explications") or {}).get("epicerie", "")),
                "transport": st.session_state.get(
                    "s5_exp_transport",
                    (s5.get("explications") or {}).get("transport", "")),
            },
            "menus": _menus_nettoyes(
                st.session_state["_s5_brouillon"])}
        donnees.enregistrer_s5(MAGASIN, identifiant, s5_neuf)
        return s5_neuf

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    col_enr, col_term = st.columns(2)
    with col_enr:
        if st.button("Enregistrer", use_container_width=True,
                     key="s5_enregistrer"):
            _enregistrer()
            st.success("Ton transport et tes menus sont enregistrés.")
    with col_term:
        if st.button("J'ai terminé ma semaine", type="primary",
                     use_container_width=True, key="s5_terminer"):
            s5_neuf = _enregistrer()
            manquants = donnees.s5_manquants(s5_neuf)
            if manquants:
                st.error("Il te manque des choses avant de terminer :")
                for manque in manquants:
                    st.warning(manque)
            else:
                donnees.marquer_section_faite(MAGASIN, identifiant, "S5")
                st.success("S5 terminée. Ta semaine est planifiée "
                           "au complet!")
                aller("accueil")



def page_sections(compte, dossier, profil):
    """Mes sections : la liste de déménagement épinglée sur la
    porte. Chaque section est un billet de la liste, avec ses
    points et, si elle est commencée, ce qu'il reste à faire."""
    progression = dossier.get("progression", {})
    completions = dossier.get("completions") or {}
    courante = donnees.section_courante(dossier)
    points = {"S1": 3, "S2": 15, "S3": 30, "S4": 15, "S5": 15,
              "S6": 16, "S7": 6}
    univers = {"S1": "La fiche de ton cas",
               "S2": "Les petites annonces",
               "S3": "Le jour d'emménagement",
               "S4": "Le pic à factures",
               "S5": "Le panier et la passe",
               "S6": "Le cahier de comptes",
               "S7": "Le mot de la fin"}
    manquants = {
        "S2": donnees.s2_manquants(donnees.obtenir_s2(dossier)),
        "S3": donnees.s3_manquants(donnees.obtenir_s3(dossier)),
        "S4": donnees.s4_manquants(donnees.obtenir_s4(dossier)),
        "S5": donnees.s5_manquants(donnees.obtenir_s5(dossier)),
        "S6": donnees.s6_manquants(
            donnees.obtenir_s6(dossier),
            donnees.budget_mensuel(dossier, profil)),
    }
    s6 = donnees.obtenir_s6(dossier)
    s7 = donnees.obtenir_s7(dossier)
    _s2 = donnees.obtenir_s2(dossier)
    _s3 = donnees.obtenir_s3(dossier)
    _s4 = donnees.obtenir_s4(dossier)
    _s5 = donnees.obtenir_s5(dossier)
    commencee = {
        "S2": bool(_s2.get("choix") is not None
                   or any((a or {}).get("adresse")
                          or (a or {}).get("loyer")
                          for a in _s2.get("annonces") or [])),
        "S3": bool(any(_s3.get("choix", {}).get(p)
                       for p in _s3.get("choix", {}))
                   or _s3.get("electro")),
        "S4": any(((_s4.get(bloc) or {}).get(champ))
                  for bloc, champ in
                  (("electricite", "taille"),
                   ("internet", "fournisseur"),
                   ("cellulaire", "fournisseur"),
                   ("assurance", "compagnie"))),
        "S5": bool((_s5.get("transport") or {}).get("mode")
                   or any((((j or {}).get(r) or {}).get("nom") or "")
                          .strip()
                          for j in _s5.get("menus") or []
                          for r in ("dejeuner", "diner", "souper",
                                    "collations"))),
        "S6": any((s6.get(c) or "") for c in
                  ("plus_gros_poste", "explication_ecart",
                   "ajustement")),
        "S7": any((s7.get(c) or "") for c in
                  ("appris", "decision_couteuse", "conseil")),
    }
    nb_faites = sum(1 for c, _ in donnees.SECTIONS
                    if progression.get(c) == "fait")
    segs = "".join(
        "<span class='fait'></span>" if progression.get(c) == "fait"
        else "<span></span>" for c, _ in donnees.SECTIONS)
    if courante:
        nom_courante = dict(donnees.SECTIONS)[courante]
        phrase = (f"La prochaine : {courante}, {nom_courante}. "
                  "C'est elle qui t'attend.")
    else:
        phrase = "Tout est fait. Beau travail!"
    porte = st.container(key="porte_sections")
    porte.markdown(
        "<div class='porte-aimants'>"
        "<span class='porte-aimant rouge'></span>"
        "<span class='porte-aimant bleu'></span>"
        "<span class='porte-aimant jaune'></span>"
        "<span class='porte-aimant vert'></span></div>",
        unsafe_allow_html=True)
    porte.markdown(
        "<section class='liste-entete'>"
        "<div class='mention'>ÉPINGLÉE SUR LA PORTE · TON TRAVAIL"
        ", SECTION PAR SECTION</div>"
        "<h2>TA LISTE DE DÉMÉNAGEMENT</h2>"
        f"<div class='liste-segs'>{segs}</div>"
        "<div class='liste-chips'>"
        f"<span class='liste-chip faites'>{nb_faites} faite"
        f"{'s' if nb_faites > 1 else ''} sur 7</span>"
        f"<span class='liste-chip reste'>{7 - nb_faites} à faire"
        "</span></div>"
        f"<div class='liste-prochaine-txt'>{phrase}</div>"
        "</section>", unsafe_allow_html=True)
    for code, nom in donnees.SECTIONS:
        etat = progression.get(code, "a_faire")
        fait = etat == "fait"
        comp = completions.get(code) or {}
        chips = [f"<span class='sec-chip points'>vaut "
                 f"{points[code]} points</span>"]
        reste_html = ""
        tampon = ""
        if fait:
            texte_tampon = "TERMINÉE"
            if comp.get("date"):
                texte_tampon += f" · {comp['date']}"
            tampon = (f"<div class='sec-tampon'>"
                      f"{texte_tampon}</div>")
        else:
            if code == courante:
                tampon = ("<div class='sec-prochaine'>"
                          "LA PROCHAINE</div>")
            if commencee.get(code) and manquants.get(code):
                chips.append(
                    "<span class='sec-chip commencee'>Commencée"
                    "</span>")
                exemples = [e if len(e) <= 80 else e[:77] + "…"
                            for e in manquants[code][:3]]
                reste_html = (
                    "<div class='sec-reste'>Il te reste : "
                    + " · ".join(html.escape(e) for e in exemples)
                    + (f" · et {len(manquants[code]) - 3} autre"
                       f"{'s' if len(manquants[code]) - 3 > 1 else ''}"
                       " chose" if len(manquants[code]) > 3
                       else "")
                    + "</div>")
        with porte.container(key=f"sec_{code.lower()}"):
            st.markdown(
                f"<div class='sec-univers'>{univers[code]}</div>"
                f"<div class='sec-titre'>{code} · {nom}</div>"
                f"<div class='sec-aide'>"
                f"{html.escape(AIDES_ETAPES[code])}</div>"
                f"<div class='sec-chips'>{''.join(chips)}</div>"
                + reste_html + tampon,
                unsafe_allow_html=True)
            if st.button(f"Ouvrir la {code}",
                         key=f"ouvrir_{code.lower()}"):
                aller(code.lower())


def page_attente(titre, texte, phase):
    st.markdown(
        f"<section class='carte'><h2>{titre}</h2><div>{texte}</div></section>",
        unsafe_allow_html=True)
    st.caption(f"Page en construction ({phase}).")


# ---------------------------------------------------------------- page guide
def page_guide(compte, dossier, profil):
    """Le mode d'emploi du jeu, en langage simple : la marche à
    suivre complète, pour que le projet soit compris de tous,
    pas seulement les sections."""
    etapes = [
        ("Ton but",
         "Tu prépares ton premier appartement, en colocation à "
         "Trois-Rivières. Ton personnage, c'est le cas que tu as "
         "pigé en classe : sa paie, son épargne de départ, son "
         "coloc. Ton travail : monter un dossier complet et "
         "réaliste, section par section."),
        ("Travaille dans l'ordre, à ton rythme",
         "Le projet se fait surtout à la maison. Fais les "
         "sections <b>dans l'ordre, de S1 à S7</b> : chacune "
         "nourrit la suivante. Il n'y a <b>aucune date "
         "imposée</b> : tu avances à ton rythme, sans attendre. "
         "Sur ta porte et dans Mes sections, tu vois en tout "
         "temps <b>ce qu'il te reste à faire</b>."),
        ("S1 et S2 : ton profil et ton logement",
         "<b>S1</b> : lis ton profil en entier, réponds à "
         "l'entente de colocation avec ton coloc. <b>S2</b> : "
         "compare <b>3 annonces réelles</b> de 4 et demi à "
         "Trois-Rivières (loyer, inclusions, distance), choisis-en "
         "une et justifie ton choix, capture à l'appui."),
        ("S3 : ton installation, par menus",
         "Pour chaque élément de chaque pièce, tu choisis un "
         "niveau dans un menu : <b>Économique</b> (usagé), "
         "<b>Standard</b> (neuf d'entrée de gamme) ou "
         "<b>Confort</b> (neuf supérieur). Les prix sont affichés. "
         "Dans les pièces communes, ta part est la moitié ; ta "
         "chambre, c'est 100 % pour toi. Ta part doit rester "
         "entre <b>1 800 $ et 2 750 $</b> : en dessous de "
         "1 800 $, l'appartement n'est pas vraiment équipé pour "
         "durer ; si tu dépasses 2 750 $, tu dois redescendre "
         "quelque part. Maximum 3 éléments Confort. Tu commences "
         "par ton estimation et tes 3 priorités, avant de "
         "regarder les prix. À la fin, "
         "tu nommes tes "
         "<b>3 concessions</b> et tu les expliques : c'est ton "
         "jugement qui est noté."),
        ("S4, S5, S6 : prédire, calculer, expliquer",
         "Pour les calculs, c'est toujours la même boucle en "
         "3 temps. <b>1.</b> Tu <b>prédis</b> : avant de voir le "
         "chiffre, tu estimes (ta part d'électricité, ta semaine "
         "d'épicerie, ton solde de fin de mois). <b>2.</b> "
         "L'application <b>calcule et décompose</b> en langage "
         "simple : les deux tranches du tarif d'Hydro-Québec, "
         "les taxes, la part de ton coloc, chaque poste de ton "
         "budget. <b>3.</b> Tu <b>expliques l'écart</b> entre ton "
         "estimation et le résultat, en une ou deux phrases. "
         "C'est cette réflexion-là qui montre que tu comprends "
         "tes chiffres."),
        ("S6 : ton budget, assemblé pour toi",
         "L'application assemble ton budget avec TES chiffres "
         "des sections précédentes : le mois type, le premier "
         "mois (le loyer complet et l'installation tombent "
         "ensemble) et l'année. Tu identifies ton <b>plus gros "
         "poste de dépense</b>. Si ton budget est "
         "<b>déficitaire</b>, tu choisis un ajustement concret "
         "et tu le justifies : un budget dans le rouge sans "
         "explication ne passe pas."),
        ("S7 : ta réflexion",
         "Le mot de la fin : ce que l'argent t'a appris, ta "
         "décision la plus coûteuse et ton conseil à ton moi de "
         "mars. Écris vrai, en tes mots."),
        ("Ce que ton enseignant voit",
         "Ton enseignant voit ton dossier au complet : tes "
         "sections, tes chiffres et tes textes. Il peut "
         "réinitialiser ton mot de passe si tu l'oublies. Rien "
         "ne se fait dans ton dos."),
    ]
    morceaux = [
        "<div class='guide-fiche'>"
        "<div class='mention'>PARTIR EN APPART! · MODE D'EMPLOI</div>"
        "<h2>Comment ça marche</h2>"
        "<div class='intro'>Tout le projet, expliqué simplement, "
        "dans l'ordre. Garde cette page ouverte la première "
        "semaine : après, les gestes deviennent une habitude.</div>"]
    for i, (titre, texte) in enumerate(etapes, start=1):
        morceaux.append(
            f"<div class='guide-etape'><div class='guide-num'>{i}"
            f"</div><div><h3>{titre}</h3><p>{texte}</p></div></div>")
    morceaux.append(
        "<div class='intro' style='margin-top:14px'><b>Perdu ?</b> "
        "Reviens à l'accueil : le gros bouton jaune te mène toujours "
        "à ta prochaine étape, et ta porte te dit ce qu'il te "
        "reste à faire.</div></div>")
    st.markdown("".join(morceaux), unsafe_allow_html=True)
    if st.button("Retour à l'accueil", key="guide_retour"):
        aller("accueil")


def _affiche_points(valeur):
    valeur = float(valeur)
    if valeur == int(valeur):
        return f"{int(valeur)}"
    return f"{valeur:.1f}".replace(".", ",")


# ------------------------------------------------------------------ page S6
def page_s6(compte, dossier, profil):
    _barre_sections("S6", dossier)
    identifiant = compte["identifiant"]
    budget = donnees.budget_mensuel(dossier, profil)
    s6 = donnees.obtenir_s6(dossier)

    st.markdown(
        "<div class='s6-cahier'><h2>S6 · Mon budget</h2>"
        "<div>L'application assemble ton budget avec TES chiffres "
        "des sections S2 à S5. D'abord, estime ton solde de fin de "
        "mois : ton estimation se verrouille et débloque le budget, "
        "impossible de la refaire après l'avoir vu. Ensuite, "
        "regarde le budget ligne par ligne, identifie ton plus "
        "gros poste et explique l'écart avec ton estimation.</div>"
        "</div>", unsafe_allow_html=True)

    # --- Porte : l'estimation du solde d'abord, verrouillée
    # (même règle que les S4 et S5, 28 nov. 2026). ---
    if s6.get("estimation_solde") is None:
        st.markdown(
            "<div class='s6-cahier'><div>Avant tout le reste, "
            "estime, sans regarder de chiffres : à la fin d'un mois "
            "type, il te restera combien ? Dès que tu la verrouilles, "
            "ton budget se débloque, et ton estimation ne pourra "
            "plus être changée.</div></div>",
            unsafe_allow_html=True)
        st.number_input(
            "1. À la fin d'un mois type, il te restera combien ? "
            "($, négatif si tu penses finir dans le rouge)",
            value=None, step=10.0, format="%.2f",
            key="s6_estimation")
        if st.button("Verrouiller mon estimation", type="primary",
                     key="s6_verrouiller_est"):
            valeur = st.session_state.get("s6_estimation")
            if valeur is None:
                st.error("Écris ton estimation, même négative si tu "
                         "penses finir dans le rouge : elle compte.")
            else:
                s6_ver = donnees.obtenir_s6(dossier)
                s6_ver["estimation_solde"] = float(valeur)
                donnees.enregistrer_s6(MAGASIN, identifiant, s6_ver)
                st.rerun()
        return

    estimation = s6.get("estimation_solde")
    st.markdown(
        f"<div class='note-crayon'>1. TON ESTIMATION "
        f"(verrouillée) : {fmt_montant(estimation, signe=True)}, "
        "écrite avant de voir le budget, elle ne peut plus "
        "changer.</div>", unsafe_allow_html=True)

    lignes_html = ["<div class='s6-cahier'><div class='s6-ligne "
                   "entete'><span>Poste</span>"
                   "<span class='chiffre'>Par mois (ta part)</span>"
                   "</div>"]
    lignes_html.append(
        "<div class='s6-ligne'><span><b>Tes revenus</b></span>"
        f"<span class='chiffre'><b>"
        f"{fmt_montant(budget['revenus'], signe=True)}</b></span>"
        "</div>")
    for nom, montant in budget["postes"]:
        lignes_html.append(
            f"<div class='s6-ligne'><span>{nom}</span>"
            f"<span class='chiffre'>"
            f"{fmt_montant(-montant, signe=True)}</span></div>")
    solde = budget["solde_mensuel"]
    lignes_html.append(
        "<div class='s6-ligne'><span><b>Total de tes dépenses</b>"
        "</span>"
        f"<span class='chiffre'><b>"
        f"{fmt_montant(-budget['total_depenses'], signe=True)}"
        "</b></span></div>"
        "<div class='s6-ligne'><span><b>TON SOLDE DU MOIS</b></span>"
        f"<span class='chiffre'><b>"
        f"{fmt_montant(solde, signe=True)}</b></span></div>"
        "</div>")
    st.markdown("".join(lignes_html), unsafe_allow_html=True)

    st.markdown(
        "<div class='s6-cahier'>"
        f"<div class='s6-ligne'><span>Le premier mois, tes sorties : "
        f"le loyer complet ({fmt_montant(budget['loyer_total'])}) "
        f"+ ton installation ({fmt_montant(budget['installation'])}) "
        f"+ tes autres postes du mois = <b>"
        f"{fmt_montant(budget['premier_mois_sorties'])}</b>. "
        f"Ton épargne de départ est de "
        f"{fmt_montant(budget['epargne_depart'])}.</span></div>"
        f"<div class='s6-ligne'><span>Sur une année, ce solde "
        f"mensuel donne : <b>"
        f"{fmt_montant(budget['solde_annuel'], signe=True)}</b> "
        f"(solde du mois x 12).</span></div></div>",
        unsafe_allow_html=True)

    if estimation is not None:
        st.markdown(
            f"<div class='note-crayon'>Ton estimation : "
            f"{fmt_montant(estimation, signe=True)} · Le budget "
            f"calculé : {fmt_montant(solde, signe=True)} · Écart : "
            f"{fmt_montant(solde - float(estimation), signe=True)}"
            "</div>", unsafe_allow_html=True)

    noms_postes = [nom for nom, _m in budget["postes"]]
    plus_gros_defaut = max(budget["postes"],
                           key=lambda p: p[1])[0] if noms_postes else ""
    index_defaut = (noms_postes.index(s6["plus_gros_poste"])
                    if s6.get("plus_gros_poste") in noms_postes
                    else noms_postes.index(plus_gros_defaut)
                    if plus_gros_defaut in noms_postes else 0)
    poste = st.selectbox(
        "2. Ton plus gros poste de dépense, selon toi",
        noms_postes, index=index_defaut, key="s6_poste")
    explication = st.text_area(
        "3. Explique l'écart entre ton estimation et le budget "
        "calculé",
        value=s6.get("explication_ecart", ""), key="s6_explication",
        placeholder="Ex. J'avais oublié l'assurance et le "
                    "cellulaire : à eux deux, c'est presque "
                    "100 $ par mois.")
    ajustement = ""
    justification = ""
    if solde < 0:
        st.markdown(
            "<div class='vie-attente'>Ton budget est "
            f"<b>déficitaire de {fmt_montant(-solde)}</b> par mois : "
            "il faut un ajustement concret, expliqué, pour "
            "terminer la section.</div>", unsafe_allow_html=True)
        ajustement = st.text_input(
            "Ton ajustement concret pour rééquilibrer ton budget",
            value=s6.get("ajustement", ""), key="s6_ajustement",
            placeholder="Ex. Revenir à la passe d'autobus au lieu "
                        "de l'auto : 140 $ de moins par mois.")
        justification = st.text_area(
            "Pourquoi cet ajustement-là ? Qu'est-ce qu'il change, "
            "et qu'est-ce que tu perds en le faisant ?",
            value=s6.get("justification", ""), key="s6_justification",
            placeholder="Ex. L'autobus passe devant le cégep, je "
                        "perds un peu de liberté mais je reviens "
                        "dans le vert.")
    carte_plateforme = donnees.carte_imprevu_pour_cas(
        profil["numero"])
    if carte_plateforme:
        st.markdown(
            "**4. Ton imprévu** : ta carte est intégrée au jeu, "
            "la voici épinglée. Son numéro et son montant sont "
            "déjà inscrits plus bas ; écris ton explication.")
        st.markdown(
            "<div class='imp-carte'>"
            "<div class='imp-entete'>IMPRÉVU · CARTE Nº "
            f"{carte_plateforme['numero']}</div>"
            f"<h3>{carte_plateforme['titre']}</h3>"
            f"<p>{carte_plateforme['texte']}</p>"
            "<div class='imp-montant'>"
            f"{fmt_montant(carte_plateforme['montant'])}</div>"
            f"<p>{carte_plateforme['type']}</p>"
            "</div>", unsafe_allow_html=True)
    else:
        st.markdown(
            "**4. Ton imprévu, pigé en classe** : la carte que tu as "
            "pigée au lancement du projet. Inscris-la ici, puis "
            "explique comment tu l'absorberais pour vrai.")
    imp_numero = st.number_input(
        "Le numéro de ta carte d'imprévu",
        value=(int(s6["imprevu_numero"])
               if s6.get("imprevu_numero")
               else (carte_plateforme["numero"]
                     if carte_plateforme else None)),
        min_value=1, step=1, key="s6_imprevu_numero",
        placeholder="Ex. 7")
    imp_montant = st.number_input(
        "Le montant de ton imprévu ($)",
        value=(float(s6["imprevu_montant"])
               if s6.get("imprevu_montant")
               else (carte_plateforme["montant"]
                     if carte_plateforme else None)),
        min_value=0.0, step=5.0, key="s6_imprevu_montant",
        placeholder="Ex. 240")
    imp_explication = st.text_area(
        "Comment tu l'absorbes : d'où vient l'argent, et ce que "
        "ça change à ton solde",
        value=s6.get("imprevu_explication", ""),
        key="s6_imprevu_explication",
        placeholder="Ex. Ma carte dit 240 $ pour un pneu crevé : "
                    "je le prends dans mon épargne de départ, mon "
                    "premier mois tombe à 350 $, mais mon solde "
                    "mensuel ne change pas.")
    saisie = {
        "estimation_solde": st.session_state.get(
            "s6_estimation", s6.get("estimation_solde")),
        "imprevu_numero": imp_numero,
        "imprevu_montant": imp_montant,
        "imprevu_explication": imp_explication,
        "explication_ecart": explication,
        "plus_gros_poste": poste,
        "ajustement": ajustement or s6.get("ajustement", "")
        if solde >= 0 else ajustement,
        "justification": justification or s6.get("justification", "")
        if solde >= 0 else justification,
    }
    col_enr, col_fin = st.columns(2)
    with col_enr:
        if st.button("Enregistrer mon budget", key="s6_enregistrer",
                     use_container_width=True):
            donnees.enregistrer_s6(MAGASIN, identifiant, saisie)
            st.success("Budget enregistré.")
    with col_fin:
        if st.button("J'ai terminé mon budget", type="primary",
                     key="s6_terminer", use_container_width=True):
            donnees.enregistrer_s6(MAGASIN, identifiant, saisie)
            manques = donnees.s6_manquants(saisie, budget)
            if manques:
                for manque in manques:
                    st.error(manque)
            else:
                donnees.marquer_section_faite(MAGASIN, identifiant,
                                              "S6")
                st.success("S6 terminée. Ton budget est bouclé.")
                aller("accueil")


# ------------------------------------------------------------------ page S7
def page_s7(compte, dossier, profil):
    _barre_sections("S7", dossier)
    identifiant = compte["identifiant"]
    s7 = donnees.obtenir_s7(dossier)
    budget = donnees.budget_mensuel(dossier, profil)
    s6 = donnees.obtenir_s6(dossier)

    st.markdown(
        "<div class='s7-mot'><h2>S7 · Le mot de la fin</h2>"
        "<div>Ta réflexion, épinglée sur la porte comme le premier "
        "jour. Tout ce dont tu as besoin est dessous : tes chiffres "
        "du projet. Relis-toi, puis écris.</div>"
        "</div>", unsafe_allow_html=True)

    st.markdown(
        f"<div class='note-crayon'>Ton projet en chiffres : "
        f"installation {fmt_montant(budget['installation'])} "
        f"(plafond {fmt_montant(donnees.PLAFOND_INSTALLATION)}), "
        f"budget mensuel {fmt_montant(budget['solde_mensuel'], signe=True)}"
        + (f", plus gros poste : {s6.get('plus_gros_poste')}"
           if s6.get("plus_gros_poste") else "")
        + ".</div>", unsafe_allow_html=True)

    appris = st.text_area(
        "Ce que l'argent t'a appris",
        value=s7.get("appris", ""), key="s7_appris",
        placeholder="Ex. : J'ai appris qu'un budget, ce n'est pas "
                    "ce qu'on gagne, c'est ce qui reste après les "
                    "dépenses obligatoires.")
    couteuse = st.text_area(
        "Ta décision la plus coûteuse, et ce que tu feras autrement",
        value=s7.get("decision_couteuse", ""), key="s7_decision",
        placeholder="Ex. : Prendre tout en Confort dans le salon "
                    "m'a forcé à couper dans ma chambre. La "
                    "prochaine fois, je priorise où je passe le "
                    "plus de temps.")
    conseil = st.text_area(
        "Un conseil à ton moi de mars",
        value=s7.get("conseil", ""), key="s7_conseil",
        placeholder="Ex. : Commence par les gros postes, le loyer "
                    "et l'installation, avant de regarder les "
                    "petites dépenses.")
    saisie = {"appris": appris, "decision_couteuse": couteuse,
              "conseil": conseil}
    if st.button("Enregistrer mon mot", key="s7_enregistrer"):
        donnees.enregistrer_s7(MAGASIN, identifiant, saisie)
        st.success("Mot de la fin enregistré.")
    if st.button("J'ai terminé ma réflexion", type="primary",
                 key="s7_terminer", use_container_width=True):
        donnees.enregistrer_s7(MAGASIN, identifiant, saisie)
        manques = donnees.s7_manquants(saisie)
        if manques:
            st.error("Il te manque : " + ", ".join(manques) + ".")
        else:
            donnees.marquer_section_faite(MAGASIN, identifiant, "S7")
            st.success("S7 terminée. Ton dossier est complet!")
            aller("accueil")


# ----------------------------------------------------------------------- main
def main():
    cm = None
    if stx is not None:
        try:
            cm = stx.CookieManager()
        except Exception:
            cm = None
    _traiter_cookie_en_attente(cm)
    restaurer_session(cm)
    if not st.session_state.get("identifiant"):
        ecran_acces()
        st.markdown(
            "<div class='pied'>Partir en appart! : un projet d'éducation "
            "financière. Trois-Rivières, en colocation.</div>",
            unsafe_allow_html=True)
        return

    identifiant = st.session_state["identifiant"]
    compte = MAGASIN.compte_par_identifiant(identifiant)
    dossier = MAGASIN.charger_dossier(identifiant)
    if compte is None or dossier is None:
        deconnecter()
        return
    profil = PROFILS[int(compte["cas_numero"])]

    entete_eleve(compte, profil)
    page = st.session_state.get("page", "accueil")
    barre_navigation(page)

    if page == "accueil":
        page_accueil(compte, dossier, profil)
    elif page == "s1":
        page_s1(compte, dossier, profil)
    elif page == "s2":
        page_s2(compte, dossier, profil)
    elif page == "s3":
        page_s3(compte, dossier, profil)
    elif page == "s4":
        page_s4(compte, dossier, profil)
    elif page == "s5":
        page_s5(compte, dossier, profil)
    elif page == "s6":
        page_s6(compte, dossier, profil)
    elif page == "s7":
        page_s7(compte, dossier, profil)
    elif page == "sections":
        page_sections(compte, dossier, profil)
    elif page == "console":
        page_console(compte)
    elif page == "guide":
        page_guide(compte, dossier, profil)

    with st.container(key="acces_bar"):
        if st.button("Console du prof", key="vers_console"):
            aller("console")

    if MAGASIN.mode == "memoire":
        st.markdown(
            "<div class='pied'>Mode test local : les données sont gardées "
            "en mémoire seulement, le temps de la session.</div>",
            unsafe_allow_html=True)



def _dossier_resume_md(identifiant, groupe, params=None, texte=False):
    """Le dossier résumé d'un élève : progression datée, totaux
    recomptés à partir des sections, budget S6, drapeaux
    d'incomplétude et réflexion S7. En markdown."""
    compte = MAGASIN.compte_par_identifiant(identifiant)
    dossier = MAGASIN.charger_dossier(identifiant) or {}
    profil = PROFILS[int(compte["cas_numero"])]
    budget = donnees.budget_mensuel(dossier, profil)
    s6 = donnees.obtenir_s6(dossier)
    lignes = []
    lignes.append(f"## Dossier résumé : {compte['nom_affiche']}")
    lignes.append(
        f"Groupe {groupe} · Cas {compte['cas_numero']} "
        f"({profil['prenom']}, "
        f"{ {'etudes': 'aux études', 'emploi': 'en emploi'}.get(profil['situation'], profil['situation'])}"
        f") · Revenus du profil : "
        f"{fmt_montant(donnees.revenus_mensuels(profil))} par mois "
        f"· Épargne de départ : "
        f"{fmt_montant(profil['epargne_depart'])}")
    nb_co, prem_co, dern_co = donnees.resume_connexions(dossier)
    lignes.append("**Journal de bord des connexions**")
    if nb_co == 0:
        lignes.append("- Aucune connexion consignée (le journal "
                      "commence le 28 novembre 2026).")
    else:
        lignes.append(f"- {nb_co} connexion"
                      f"{'s' if nb_co > 1 else ''} · première le "
                      f"{prem_co} · dernière le {dern_co}")
        for e in dossier.get("connexions") or []:
            if isinstance(e, dict):
                lignes.append(f"- {e.get('quand', '')} "
                              f"({e.get('mode', '')})")
    lignes.append("**Sections**")
    completions = dossier.get("completions") or {}
    progression = dossier.get("progression") or {}
    for code, nom in donnees.SECTIONS:
        fait = progression.get(code) == "fait"
        comp = completions.get(code) or {}
        detail = ""
        if fait and comp.get("date"):
            detail = f"terminée le {comp['date']}"
        lignes.append(f"- {code} {nom} : "
                      f"{'faite. ' if fait else 'à faire. '}{detail}")
    s3 = donnees.obtenir_s3(dossier)
    lignes.append(
        f"**Totaux recomptés** : installation "
        f"{fmt_montant(donnees.total_installation(s3))} (plafond "
        f"{fmt_montant(donnees.PLAFOND_INSTALLATION)}) · budget "
        f"mensuel : revenus {fmt_montant(budget['revenus'])}, "
        f"dépenses {fmt_montant(budget['total_depenses'])}, solde "
        f"{fmt_montant(budget['solde_mensuel'], signe=True)} · "
        f"premier mois (sorties) : "
        f"{fmt_montant(budget['premier_mois_sorties'])}")
    if s6.get("imprevu_numero") or s6.get("imprevu_montant"):
        lignes.append(
            f"**Imprévu S6 (carte pigée en classe)** : carte "
            f"nº {s6.get('imprevu_numero')} · "
            f"{fmt_montant(s6.get('imprevu_montant') or 0)} · "
            f"{s6.get('imprevu_explication', '')}")
    if s3.get("estimation"):
        lignes.append(
            f"**Estimation S3 (avant les prix)** : "
            f"{fmt_montant(s3['estimation'])} · total réel : "
            f"{fmt_montant(donnees.total_installation(s3))}")
    prios = [p for p in s3.get("priorites") or []
             if (p or "").strip()]
    if prios:
        lignes.append(
            "**Priorités S3 déclarées** : " + " · ".join(prios))
    s1 = donnees.obtenir_s1(dossier)
    if (s1.get("entente") or "").strip():
        lignes.append(
            f"**Entente de colocation (S1)** : {s1['entente']}")
    if s6.get("plus_gros_poste"):
        lignes.append(
            f"Plus gros poste selon l'élève : "
            f"{s6['plus_gros_poste']}.")
    if s6.get("explication_ecart"):
        lignes.append(
            f"Explication de l'écart (S6) : "
            f"{s6['explication_ecart']}")
    if budget["solde_mensuel"] < 0:
        lignes.append(
            f"Budget déficitaire : ajustement de l'élève : "
            f"{s6.get('ajustement') or '(non écrit)'} · "
            f"justification : {s6.get('justification') or '(non écrite)'}")
    concessions = [c for c in s3.get("concessions") or []
                   if (c.get("quoi") or "").strip()]
    if concessions:
        lignes.append("**Concessions S3**")
        for c in concessions:
            lignes.append(f"- {c.get('quoi')} : "
                          f"{c.get('explication')}")
    drapeaux = []
    if donnees.s2_manquants(donnees.obtenir_s2(dossier)):
        drapeaux.append("S2 incomplète")
    if donnees.s3_manquants(s3):
        drapeaux.append("S3 incomplète ou au-dessus du plafond")
    if donnees.s4_manquants(donnees.obtenir_s4(dossier)):
        drapeaux.append("S4 incomplète")
    if donnees.s5_manquants(donnees.obtenir_s5(dossier)):
        drapeaux.append("S5 incomplète")
    if donnees.s6_manquants(s6, budget):
        drapeaux.append("S6 incomplète")
    lignes.append("**Drapeaux** : "
                  + (" ; ".join(drapeaux) if drapeaux else "aucun."))
    s7 = donnees.obtenir_s7(dossier)
    if any((s7.get(cle) or "").strip()
           for cle in ("appris", "decision_couteuse", "conseil")):
        lignes.append("**Réflexion S7**")
        lignes.append(f"- Ce que l'argent lui a appris : "
                      f"{s7.get('appris', '')}")
        lignes.append(f"- Décision la plus coûteuse : "
                      f"{s7.get('decision_couteuse', '')}")
        lignes.append(f"- Conseil à son moi de mars : "
                      f"{s7.get('conseil', '')}")
    return "\n\n".join(lignes)


def _mod_head(titre, led="vert", aide=None):
    """En-tête d'un module de la console : voyant + titre du panneau."""
    st.markdown(
        f'<div class="mod-head"><span class="led {led}"></span>'
        f'<span class="mod-titre">{titre}</span></div>',
        unsafe_allow_html=True)
    if aide:
        st.markdown(f'<div class="mod-aide">{aide}</div>',
                    unsafe_allow_html=True)


def page_console(compte):
    if st.button("Retour à l'accueil"):
        aller("accueil")
    with st.container(key="console_panneau"):
        st.markdown(
            '<div class="console-tete"><span class="led vert gros"></span>'
            '<div><div class="console-titre">Console du prof</div>'
            '<div class="console-sous">Le panneau de contrôle de la '
            'classe : surveiller, décider, agir.</div></div></div>',
            unsafe_allow_html=True)
        if not st.session_state.get("console_ok"):
            code = st.text_input("Code du prof", type="password",
                                 key="console_code")
            if st.button("Ouvrir la console"):
                _code_attendu = st.secrets.get("CODE_PROF_APPART")
                if _code_attendu and (code or "").strip() == \
                        str(_code_attendu).strip():
                    st.session_state["console_ok"] = True
                    st.rerun()
                else:
                    st.error("Code incorrect.")
            return

        # Le groupe se choisit une fois, en haut du panneau : il
        # vaut pour la vue d'ensemble et la fiche d'un élève.
        groupe = st.selectbox(
            "Groupe affiché (ce choix vaut pour tous les onglets)",
            donnees.GROUPES, key="console_groupe")
        comptes_groupe = MAGASIN.comptes_du_groupe(groupe)
        noms = {c["identifiant"]: c["nom_affiche"]
                for c in comptes_groupe}

        (onglet_vue, onglet_eleve, onglet_journal) = st.tabs(
            ["Vue d'ensemble", "Un élève", "Journal"])

        # -------------------------------------------- Vue d'ensemble
        with onglet_vue:
            _mod_head("La classe", "vert",
                      "Sections terminées, installation et solde de "
                      "budget de chaque élève. Le détail d'un élève "
                      "est dans l'onglet Un élève.")
            lignes = []
            for c in comptes_groupe:
                d = MAGASIN.charger_dossier(c["identifiant"]) or {}
                faites = sum(
                    1 for v in (d.get("progression") or {}).values()
                    if v == "fait")
                try:
                    profil_e = PROFILS[int(c["cas_numero"])]
                    budget_e = donnees.budget_mensuel(d, profil_e)
                    install_txt = fmt_montant(
                        donnees.total_installation(
                            donnees.obtenir_s3(d)))
                    solde_txt = fmt_montant(
                        budget_e["solde_mensuel"], signe=True)
                except Exception:
                    install_txt = "-"
                    solde_txt = "-"
                nb_co, _prem, dern = donnees.resume_connexions(d)
                lignes.append({
                    "Élève": c["nom_affiche"],
                    "Cas": c["cas_numero"],
                    "Sections": f"{faites}/7",
                    "Installation (part)": install_txt,
                    "Solde mensuel (S6)": solde_txt,
                    "Connexions": nb_co,
                    "Dernière connexion": (dern[:16] if dern
                                           else "Aucune"),
                })
            if lignes:
                st.dataframe(lignes, use_container_width=True,
                             hide_index=True)
            else:
                st.markdown(
                    "<div class='mod-aide'>Aucun élève inscrit dans "
                    "ce groupe pour le moment.</div>",
                    unsafe_allow_html=True)

        # ------------------------------------------------- Un élève
        with onglet_eleve:
            if not comptes_groupe:
                st.markdown(
                    "<div class='mod-aide'>Aucun élève dans ce "
                    "groupe.</div>", unsafe_allow_html=True)
            else:
                eleve = st.selectbox(
                    "Élève",
                    [c["identifiant"] for c in comptes_groupe],
                    format_func=lambda i: noms.get(i, i),
                    key="console_eleve")
                _mod_head(f"Fiche de {noms[eleve]}", "vert")
                resume = _dossier_resume_md(eleve, groupe)
                st.markdown(resume)
                st.download_button(
                    "Télécharger le résumé (.md)", resume,
                    file_name=f"resume-{eleve}.md", key="console_dl")
                _mod_head("Journal de bord des connexions", "vert",
                          "Chaque moment où l'élève s'est connecté "
                          "à l'outil, consigné automatiquement. Le "
                          "journal commence le 28 novembre 2026 : "
                          "rien n'est consigné avant.")
                d_eleve = MAGASIN.charger_dossier(eleve) or {}
                journal_e = [e for e in
                             (d_eleve.get("connexions") or [])
                             if isinstance(e, dict)]
                if not journal_e:
                    st.markdown(
                        "<div class='mod-aide'>Aucune connexion "
                        "consignée pour le moment.</div>",
                        unsafe_allow_html=True)
                else:
                    st.markdown(
                        f"<div class='mod-aide'><b>{len(journal_e)} "
                        f"connexion{'s' if len(journal_e) > 1 else ''}"
                        f"</b> · première le "
                        f"{html.escape(str(journal_e[0].get('quand', ''))[:16])}"
                        f" · dernière le "
                        f"{html.escape(str(journal_e[-1].get('quand', ''))[:16])}"
                        "</div>", unsafe_allow_html=True)
                    for e in reversed(journal_e):
                        st.markdown(
                            f"<div class='mod-aide'>"
                            f"{html.escape(str(e.get('quand', ''))[:16])}"
                            f" · {html.escape(str(e.get('mode', '')))}"
                            "</div>", unsafe_allow_html=True)
                _mod_head("Mot de passe oublié", "gris",
                          "Réinitialise le mot de passe de l'élève, "
                          "puis donne-lui le nouveau en personne.")
                nouveau_mdp = st.text_input(
                    "Nouveau mot de passe", key="console_mdp")
                if st.button("Réinitialiser le mot de passe",
                             key="console_mdp_btn"):
                    if len(nouveau_mdp or "") >= \
                            donnees.LONGUEUR_MIN_MOT_DE_PASSE:
                        donnees.reinitialiser_mot_de_passe(
                            MAGASIN, eleve, nouveau_mdp)
                        donnees.consigner_prof(
                            MAGASIN,
                            f"Mot de passe réinitialisé pour "
                            f"{noms[eleve]} (groupe {groupe}).")
                        st.success("Mot de passe réinitialisé.")
                    else:
                        st.error(
                            "Le mot de passe doit avoir au moins "
                            f"{donnees.LONGUEUR_MIN_MOT_DE_PASSE} "
                            "caractères.")

        # -------------------------------------------------- Journal
        with onglet_journal:
            _mod_head("Journal du prof", "gris",
                      "Tes notes de suivi, datées.")
            note = st.text_area("Nouvelle note", key="console_note")
            if st.button("Consigner la note", key="console_note_btn"):
                if (note or "").strip():
                    donnees.consigner_prof(MAGASIN, note.strip())
                    st.success("Note consignée.")
                    st.rerun()
            for e in donnees.lire_journal_prof(MAGASIN):
                st.markdown(
                    f"<div class='mod-aide'><b>"
                    f"{html.escape(str(e.get('date', '')))}</b> · "
                    f"{html.escape(str(e.get('texte', '')))}</div>",
                    unsafe_allow_html=True)

main()
