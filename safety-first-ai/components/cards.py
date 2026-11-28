from components.style import RISK_COLORS


def risk_badge(level):
    cls = {
        "Critique": "badge-critique",
        "Élevé":    "badge-eleve",
        "Elev":     "badge-eleve",
        "lev":      "badge-eleve",
        "Moyen":    "badge-moyen",
        "Faible":   "badge-faible",
    }.get(level, "badge-faible")
    return f'<span class="{cls}">{level}</span>'


def metric_card(label, value, sublabel=None, risk_level=None):
    border = ""
    if risk_level:
        color = RISK_COLORS.get(risk_level, "#1D9E75")
        border = f"border-top: 3px solid {color};"
    sub = (f'<div style="font-size:0.75rem;color:#9B9690;margin-top:0.15rem">{sublabel}</div>'
           if sublabel else "")
    return f"""
    <div class="metric-card" style="{border}">
        <div style="font-size:0.68rem;color:#9B9690;text-transform:uppercase;
                    letter-spacing:1px;font-weight:600;margin-bottom:0.25rem">{label}</div>
        <div style="font-size:2rem;font-weight:700;color:#1A1916;line-height:1.1">{value}</div>
        {sub}
    </div>"""


def chantier_card(chantier, alert_count=0, worker_count=0):
    badge = risk_badge(chantier.get("score_risque_global", "Faible"))
    statut = chantier.get("statut", "Actif")
    statut_color = {"Actif": "#1D9E75", "Suspendu": "#EF9F27", "Terminé": "#9B9690", "Termine": "#9B9690", "Termin": "#9B9690"}.get(statut, "#9B9690")
    return f"""
    <div class="chantier-card">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem">
            <div style="font-size:0.95rem;font-weight:600;color:#1A1916">{chantier['nom']}</div>
            {badge}
        </div>
        <div style="font-size:0.78rem;color:#6B6860;margin-top:0.3rem">
            {chantier.get('localisation','')} &nbsp;&nbsp; {chantier.get('type_travaux','')}
        </div>
        <div style="display:flex;gap:1.2rem;margin-top:0.65rem;font-size:0.75rem;color:#6B6860;align-items:center">
            <span>{worker_count} travailleurs</span>
            <span>{alert_count} alertes</span>
            <span style="color:{statut_color};font-weight:600;margin-left:auto">{statut}</span>
        </div>
    </div>"""


def worker_row(worker, vitals):
    fn = worker.get("prenom", "?")
    ln = worker.get("nom", "?")
    initials = (fn[0] + ln[0]).upper()

    hr   = vitals.get("heart_rate", "")   if vitals else ""
    o2   = vitals.get("oxygen_level", "") if vitals else ""
    temp = vitals.get("body_temperature", "") if vitals else ""
    mov  = vitals.get("mouvement", "")    if vitals else ""
    fall = vitals.get("fall_detected", 0)  if vitals else 0

    is_crit = vitals and (
        (isinstance(hr,   (int, float)) and hr   > 140) or
        (isinstance(o2,   (int, float)) and o2   < 90)  or
        fall
    )
    row_cls = "worker-row critical" if is_crit else "worker-row"

    def _c(v, warn, crit, hi=True):
        if not isinstance(v, (int, float)):
            return "#1A1916"
        bad  = v > crit if hi else v < crit
        warn_hit = v > warn if hi else v < warn
        return "#E24B4A" if bad else ("#EF9F27" if warn_hit else "#1A1916")

    hr_c   = _c(hr,   100, 130, hi=True)
    o2_c   = _c(o2,   94,  90,  hi=False)
    temp_c = _c(temp, 37.5, 38.5, hi=True)

    epi_b = risk_badge("Critique") if worker.get("epi_status") == "NonConforme" else risk_badge("Faible")
    fall_icon = " [ALERTE CHUTE]" if fall else ""

    return f"""
    <div class="{row_cls}">
        <div class="avatar">{initials}</div>
        <div style="flex:2;min-width:110px">
            <div style="font-weight:600">{fn} {ln}{fall_icon}</div>
            <div style="font-size:0.7rem;color:#9B9690">{worker.get('badge','')}  {worker.get('poste','')}</div>
        </div>
        <div style="flex:1;color:{hr_c};font-weight:600">{hr} bpm</div>
        <div style="flex:1;color:{o2_c};font-weight:600">{o2}%</div>
        <div style="flex:1;color:{temp_c};font-weight:600">{temp}C</div>
        <div style="flex:1;color:#6B6860">{mov}</div>
        <div style="flex:1">{epi_b}</div>
    </div>"""


