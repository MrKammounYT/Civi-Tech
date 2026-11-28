"""
smartwatch_simulator.py
=======================
Simulateur de données biométriques en temps réel pour un tableau de bord
de sécurité sur chantier de construction (Streamlit).

Seuils médicaux utilisés
-------------------------
Fréquence cardiaque (bpm)
  Normal   : 60 – 100
  Warning  : 101 – 120  OU  < 50
  Critique : > 120       OU  < 40   (bradycardie sévère incluse)

SpO₂ (%)
  Normal   : 95 – 100
  Warning  : 90 – 94
  Critique : < 90

Température corporelle (°C)
  Normal   : 36.1 – 37.5
  Warning  : 37.6 – 38.5  OU  < 35.5  (hypothermie légère)
  Critique : > 38.5         OU  < 35.0  (hypothermie sévère / hyperthermie)

Fréquence respiratoire (resp/min)
  Normal   : 12 – 20
  Warning  : 21 – 25  (tachypnée modérée)
  Critique : > 25      OU  < 8   (apnée/bradypnée sévère)

Modes de sortie (--mode)
  file      -> écrase data/live_data.json chaque seconde
  stdout    -> NDJSON sur stdout
  websocket -> ws://localhost:8765

Usage :
    python smartwatch_simulator.py --mode file
    python smartwatch_simulator.py --mode stdout
    python smartwatch_simulator.py --mode websocket

Dépendances :
    pip install websockets   # uniquement pour --mode websocket
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Configuration globale
# ---------------------------------------------------------------------------

OUTPUT_DIR            = Path("data")
OUTPUT_FILE           = OUTPUT_DIR / "live_data.json"
WEBSOCKET_HOST        = "localhost"
WEBSOCKET_PORT        = 8765
TICK_INTERVAL         = 1.0   # secondes entre chaque mise a jour
FALL_STOP_THRESHOLD   = 10    # secondes immobiles apres impact -> EMERGENCY
ZONE_ALERT_THRESHOLD  = 2     # nb de travailleurs critiques dans une zone -> ZONE_ALERT

# ---------------------------------------------------------------------------
# Seuils médicaux
# ---------------------------------------------------------------------------

# Frequence cardiaque (bpm)
HR_NORMAL_LOW   = 60
HR_NORMAL_HIGH  = 100
HR_WARN_LOW     = 50    # bradycardie moderee : 40-49
HR_WARN_HIGH    = 120   # tachycardie moderee : 101-120
HR_CRIT_LOW     = 40    # bradycardie severe  : < 40
HR_CRIT_HIGH    = 120   # tachycardie severe  : > 120

# SpO2 (%)
O2_NORMAL_LOW   = 95.0
O2_WARN_LOW     = 90.0
O2_CRIT_LOW     = 90.0  # < 90 -> critique

# Temperature corporelle (°C)
TEMP_NORMAL_LOW  = 36.1
TEMP_NORMAL_HIGH = 37.5
TEMP_WARN_HIGH   = 38.5  # 37.6 - 38.5 -> warning hyperthermie
TEMP_CRIT_HIGH   = 38.5  # > 38.5      -> critique hyperthermie
TEMP_WARN_LOW    = 35.5  # < 35.5      -> warning hypothermie
TEMP_CRIT_LOW    = 35.0  # < 35.0      -> critique hypothermie

# Frequence respiratoire (resp/min)
BR_NORMAL_LOW   = 12
BR_NORMAL_HIGH  = 20
BR_WARN_HIGH    = 25    # 21-25 -> warning
BR_CRIT_HIGH    = 25    # > 25  -> critique
BR_CRIT_LOW     = 8     # < 8   -> critique (apnee/bradypnee)

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class VitalState(str, Enum):
    NORMAL   = "normal"
    WARNING  = "warning"
    CRITICAL = "critical"


class MovementStatus(str, Enum):
    ACTIVE   = "active"
    ABNORMAL = "abnormal"
    STOPPED  = "stopped"


class WorkerStatus(str, Enum):
    NORMAL    = "normal"
    WARNING   = "warning"
    CRITICAL  = "critical"
    EMERGENCY = "emergency"

# ---------------------------------------------------------------------------
# Machines a etats (chaines de Markov) par signe vital
# ---------------------------------------------------------------------------

# Tachycardie (HR trop haut)
HR_TACHY_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.95,  VitalState.WARNING: 0.045, VitalState.CRITICAL: 0.005},
    VitalState.WARNING:  {VitalState.NORMAL: 0.18,  VitalState.WARNING: 0.77,  VitalState.CRITICAL: 0.05},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.04,  VitalState.WARNING: 0.28,  VitalState.CRITICAL: 0.68},
}

# Bradycardie (HR trop bas)
HR_BRADY_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.97,  VitalState.WARNING: 0.025, VitalState.CRITICAL: 0.005},
    VitalState.WARNING:  {VitalState.NORMAL: 0.20,  VitalState.WARNING: 0.76,  VitalState.CRITICAL: 0.04},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.05,  VitalState.WARNING: 0.30,  VitalState.CRITICAL: 0.65},
}

# SpO2
O2_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.97,  VitalState.WARNING: 0.025, VitalState.CRITICAL: 0.005},
    VitalState.WARNING:  {VitalState.NORMAL: 0.20,  VitalState.WARNING: 0.75,  VitalState.CRITICAL: 0.05},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.05,  VitalState.WARNING: 0.35,  VitalState.CRITICAL: 0.60},
}

# Temperature (evolue lentement)
TEMP_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.985, VitalState.WARNING: 0.013, VitalState.CRITICAL: 0.002},
    VitalState.WARNING:  {VitalState.NORMAL: 0.10,  VitalState.WARNING: 0.86,  VitalState.CRITICAL: 0.04},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.02,  VitalState.WARNING: 0.33,  VitalState.CRITICAL: 0.65},
}

# Frequence respiratoire
BR_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.96,  VitalState.WARNING: 0.035, VitalState.CRITICAL: 0.005},
    VitalState.WARNING:  {VitalState.NORMAL: 0.20,  VitalState.WARNING: 0.75,  VitalState.CRITICAL: 0.05},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.05,  VitalState.WARNING: 0.30,  VitalState.CRITICAL: 0.65},
}

# ---------------------------------------------------------------------------
# Fonctions utilitaires
# ---------------------------------------------------------------------------

def weighted_choice(options: dict[Any, float]) -> Any:
    keys    = list(options.keys())
    weights = [options[k] for k in keys]
    return random.choices(keys, weights=weights, k=1)[0]


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def random_walk(current: float, sigma: float, lo: float, hi: float,
                target: float, pull: float = 0.07) -> float:
    """Marche aleatoire gaussienne avec rappel vers target (mean-reversion)."""
    delta = random.gauss(0, sigma) + pull * (target - current)
    return clamp(current + delta, lo, hi)

# ---------------------------------------------------------------------------
# Classification medicale pure (sans etat interne)
# Ces fonctions traduisent les valeurs brutes en etiquettes cliniques.
# ---------------------------------------------------------------------------

def classify_heart_rate(bpm: float) -> VitalState:
    """
    Critique  : > 120  OU  < 40
    Warning   : 101-120  OU  40-49
    Normal    : 60-100
    """
    if bpm > HR_CRIT_HIGH or bpm < HR_CRIT_LOW:
        return VitalState.CRITICAL
    if bpm > HR_NORMAL_HIGH or bpm < HR_WARN_LOW:
        return VitalState.WARNING
    return VitalState.NORMAL


def classify_o2(pct: float) -> VitalState:
    """
    Critique : < 90 %
    Warning  : 90 – 94 %
    Normal   : 95 – 100 %
    """
    if pct < O2_CRIT_LOW:
        return VitalState.CRITICAL
    if pct < O2_NORMAL_LOW:
        return VitalState.WARNING
    return VitalState.NORMAL


def classify_temperature(temp: float) -> VitalState:
    """
    Critique : > 38.5 OU < 35.0
    Warning  : 37.6 – 38.5  OU  35.0 – 35.5
    Normal   : 36.1 – 37.5
    """
    if temp > TEMP_CRIT_HIGH or temp < TEMP_CRIT_LOW:
        return VitalState.CRITICAL
    if temp > TEMP_NORMAL_HIGH or temp < TEMP_WARN_LOW:
        return VitalState.WARNING
    return VitalState.NORMAL


def classify_breathing(br: float) -> VitalState:
    """
    Critique : > 25  OU  < 8
    Warning  : 21 – 25
    Normal   : 12 – 20
    """
    if br > BR_CRIT_HIGH or br < BR_CRIT_LOW:
        return VitalState.CRITICAL
    if br > BR_NORMAL_HIGH:
        return VitalState.WARNING
    return VitalState.NORMAL

# ---------------------------------------------------------------------------
# Travailleur
# ---------------------------------------------------------------------------

@dataclass
class Worker:
    badge_id: str
    name:     str
    zone:     str

    # Signes vitaux
    heart_rate:     float = 78.0
    o2:             float = 98.0
    temperature:    float = 36.8
    breathing_rate: float = 16.0

    # Etats internes des machines a etats
    hr_tachy_state: VitalState = VitalState.NORMAL
    hr_brady_state: VitalState = VitalState.NORMAL
    o2_state:       VitalState = VitalState.NORMAL
    temp_state:     VitalState = VitalState.NORMAL
    br_state:       VitalState = VitalState.NORMAL

    # Mouvement
    movement:        MovementStatus = MovementStatus.ACTIVE
    status:          WorkerStatus   = WorkerStatus.NORMAL

    # Detection de chute
    stopped_ticks:   int  = 0
    impact_detected: bool = False

    # ------------------------------------------------------------------ #
    #  Mise a jour interne des signes vitaux                               #
    # ------------------------------------------------------------------ #

    def _update_heart_rate(self) -> None:
        """
        Deux sous-machines independantes (tachycardie / bradycardie).
        La valeur effective evolue vers la cible de l'etat dominant.
        """
        self.hr_tachy_state = weighted_choice(HR_TACHY_TRANSITIONS[self.hr_tachy_state])
        self.hr_brady_state = weighted_choice(HR_BRADY_TRANSITIONS[self.hr_brady_state])

        def severity(s: VitalState) -> int:
            return {VitalState.NORMAL: 0, VitalState.WARNING: 1, VitalState.CRITICAL: 2}[s]

        tachy_sev = severity(self.hr_tachy_state)
        brady_sev = severity(self.hr_brady_state)

        if brady_sev >= tachy_sev and brady_sev > 0:
            # Tendance bradycardique predominante
            targets = {
                VitalState.NORMAL:   78.0,
                VitalState.WARNING:  45.0,   # zone 40-49
                VitalState.CRITICAL: 33.0,   # zone < 40
            }
            target = targets[self.hr_brady_state]
        else:
            # Tendance tachycardique ou normale
            targets = {
                VitalState.NORMAL:   78.0,
                VitalState.WARNING:  110.0,  # zone 101-120
                VitalState.CRITICAL: 135.0,  # zone > 120
            }
            target = targets[self.hr_tachy_state]

        sigma = 1.5 if self.hr_tachy_state == VitalState.NORMAL else 3.0
        self.heart_rate = random_walk(
            self.heart_rate, sigma, lo=20.0, hi=200.0, target=target, pull=0.09
        )

    def _update_o2(self) -> None:
        self.o2_state = weighted_choice(O2_TRANSITIONS[self.o2_state])
        targets = {
            VitalState.NORMAL:   97.5,   # milieu 95-100
            VitalState.WARNING:  92.0,   # milieu 90-94
            VitalState.CRITICAL: 85.0,   # < 90
        }
        self.o2 = random_walk(
            self.o2, 0.35, lo=70.0, hi=100.0,
            target=targets[self.o2_state], pull=0.06
        )

    def _update_temperature(self) -> None:
        self.temp_state = weighted_choice(TEMP_TRANSITIONS[self.temp_state])

        # Cibles par defaut (hyperthermie)
        targets = {
            VitalState.NORMAL:   36.8,
            VitalState.WARNING:  38.0,   # 37.6-38.5
            VitalState.CRITICAL: 39.2,   # > 38.5
        }

        # 15 % de chance d'hypothermie plutot qu'hyperthermie en etat anormal
        if self.temp_state != VitalState.NORMAL and random.random() < 0.15:
            targets[VitalState.WARNING]  = 35.2   # 35.0-35.5
            targets[VitalState.CRITICAL] = 34.3   # < 35.0

        self.temperature = random_walk(
            self.temperature, 0.04, lo=30.0, hi=42.0,
            target=targets[self.temp_state], pull=0.03
        )

    def _update_breathing(self) -> None:
        self.br_state = weighted_choice(BR_TRANSITIONS[self.br_state])

        # Tachypnee par defaut en etat anormal
        targets = {
            VitalState.NORMAL:   16.0,   # milieu 12-20
            VitalState.WARNING:  23.0,   # milieu 21-25
            VitalState.CRITICAL: 30.0,   # > 25
        }

        # Bradypnee si bradycardie severe simultanee
        if (self.br_state == VitalState.CRITICAL
                and self.hr_brady_state == VitalState.CRITICAL
                and random.random() < 0.30):
            targets[VitalState.CRITICAL] = 5.0   # < 8

        self.breathing_rate = random_walk(
            self.breathing_rate, 0.4, lo=2.0, hi=45.0,
            target=targets[self.br_state], pull=0.10
        )

    # ------------------------------------------------------------------ #
    #  Mouvement                                                           #
    # ------------------------------------------------------------------ #

    def _update_movement(self) -> None:
        if self.status == WorkerStatus.EMERGENCY:
            self.movement = MovementStatus.STOPPED
            return

        # Considere comme critique si au moins un signe vital est critique
        is_critical = (
            classify_heart_rate(self.heart_rate)       == VitalState.CRITICAL
            or classify_o2(self.o2)                    == VitalState.CRITICAL
            or classify_temperature(self.temperature)  == VitalState.CRITICAL
            or classify_breathing(self.breathing_rate) == VitalState.CRITICAL
        )

        if self.movement == MovementStatus.ACTIVE:
            weights = [0.78, 0.18, 0.04] if is_critical else [0.97, 0.025, 0.005]
            choice  = random.choices(["active", "abnormal", "stopped"], weights=weights)[0]
            if choice == "abnormal":
                self.movement = MovementStatus.ABNORMAL
                self.impact_detected = False
            elif choice == "stopped":
                # Arret brutal -> possible chute
                self.movement = MovementStatus.STOPPED
                self.impact_detected = True
                self.stopped_ticks = 0

        elif self.movement == MovementStatus.ABNORMAL:
            weights = [0.28, 0.62, 0.10] if is_critical else [0.60, 0.38, 0.02]
            choice  = random.choices(["active", "abnormal", "stopped"], weights=weights)[0]
            if choice == "active":
                self.movement = MovementStatus.ACTIVE
                self.impact_detected = False
            elif choice == "stopped":
                self.movement = MovementStatus.STOPPED
                self.impact_detected = True
                self.stopped_ticks = 0

        elif self.movement == MovementStatus.STOPPED:
            recovery_p = 0.04 if is_critical else 0.18
            if random.random() < recovery_p:
                self.movement = MovementStatus.ACTIVE
                self.impact_detected = False
                self.stopped_ticks = 0

    # ------------------------------------------------------------------ #
    #  Detection de chute                                                  #
    # ------------------------------------------------------------------ #

    def _check_fall_emergency(self) -> bool:
        """
        Retourne True si la condition d'urgence est atteinte :
        immobile >= FALL_STOP_THRESHOLD secondes apres un impact soudain.
        """
        if self.status == WorkerStatus.EMERGENCY:
            return False  # deja declenche
        if self.movement == MovementStatus.STOPPED and self.impact_detected:
            self.stopped_ticks += 1
            return self.stopped_ticks >= FALL_STOP_THRESHOLD
        else:
            self.stopped_ticks = 0
        return False

    # ------------------------------------------------------------------ #
    #  Statut global – base uniquement sur les seuils medicaux fournis     #
    # ------------------------------------------------------------------ #

    def _compute_overall_status(self) -> WorkerStatus:
        if self.status == WorkerStatus.EMERGENCY:
            return WorkerStatus.EMERGENCY  # statut collant jusqu'a intervention

        classes = [
            classify_heart_rate(self.heart_rate),
            classify_o2(self.o2),
            classify_temperature(self.temperature),
            classify_breathing(self.breathing_rate),
        ]

        if VitalState.CRITICAL in classes:
            return WorkerStatus.CRITICAL
        if VitalState.WARNING in classes:
            return WorkerStatus.WARNING
        return WorkerStatus.NORMAL

    # ------------------------------------------------------------------ #
    #  Avancement d'un tick (1 seconde)                                    #
    # ------------------------------------------------------------------ #

    def tick(self) -> None:
        self._update_heart_rate()
        self._update_o2()
        self._update_temperature()
        self._update_breathing()
        self._update_movement()

        if self._check_fall_emergency():
            self.status = WorkerStatus.EMERGENCY
        else:
            self.status = self._compute_overall_status()

    # ------------------------------------------------------------------ #
    #  Serialisation JSON                                                   #
    # ------------------------------------------------------------------ #

    def to_dict(self) -> dict:
        """
        Retourne le snapshot du travailleur.
        Les champs *_class exposent la classification medicale de chaque signe
        vital individuellement, utile pour colorer le tableau de bord.
        """
        return {
            # Identite
            "badge_id":       self.badge_id,
            "name":           self.name,
            "zone":           self.zone,
            # Valeurs brutes (arrondies)
            "heart_rate":     round(self.heart_rate),
            "o2":             round(self.o2, 1),
            "temperature":    round(self.temperature, 1),
            "breathing_rate": round(self.breathing_rate, 1),
            # Mouvement & statut global
            "movement":       self.movement.value,
            "status":         self.status.value,
            # Classification medicale par signe vital
            "hr_class":       classify_heart_rate(self.heart_rate).value,
            "o2_class":       classify_o2(self.o2).value,
            "temp_class":     classify_temperature(self.temperature).value,
            "br_class":       classify_breathing(self.breathing_rate).value,
            # Etat interne chute (debug / dashboard avance)
            "impact_detected": self.impact_detected,
            "stopped_ticks":   self.stopped_ticks,
        }

# ---------------------------------------------------------------------------
# Equipe de travailleurs (7 agents, 3 zones)
# ---------------------------------------------------------------------------

WORKER_DEFINITIONS = [
    ("W-001", "Ahmed Salah",    "A"),
    ("W-002", "Maria Gonzalez", "A"),
    ("W-003", "James Okafor",   "B"),
    ("W-004", "Lin Wei",        "B"),
    ("W-005", "Fatima Ndiaye",  "C"),
    ("W-006", "Carlos Rossi",   "C"),
    ("W-007", "Priya Sharma",   "A"),
]


def build_workers() -> list[Worker]:
    workers = []
    for badge_id, name, zone in WORKER_DEFINITIONS:
        w = Worker(badge_id=badge_id, name=name, zone=zone)
        # Valeurs initiales dans la plage normale
        w.heart_rate     = random.uniform(65, 90)
        w.o2             = random.uniform(96, 100)
        w.temperature    = random.uniform(36.2, 37.3)
        w.breathing_rate = random.uniform(13, 19)
        workers.append(w)
    return workers

# ---------------------------------------------------------------------------
# Detection des alertes
# ---------------------------------------------------------------------------

def _is_critical_worker(w: Worker) -> bool:
    """True si le travailleur est dans un etat critique ou urgence."""
    return (
        w.status in (WorkerStatus.CRITICAL, WorkerStatus.EMERGENCY)
        or classify_heart_rate(w.heart_rate)       == VitalState.CRITICAL
        or classify_o2(w.o2)                       == VitalState.CRITICAL
        or classify_temperature(w.temperature)     == VitalState.CRITICAL
        or classify_breathing(w.breathing_rate)    == VitalState.CRITICAL
    )


def generate_alerts(workers: list[Worker]) -> list[dict]:
    alerts: list[dict] = []

    # --- Alertes individuelles EMERGENCY (chute detectee) ---
    for w in workers:
        if w.status == WorkerStatus.EMERGENCY:
            alerts.append({
                "type":     "EMERGENCY",
                "badge_id": w.badge_id,
                "name":     w.name,
                "zone":     w.zone,
                "message": (
                    f"CHUTE DETECTEE – {w.name} ({w.badge_id}) Zone {w.zone} : "
                    f"immobile depuis >={FALL_STOP_THRESHOLD}s apres impact soudain."
                ),
            })

    # --- Alertes collectives ZONE_ALERT ---
    zone_map: dict[str, list[Worker]] = defaultdict(list)
    for w in workers:
        zone_map[w.zone].append(w)

    for zone, zone_workers in zone_map.items():
        at_risk = [w for w in zone_workers if _is_critical_worker(w)]
        if len(at_risk) >= ZONE_ALERT_THRESHOLD:
            alerts.append({
                "type":    "ZONE_ALERT",
                "zone":    zone,
                "count":   len(at_risk),
                "workers": [w.badge_id for w in at_risk],
                "message": (
                    f"ALERTE ZONE {zone} – {len(at_risk)} travailleurs en etat "
                    f"critique simultane : "
                    + ", ".join(f"{w.name} ({w.badge_id})" for w in at_risk)
                ),
            })

    return alerts

# ---------------------------------------------------------------------------
# Snapshot complet (1 entree = 1 seconde)
# ---------------------------------------------------------------------------

def build_snapshot(workers: list[Worker]) -> dict:
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workers":   [w.to_dict() for w in workers],
        "alerts":    generate_alerts(workers),
        # Seuils embarques – le dashboard peut les afficher en legende
        "thresholds": {
            "heart_rate": {
                "normal":   {"low": HR_NORMAL_LOW,  "high": HR_NORMAL_HIGH},
                "warning":  {"tachy": [HR_NORMAL_HIGH + 1, HR_WARN_HIGH],
                             "brady":  [HR_CRIT_LOW, HR_WARN_LOW - 1]},
                "critical": {"tachy_above": HR_CRIT_HIGH,
                             "brady_below": HR_CRIT_LOW},
            },
            "o2": {
                "normal":   {"low": O2_NORMAL_LOW,  "high": 100},
                "warning":  {"low": O2_WARN_LOW,    "high": O2_NORMAL_LOW - 0.1},
                "critical": {"below": O2_CRIT_LOW},
            },
            "temperature": {
                "normal":   {"low": TEMP_NORMAL_LOW, "high": TEMP_NORMAL_HIGH},
                "warning":  {"hyper": [TEMP_NORMAL_HIGH, TEMP_WARN_HIGH],
                             "hypo":  [TEMP_WARN_LOW, TEMP_NORMAL_LOW]},
                "critical": {"hyper_above": TEMP_CRIT_HIGH,
                             "hypo_below":  TEMP_CRIT_LOW},
            },
            "breathing_rate": {
                "normal":   {"low": BR_NORMAL_LOW,  "high": BR_NORMAL_HIGH},
                "warning":  {"low": BR_NORMAL_HIGH + 1, "high": BR_WARN_HIGH},
                "critical": {"tachy_above": BR_CRIT_HIGH,
                             "brady_below": BR_CRIT_LOW},
            },
        },
    }

# ---------------------------------------------------------------------------
# Sorties configurables
# ---------------------------------------------------------------------------

def output_file(snapshot: dict) -> None:
    """Ecriture atomique dans data/live_data.json."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    content = json.dumps(snapshot, indent=2, ensure_ascii=False)
    tmp = OUTPUT_FILE.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(OUTPUT_FILE)

    # Sync to safety-first-ai/data/live_data.json if it exists
    sub_data = Path("safety-first-ai/data")
    if sub_data.exists():
        sub_file = sub_data / "live_data.json"
        sub_tmp = sub_data / "live_data.tmp"
        try:
            sub_tmp.write_text(content, encoding="utf-8")
            sub_tmp.replace(sub_file)
        except Exception:
            pass


