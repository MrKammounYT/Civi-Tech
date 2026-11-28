import streamlit as st

RISK_COLORS = {
    "Critique": "#E24B4A",
    "Élevé":    "#D85A30",
    "Elev":     "#D85A30",
    "lev":      "#D85A30",
    "Moyen":    "#EF9F27",
    "Faible":   "#1D9E75",
}

RISK_ORDER = ["Faible", "Moyen", "Élevé", "Critique"]


def inject_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /*  Global font, reset & force light theme  */
    *, *::before, *::after { box-sizing: border-box; }
    /* Set Inter on body — inherited by text nodes, NOT overriding icon fonts */
    body {
        font-family: 'Inter', sans-serif;
        color: #1A1916;
    }
    /* Reinforce on Streamlit's main text containers only */
    [data-testid="stMarkdownContainer"],
    [data-testid="stText"],
    [data-testid="stAppViewContainer"] h1,
    [data-testid="stAppViewContainer"] h2,
    [data-testid="stAppViewContainer"] h3,
    [data-testid="stAppViewContainer"] p,
    [data-testid="stAppViewContainer"] label,
    [data-testid="stAppViewContainer"] td,
    [data-testid="stAppViewContainer"] th {
        font-family: 'Inter', sans-serif !important;
        color: #1A1916;
    }

    /*  Hide Streamlit chrome  */
    #MainMenu, footer, [data-testid="stToolbar"],
    [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
        visibility: hidden;
        height: 0;
    }

    /*  Main page background  */
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > .main {
        background-color: #FAFAF8;
    }
    [data-testid="block-container"],
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2rem !important;
        max-width: 1100px;
    }

    /*  Sidebar  */
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child {
        background-color: #F1EFE8 !important;
    }
    [data-testid="stSidebar"] a {
        text-decoration: none !important;
        font-size: 14px !important;
        color: #3A3830 !important;
    }
    [data-testid="stSidebar"] hr {
        border-color: #D8D6CE;
    }

    /*  Buttons  */
    [data-testid="stButton"] button,
    [data-testid="stFormSubmitButton"] button {
        border-radius: 8px !important;
        font-size: 0.83rem !important;
        font-weight: 500 !important;
        border: 1px solid #D3D1C7 !important;
        background: #F1EFE8 !important;
        color: #1A1916 !important;
        transition: background 0.15s;
    }
    [data-testid="stButton"] button:hover,
    [data-testid="stFormSubmitButton"] button:hover {
        background: #E8E6DF !important;
        border-color: #B5B3AB !important;
    }
    [data-testid="stButton"] button[kind="primary"],
    [data-testid="stButton"] button[kind="primary"] *,
    [data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"],
    [data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"] *,
    [data-testid="stFormSubmitButton"] button[kind="primary"],
    [data-testid="stFormSubmitButton"] button[kind="primary"] * {
        background: #1A1916 !important;
        color: #FAFAF8 !important;
        border-color: #1A1916 !important;
    }
    [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stButton"] button[kind="primary"]:hover *,
    [data-testid="stFormSubmitButton"] button:hover,
    [data-testid="stFormSubmitButton"] button:hover * {
        background: #3A3830 !important;
        border-color: #3A3830 !important;
        color: #FAFAF8 !important;
    }

    /*  Inputs / selectbox / text  */
    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stNumberInput"] input {
        background: #FFFFFF !important;
        border: 1px solid #D3D1C7 !important;
        border-radius: 8px !important;
        color: #1A1916 !important;
        font-size: 0.85rem !important;
    }
    [data-testid="stSelectbox"] > div > div {
        background: #FFFFFF !important;
        border: 1px solid #D3D1C7 !important;
        border-radius: 8px !important;
        color: #1A1916 !important;
        font-size: 0.85rem !important;
    }

    /*  Expander  */
    [data-testid="stExpander"] {
        border: 1px solid #E0DDD6 !important;
        border-radius: 10px !important;
        background: #FFFFFF !important;
    }
    [data-testid="stExpander"] summary {
        font-size: 0.88rem !important;
        font-weight: 600 !important;
        color: #1A1916 !important;
    }

    /*  Dataframe / table  */
    [data-testid="stDataFrame"] {
        border-radius: 8px !important;
        border: 1px solid #E0DDD6 !important;
    }

    /*  Metrics (st.metric)  */
    [data-testid="stMetric"] {
        background: #F1EFE8;
        border-radius: 8px;
        padding: 1rem;
    }

    /*  Risk badges  */
    .badge-critique {
        background: #FCEBEB; color: #A32D2D;
        border-radius: 20px; padding: 2px 10px;
        font-size: 12px; font-weight: 600;
        display: inline-block; white-space: nowrap;
    }
    .badge-eleve {
        background: #FAECE7; color: #993C1D;
        border-radius: 20px; padding: 2px 10px;
        font-size: 12px; font-weight: 600;
        display: inline-block; white-space: nowrap;
    }
    .badge-moyen {
        background: #FAEEDA; color: #854F0B;
        border-radius: 20px; padding: 2px 10px;
        font-size: 12px; font-weight: 600;
        display: inline-block; white-space: nowrap;
    }
    .badge-faible {
        background: #E1F5EE; color: #0F6E56;
        border-radius: 20px; padding: 2px 10px;
        font-size: 12px; font-weight: 600;
        display: inline-block; white-space: nowrap;
    }

    /*  Cards  */
    .metric-card {
        background: #F1EFE8;
        border-radius: 8px;
        padding: 1rem;
        border: none;
    }
    .chantier-card {
        background: #FFFFFF;
        border: 1px solid #E0DDD6;
        border-radius: 12px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.75rem;
    }
    .chantier-card:hover {
        box-shadow: 0 4px 16px rgba(0,0,0,0.07);
    }

    /*  Alert rows  */
    .alert-row {
        display: flex;
        align-items: flex-start;
        gap: 0.75rem;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        margin-bottom: 0.4rem;
        background: #F8F7F4;
        border-left: 4px solid transparent;
        font-size: 0.85rem;
        color: #1A1916;
    }
    .alert-critique { border-left-color: #E24B4A; background: #FFF8F8; }
    .alert-eleve    { border-left-color: #D85A30; background: #FFF9F6; }
    .alert-moyen    { border-left-color: #EF9F27; background: #FFFBF4; }
    .alert-faible   { border-left-color: #1D9E75; background: #F4FCF8; }

    /*  Worker table  */
    .worker-row {
        display: flex;
        align-items: center;
        gap: 1rem;
        padding: 0.55rem 0.8rem;
        border-radius: 6px;
        border-bottom: 1px solid #F0EEE8;
        font-size: 0.83rem;
        color: #1A1916;
    }
    .worker-row.critical { background: #FFF5F5; }
    .avatar {
        width: 34px; height: 34px;
        border-radius: 50%;
        background: #E8E6DF;
        display: flex; align-items: center; justify-content: center;
        font-weight: 700; font-size: 0.7rem; color: #5A5750;
        flex-shrink: 0;
    }

    /*  Smartwatch simulator card  */
    .sw-card {
        background: #FFFFFF;
        border: 1px solid #E0DDD6;
        border-radius: 14px;
        padding: 1rem 1.1rem 0.9rem;
        margin-bottom: 0.75rem;
        position: relative;
    }
    .sw-card.sw-critique { border-color: #E24B4A; box-shadow: 0 0 0 2px #FCEBEB; }
    .sw-card.sw-eleve    { border-color: #D85A30; box-shadow: 0 0 0 2px #FAECE7; }
    .sw-card.sw-moyen    { border-color: #EF9F27; box-shadow: 0 0 0 2px #FAEEDA; }
    .sw-card.sw-faible   { border-color: #1D9E75; }
    .sw-header {
        display: flex; align-items: center; gap: 0.6rem;
        margin-bottom: 0.65rem;
    }
    .sw-vitals {
        display: grid; grid-template-columns: 1fr 1fr;
        gap: 0.35rem 0.6rem;
        font-size: 0.78rem;
    }
    .sw-vital-row {
        display: flex; justify-content: space-between;
        align-items: center;
        background: #F8F7F4;
        border-radius: 6px;
        padding: 0.3rem 0.55rem;
    }
    .sw-label { color: #9B9690; font-size: 0.68rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; }
    .sw-value { font-weight: 700; font-size: 0.85rem; }
    .sw-footer {
        margin-top: 0.55rem;
        display: flex; justify-content: space-between; align-items: center;
        font-size: 0.7rem; color: #9B9690;
    }
    .sw-pulse {
        width: 8px; height: 8px; border-radius: 50%;
        background: #1D9E75; display: inline-block;
        animation: pulse 1.5s infinite;
    }
    .sw-pulse.dead { background: #E24B4A; animation: none; }
    @keyframes pulse {
        0%,100% { opacity:1; } 50% { opacity:0.3; }
    }

    /*  Section header  */
    .section-header {
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        color: #9B9690;
        margin: 1.5rem 0 0.6rem 0;
        border-bottom: 1px solid #ECEAE4;
        padding-bottom: 0.3rem;
    }
    </style>
    """, unsafe_allow_html=True)