def smartwatch_card(worker, vitals, status):
    fn = worker.get("prenom", "?")
    ln = worker.get("nom", "?")
    initials = (fn[0] + ln[0]).upper()
    badge_id = worker.get("badge", f"W-{worker.get('id','?')}")

    hr   = vitals.get("heart_rate", "--")   if vitals else "--"
    o2   = vitals.get("oxygen_level", "--") if vitals else "--"
    temp = vitals.get("body_temperature", "--") if vitals else "--"
    br   = vitals.get("breathing_rate", "--") if vitals else "--"
    mov  = vitals.get("mouvement", "--")    if vitals else "--"
    fall = vitals.get("fall_detected", 0)  if vitals else 0

    def _vc(v, warn, crit, hi=True):
        if not isinstance(v, (int, float)):
            return "#1A1916"
        if (v > crit if hi else v < crit):
            return "#E24B4A"
        if (v > warn if hi else v < warn):
            return "#EF9F27"
        return "#1A1916"

    hr_c   = _vc(hr,   100, 130)
    o2_c   = _vc(o2,   94,  90,  hi=False)
    temp_c = _vc(temp, 37.5, 38.5)
    br_c   = _vc(br,   20,  25)

    risk_colors = {
        "Critique": ("#E24B4A", "#FCEBEB", "#A32D2D"),
        "Élevé":    ("#D85A30", "#FAECE7", "#993C1D"),
        "Elev":     ("#D85A30", "#FAECE7", "#993C1D"),
        "lev":      ("#D85A30", "#FAECE7", "#993C1D"),
        "Moyen":    ("#EF9F27", "#FAEEDA", "#854F0B"),
        "Faible":   ("#1D9E75", "#FFFFFF", "#0F6E56"),
    }
    border_c, bg_c, text_c = risk_colors.get(status, ("#E0DDD6", "#FFFFFF", "#1A1916"))
    badge_bg, badge_tc = {
        "Critique": ("#FCEBEB", "#A32D2D"),
        "Élevé":    ("#FAECE7", "#993C1D"),
        "Elev":     ("#FAECE7", "#993C1D"),
        "lev":      ("#FAECE7", "#993C1D"),
        "Moyen":    ("#FAEEDA", "#854F0B"),
        "Faible":   ("#E1F5EE", "#0F6E56"),
    }.get(status, ("#E1F5EE", "#0F6E56"))

    pulse_color = "#E24B4A" if fall else "#1D9E75"
    fall_html = (
        f'<div style="background:#FCEBEB;color:#A32D2D;font-size:0.7rem;font-weight:700;'
        f'border-radius:6px;padding:0.25rem 0.55rem;margin-bottom:0.45rem;text-align:center">'
        f'ALERTE CHUTE DÉTECTÉE</div>'
    ) if fall else ""

    def vital_row(label, value, color):
        return (
            f'<div style="display:flex;justify-content:space-between;align-items:center;'
            f'background:#F8F7F4;border-radius:6px;padding:0.3rem 0.55rem">'
            f'<span style="color:#9B9690;font-size:0.68rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px">{label}</span>'
            f'<span style="font-weight:700;font-size:0.85rem;color:{color}">{value}</span>'
            f'</div>'
        )

    return (
        f'<div style="background:{bg_c};border:1px solid {border_c};border-radius:14px;'
        f'padding:1rem 1.1rem 0.9rem;font-family:Inter,sans-serif">'
        f'{fall_html}'
        f'<div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.65rem">'
        f'<div style="width:34px;height:34px;border-radius:50%;background:#E8E6DF;display:flex;'
        f'align-items:center;justify-content:center;font-weight:700;font-size:0.7rem;'
        f'color:#5A5750;flex-shrink:0">{initials}</div>'
        f'<div style="flex:1">'
        f'<div style="font-weight:600;font-size:0.88rem;color:#1A1916">{fn} {ln}</div>'
        f'<div style="font-size:0.7rem;color:#9B9690">{badge_id} &nbsp; {worker.get("poste","")}</div>'
        f'</div>'
        f'<span style="background:{badge_bg};color:{badge_tc};border-radius:20px;padding:2px 10px;'
        f'font-size:12px;font-weight:600;display:inline-block;white-space:nowrap">{status}</span>'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:0.35rem 0.6rem">'
        f'{vital_row("FC", f"{hr} bpm", hr_c)}'
        f'{vital_row("SpO2", f"{o2}%", o2_c)}'
        f'{vital_row("Temp", f"{temp} °C", temp_c)}'
        f'{vital_row("FR", f"{br} /min", br_c)}'
        f'</div>'
        f'<div style="margin-top:0.55rem;display:flex;justify-content:space-between;'
        f'align-items:center;font-size:0.7rem;color:#9B9690">'
        f'<span><span style="width:8px;height:8px;border-radius:50%;background:{pulse_color};'
        f'display:inline-block"></span> &nbsp;{mov}</span>'
        f'<span>SW-{worker.get("id","?")}</span>'
        f'</div>'
        f'</div>'
    )


def alert_row(alert):
    level = alert.get("risk_level", "Faible")
    cls   = {"Critique": "alert-critique", "Élevé": "alert-eleve", "Elev": "alert-eleve", "lev": "alert-eleve",
             "Moyen": "alert-moyen", "Faible": "alert-faible"}.get(level, "alert-faible")
    badge = risk_badge(level)
    icon  = {"Smartwatch": "SW", "Caméra": "CAM", "Camra": "CAM", "Modèle IA": "IA", "ModleIA": "IA"}.get(alert.get("source", ""), "")
    ts    = str(alert.get("timestamp", ""))[:16]
    return f"""
    <div class="alert-row {cls}">
        <div style="font-size:1.1rem;flex-shrink:0">{icon}</div>
        <div style="flex:1">
            <div style="display:flex;align-items:center;gap:0.5rem;margin-bottom:0.2rem">
                {badge}
                <span style="font-size:0.7rem;color:#9B9690">{alert.get('source','')}</span>
            </div>
            <div style="color:#1A1916">{alert.get('description','')}</div>
            <div style="font-size:0.7rem;color:#9B9690;margin-top:0.15rem">{ts}</div>
        </div>
        <div style="font-size:0.7rem;color:#C0BDB8;flex-shrink:0">#{alert.get('id','')}</div>
    </div>"""