def output_stdout(snapshot: dict) -> None:
    """NDJSON sur stdout (une ligne JSON par seconde)."""
    sys.stdout.write(json.dumps(snapshot, ensure_ascii=False) + "\n")
    sys.stdout.flush()


# WebSocket -----------------------------------------------------------------

_ws_queue:   asyncio.Queue | None = None
_ws_clients: set = set()


async def _ws_handler(websocket) -> None:
    _ws_clients.add(websocket)
    try:
        await websocket.wait_closed()
    finally:
        _ws_clients.discard(websocket)


async def _ws_broadcaster() -> None:
    while True:
        snapshot = await _ws_queue.get()
        payload  = json.dumps(snapshot, ensure_ascii=False)
        if _ws_clients:
            await asyncio.gather(
                *[c.send(payload) for c in list(_ws_clients)],
                return_exceptions=True,
            )


async def _ws_server_main(workers: list[Worker]) -> None:
    global _ws_queue
    _ws_queue = asyncio.Queue(maxsize=4)

    try:
        import websockets
    except ImportError:
        sys.exit(
            "ERREUR : le package 'websockets' est requis.\n"
            "Installez-le avec :  pip install websockets"
        )

    print(
        f"[simulateur] WebSocket sur ws://{WEBSOCKET_HOST}:{WEBSOCKET_PORT}",
        file=sys.stderr,
    )
    async with websockets.serve(_ws_handler, WEBSOCKET_HOST, WEBSOCKET_PORT):
        broadcast_task = asyncio.create_task(_ws_broadcaster())
        try:
            while True:
                t0 = asyncio.get_event_loop().time()
                for w in workers:
                    w.tick()
                snapshot = build_snapshot(workers)
                try:
                    _ws_queue.put_nowait(snapshot)
                except asyncio.QueueFull:
                    pass
                elapsed = asyncio.get_event_loop().time() - t0
                await asyncio.sleep(max(0.0, TICK_INTERVAL - elapsed))
        finally:
            broadcast_task.cancel()

