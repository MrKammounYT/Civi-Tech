import plotly.graph_objects as go
from collections import defaultdict
from components.style import RISK_COLORS, RISK_ORDER

_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter", color="#1A1916", size=12),
    margin=dict(l=10, r=10, t=36, b=10),
    legend=dict(bgcolor="rgba(0,0,0,0)"),
)


def risk_distribution_chart(alerts):
    counts = {r: 0 for r in RISK_ORDER}
    for a in alerts:
        lvl = a.get("risk_level", "Faible")
        if lvl in counts:
            counts[lvl] += 1

    fig = go.Figure(go.Bar(
        x=list(counts.values()),
        y=list(counts.keys()),
        orientation="h",
        marker_color=[RISK_COLORS[r] for r in RISK_ORDER],
        marker_line_width=0,
        text=list(counts.values()),
        textposition="auto",
    ))
    fig.update_layout(
        **_LAYOUT, height=220, showlegend=False,
        title=dict(text="Alertes par niveau de risque", font=dict(size=12, color="#6B6860")),
        xaxis=dict(gridcolor="#F0EEE8", showgrid=True, zeroline=False),
        yaxis=dict(gridcolor="rgba(0,0,0,0)", zeroline=False),
    )
    return fig


def worker_vitals_chart(vitals_history, metric):
    labels = {"heart_rate": "FC (bpm)", "oxygen_level": "SpO2 (%)", "body_temperature": "Température (°C)"}
    colors = {"heart_rate": "#E24B4A",  "oxygen_level": "#00B4D8",  "body_temperature": "#EF9F27"}

    pts = list(reversed(vitals_history))
    xs  = [v.get("timestamp", "")[:19] for v in pts]
    ys  = [v.get(metric)               for v in pts]

    fig = go.Figure(go.Scatter(
        x=xs, y=ys,
        mode="lines+markers",
        line=dict(color=colors.get(metric, "#1D9E75"), width=2),
        marker=dict(size=4),
        name=labels.get(metric, metric),
    ))
    fig.update_layout(
        **_LAYOUT, height=220,
        title=dict(text=labels.get(metric, metric), font=dict(size=12, color="#6B6860")),
        xaxis=dict(gridcolor="#F0EEE8", showticklabels=False, zeroline=False),
        yaxis=dict(gridcolor="#F0EEE8", zeroline=False),
    )
    return fig


def risk_heatmap(predictions):
    matrix = defaultdict(lambda: defaultdict(int))
    for p in predictions:
        t = p.get("type_travaux", "Inconnu")
        r = p.get("score_risque_predicted", "Faible")
        matrix[t][r] += 1

    work_types = sorted(matrix.keys())
    z = [[matrix[t].get(r, 0) for t in work_types] for r in RISK_ORDER]

    fig = go.Figure(go.Heatmap(
        z=z, x=work_types, y=RISK_ORDER,
        colorscale=[
            [0.0,  "#E1F5EE"],
            [0.33, "#EF9F27"],
            [0.66, "#D85A30"],
            [1.0,  "#E24B4A"],
        ],
        text=z, texttemplate="%{text}",
        showscale=True,
    ))
    fig.update_layout(
        **_LAYOUT, height=280,
        title=dict(text="Risques par type de travaux", font=dict(size=12, color="#6B6860")),
    )
    return fig


def shap_bar_chart(shap_values, feature_names):
    colors = ["#E24B4A" if v >= 0 else "#1D9E75" for v in shap_values]
    fig = go.Figure(go.Bar(
        x=shap_values, y=feature_names,
        orientation="h",
        marker_color=colors,
        marker_line_width=0,
    ))
    fig.update_layout(
        **_LAYOUT, height=300,
        title=dict(text="Impact des variables (SHAP)", font=dict(size=12, color="#6B6860")),
        xaxis=dict(gridcolor="#F0EEE8", title="Valeur SHAP", zeroline=True,
                   zerolinecolor="#D3D1C7"),
        yaxis=dict(gridcolor="rgba(0,0,0,0)", zeroline=False),
    )
    return fig


def chantier_risk_gauge(score_global):
    score_map = {"Faible": 15, "Moyen": 42, "Élevé": 68, "Elev": 68, "lev": 68, "Critique": 88}
    score = score_map.get(score_global, 15)
    color = RISK_COLORS.get(score_global, "#1D9E75")

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number=dict(font=dict(size=30, color=color), suffix=" / 100"),
        gauge=dict(
            axis=dict(range=[0, 100], tickcolor="#D3D1C7", tickwidth=1),
            bar=dict(color=color, thickness=0.28),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            steps=[
                dict(range=[0,  33], color="#E1F5EE"),
                dict(range=[33, 66], color="#FAEEDA"),
                dict(range=[66, 100], color="#FCEBEB"),
            ],
            threshold=dict(
                line=dict(color=color, width=3),
                thickness=0.75, value=score,
            ),
        ),
        title=dict(text=f"Risque global : <b>{score_global}</b>",
                   font=dict(size=13, color="#6B6860")),
    ))
    fig.update_layout(**_LAYOUT, height=270)
    return fig