# ---------------------------------------------------------------------------
# Boucle synchrone (modes file / stdout)
# ---------------------------------------------------------------------------

_STATUS_ICON = {
    WorkerStatus.NORMAL:    "OK",
    WorkerStatus.WARNING:   "WARN",
    WorkerStatus.CRITICAL:  "CRIT",
    WorkerStatus.EMERGENCY: "EMRG",
}


def run_sync_loop(workers: list[Worker], output_fn) -> None:
    dest = "stdout" if output_fn is output_stdout else str(OUTPUT_FILE)
    print(f"[simulateur] Demarrage -> {dest}", file=sys.stderr)
    print(
        "[simulateur] Seuils medicaux actifs :\n"
        f"  FC   : normal {HR_NORMAL_LOW}-{HR_NORMAL_HIGH} bpm | "
        f"warn {HR_WARN_LOW}-{HR_NORMAL_LOW-1} ou {HR_NORMAL_HIGH+1}-{HR_WARN_HIGH} | "
        f"crit <{HR_CRIT_LOW} ou >{HR_CRIT_HIGH}\n"
        f"  SpO2 : normal >={O2_NORMAL_LOW}% | warn {O2_WARN_LOW}-{O2_NORMAL_LOW-0.1}% | crit <{O2_CRIT_LOW}%\n"
        f"  Temp : normal {TEMP_NORMAL_LOW}-{TEMP_NORMAL_HIGH} C | "
        f"warn >{TEMP_NORMAL_HIGH} ou <{TEMP_WARN_LOW} | "
        f"crit >{TEMP_CRIT_HIGH} ou <{TEMP_CRIT_LOW}\n"
        f"  FR   : normal {BR_NORMAL_LOW}-{BR_NORMAL_HIGH} | "
        f"warn {BR_NORMAL_HIGH+1}-{BR_WARN_HIGH} | "
        f"crit >{BR_CRIT_HIGH} ou <{BR_CRIT_LOW}\n",
        file=sys.stderr,
    )

    try:
        while True:
            t0 = time.monotonic()
            for w in workers:
                w.tick()
            snapshot = build_snapshot(workers)
            output_fn(snapshot)

            # Resume lisible dans le terminal
            ts = snapshot["timestamp"][11:19]
            parts = []
            for w in workers:
                icon     = _STATUS_ICON[w.status]
                hr_cls   = classify_heart_rate(w.heart_rate).value[0].upper()
                o2_cls   = classify_o2(w.o2).value[0].upper()
                temp_cls = classify_temperature(w.temperature).value[0].upper()
                br_cls   = classify_breathing(w.breathing_rate).value[0].upper()
                parts.append(
                    f"{w.badge_id}[{icon}] "
                    f"HR:{round(w.heart_rate)}({hr_cls}) "
                    f"O2:{round(w.o2,1)}({o2_cls}) "
                    f"T:{round(w.temperature,1)}({temp_cls}) "
                    f"BR:{round(w.breathing_rate,1)}({br_cls})"
                )
            n_alerts = len(snapshot["alerts"])
            alert_str = f"  [{n_alerts} ALERTE(S)]" if n_alerts else ""
            print(f"[{ts}] " + "  ".join(parts) + alert_str, file=sys.stderr)

            time.sleep(max(0.0, TICK_INTERVAL - (time.monotonic() - t0)))

    except KeyboardInterrupt:
        print("\n[simulateur] Arret.", file=sys.stderr)

# ---------------------------------------------------------------------------
# Point d'entree
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Simulateur de smartwatches – securite chantier"
    )
    p.add_argument(
        "--mode",
        choices=["file", "stdout", "websocket"],
        default="file",
        help=(
            "Mode de sortie : "
            "'file' -> data/live_data.json (defaut) ; "
            "'stdout' -> NDJSON ; "
            "'websocket' -> ws://localhost:8765"
        ),
    )
    return p.parse_args()


def main() -> None:
    args    = parse_args()
    workers = build_workers()

    if args.mode == "file":
        run_sync_loop(workers, output_file)
    elif args.mode == "stdout":
        run_sync_loop(workers, output_stdout)
    elif args.mode == "websocket":
        asyncio.run(_ws_server_main(workers))


if __name__ == "__main__":
    main()
