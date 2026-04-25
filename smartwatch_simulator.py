"""
smartwatch_simulator.py
=======================
Real-time biometric data simulator for a construction site safety dashboard.
Feeds a Streamlit dashboard with live data from multiple workers via one of
three configurable output modes: JSON file, stdout (NDJSON), or WebSocket.

Usage:
    python smartwatch_simulator.py --mode file        # writes data/live_data.json
    python smartwatch_simulator.py --mode stdout      # prints NDJSON to stdout
    python smartwatch_simulator.py --mode websocket   # serves on ws://localhost:8765

Dependencies (install with pip):
    websockets>=12.0   (only required for --mode websocket)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import random
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

OUTPUT_DIR = Path("data")
OUTPUT_FILE = OUTPUT_DIR / "live_data.json"
WEBSOCKET_HOST = "localhost"
WEBSOCKET_PORT = 8765
TICK_INTERVAL = 1.0          # seconds between updates
FALL_STOP_THRESHOLD = 10     # consecutive seconds motionless before EMERGENCY
ZONE_ALERT_THRESHOLD = 2     # workers in critical/emergency to fire ZONE_ALERT

# ---------------------------------------------------------------------------
# Enumerations & constants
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


# Heart-rate state machine transition probabilities (from_state -> to_state: prob)
HR_STATE_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.95, VitalState.WARNING: 0.045, VitalState.CRITICAL: 0.005},
    VitalState.WARNING:  {VitalState.NORMAL: 0.15, VitalState.WARNING: 0.78,  VitalState.CRITICAL: 0.07},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.05, VitalState.WARNING: 0.30,  VitalState.CRITICAL: 0.65},
}

# O2 state machine
O2_STATE_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.97, VitalState.WARNING: 0.025, VitalState.CRITICAL: 0.005},
    VitalState.WARNING:  {VitalState.NORMAL: 0.20, VitalState.WARNING: 0.75,  VitalState.CRITICAL: 0.05},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.05, VitalState.WARNING: 0.35,  VitalState.CRITICAL: 0.60},
}

# Temperature state machine (slower – heat stress builds gradually)
TEMP_STATE_TRANSITIONS: dict[VitalState, dict[VitalState, float]] = {
    VitalState.NORMAL:   {VitalState.NORMAL: 0.985, VitalState.WARNING: 0.014, VitalState.CRITICAL: 0.001},
    VitalState.WARNING:  {VitalState.NORMAL: 0.10,  VitalState.WARNING: 0.86,  VitalState.CRITICAL: 0.04},
    VitalState.CRITICAL: {VitalState.NORMAL: 0.02,  VitalState.WARNING: 0.35,  VitalState.CRITICAL: 0.63},
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def weighted_choice(options: dict[Any, float]) -> Any:
    """Choose a key from {key: probability} dict."""
    keys = list(options.keys())
    weights = [options[k] for k in keys]
    return random.choices(keys, weights=weights, k=1)[0]


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def random_walk(current: float, step_sigma: float, lo: float, hi: float,
                target: float | None = None, pull: float = 0.05) -> float:
    """Gaussian random walk with optional mean-reversion toward `target`."""
    delta = random.gauss(0, step_sigma)
    if target is not None:
        delta += pull * (target - current)
    return clamp(current + delta, lo, hi)

# ---------------------------------------------------------------------------
# Worker data class
# ---------------------------------------------------------------------------

@dataclass
class Worker:
    badge_id:  str
    name:      str
    zone:      str

    # --- vital signs (float, rounded for output) ---
    heart_rate:     float = 75.0
    o2:             float = 98.0
    temperature:    float = 36.8
    breathing_rate: float = 16.0

    # --- states ---
    hr_state:   VitalState     = VitalState.NORMAL
    o2_state:   VitalState     = VitalState.NORMAL
    temp_state: VitalState     = VitalState.NORMAL

    movement:   MovementStatus = MovementStatus.ACTIVE
    status:     WorkerStatus   = WorkerStatus.NORMAL

    # --- fall-detection internals ---
    stopped_ticks:  int  = 0        # consecutive ticks with movement == STOPPED
    impact_detected: bool = False   # abrupt transition flag

    # --- breathing target (changes slowly) ---
    breathing_target: float = 16.0

    def _advance_vital_state(
        self,
        current_state: VitalState,
        transitions: dict[VitalState, dict[VitalState, float]],
    ) -> VitalState:
        return weighted_choice(transitions[current_state])

    def _update_heart_rate(self) -> None:
        self.hr_state = self._advance_vital_state(self.hr_state, HR_STATE_TRANSITIONS)
        targets = {
            VitalState.NORMAL:   80.0,
            VitalState.WARNING:  130.0,
            VitalState.CRITICAL: 155.0,
        }
        target = targets[self.hr_state]
        # Larger sigma in critical for realistic oscillation
        sigma = 2.0 if self.hr_state == VitalState.NORMAL else 3.5
        self.heart_rate = random_walk(
            self.heart_rate, sigma, lo=45.0, hi=180.0,
            target=target, pull=0.08
        )

    def _update_o2(self) -> None:
        self.o2_state = self._advance_vital_state(self.o2_state, O2_STATE_TRANSITIONS)
        targets = {
            VitalState.NORMAL:   97.5,
            VitalState.WARNING:  92.5,
            VitalState.CRITICAL: 87.0,
        }
        target = targets[self.o2_state]
        self.o2 = random_walk(
            self.o2, 0.4, lo=80.0, hi=100.0,
            target=target, pull=0.06
        )

    def _update_temperature(self) -> None:
        self.temp_state = self._advance_vital_state(self.temp_state, TEMP_STATE_TRANSITIONS)
        targets = {
            VitalState.NORMAL:   36.9,
            VitalState.WARNING:  38.3,
            VitalState.CRITICAL: 39.5,
        }
        target = targets[self.temp_state]
        # Temperature changes very slowly – low sigma
        self.temperature = random_walk(
            self.temperature, 0.05, lo=35.0, hi=41.5,
            target=target, pull=0.03
        )

    def _update_breathing(self) -> None:
        # Breathing rate correlates loosely with HR state
        if self.hr_state == VitalState.CRITICAL or self.o2_state == VitalState.CRITICAL:
            self.breathing_target = random.uniform(26.0, 32.0)
        elif self.hr_state == VitalState.WARNING:
            self.breathing_target = random.uniform(21.0, 25.0)
        else:
            self.breathing_target = random.uniform(13.0, 19.0)

        self.breathing_rate = random_walk(
            self.breathing_rate, 0.5, lo=6.0, hi=40.0,
            target=self.breathing_target, pull=0.10
        )

    def _update_movement(self) -> None:
        """
        Movement state machine.
        When a worker has critical vitals, probability of transitioning to
        abnormal/stopped rises.  An abrupt stop (potential fall) sets
        impact_detected = True.
        """
        if self.status == WorkerStatus.EMERGENCY:
            # Already in emergency → keep stopped
            self.movement = MovementStatus.STOPPED
            return

        is_critical = (
            self.heart_rate > 140
            or self.o2 < 90
            or self.temperature > 39.0
        )

        # Transition probabilities depend on current movement and vital state
        if self.movement == MovementStatus.ACTIVE:
            if is_critical:
                choice = random.choices(
                    ["active", "abnormal", "stopped"],
                    weights=[0.80, 0.17, 0.03], k=1
                )[0]
            else:
                choice = random.choices(
                    ["active", "abnormal", "stopped"],
                    weights=[0.97, 0.025, 0.005], k=1
                )[0]
            if choice == "abnormal":
                self.movement = MovementStatus.ABNORMAL
                self.impact_detected = False
            elif choice == "stopped":
                # Abrupt stop from active → simulate impact
                self.movement = MovementStatus.STOPPED
                self.impact_detected = True
                self.stopped_ticks = 0

        elif self.movement == MovementStatus.ABNORMAL:
            if is_critical:
                choice = random.choices(
                    ["active", "abnormal", "stopped"],
                    weights=[0.30, 0.60, 0.10], k=1
                )[0]
            else:
                choice = random.choices(
                    ["active", "abnormal", "stopped"],
                    weights=[0.60, 0.38, 0.02], k=1
                )[0]
            if choice == "active":
                self.movement = MovementStatus.ACTIVE
                self.impact_detected = False
            elif choice == "stopped":
                self.movement = MovementStatus.STOPPED
                self.impact_detected = True
                self.stopped_ticks = 0

        elif self.movement == MovementStatus.STOPPED:
            # Small chance to recover unless critical
            recovery_prob = 0.05 if is_critical else 0.20
            if random.random() < recovery_prob:
                self.movement = MovementStatus.ACTIVE
                self.impact_detected = False
                self.stopped_ticks = 0

    def _compute_overall_status(self) -> WorkerStatus:
        if self.status == WorkerStatus.EMERGENCY:
            return WorkerStatus.EMERGENCY   # sticky until manually reset

        critical_flags = [
            self.heart_rate > 140,
            self.o2 < 90,
            self.temperature > 39.0,
            self.breathing_rate > 25,
        ]
        warning_flags = [
            self.heart_rate > 120,
            self.o2 < 95,
            self.temperature > 38.0,
        ]
        if any(critical_flags):
            return WorkerStatus.CRITICAL
        if any(warning_flags):
            return WorkerStatus.WARNING
        return WorkerStatus.NORMAL

    def _check_fall_emergency(self) -> bool:
        """Return True if fall-detection EMERGENCY should be triggered."""
        if self.status == WorkerStatus.EMERGENCY:
            return False   # already triggered
        if self.movement == MovementStatus.STOPPED and self.impact_detected:
            self.stopped_ticks += 1
            if self.stopped_ticks >= FALL_STOP_THRESHOLD:
                return True
        else:
            self.stopped_ticks = 0
        return False

    def tick(self) -> None:
        """Advance simulation by one second."""
        self._update_heart_rate()
        self._update_o2()
        self._update_temperature()
        self._update_breathing()
        self._update_movement()

        if self._check_fall_emergency():
            self.status = WorkerStatus.EMERGENCY
        else:
            self.status = self._compute_overall_status()

    def to_dict(self) -> dict:
        return {
            "badge_id":       self.badge_id,
            "name":           self.name,
            "zone":           self.zone,
            "heart_rate":     round(self.heart_rate),
            "o2":             round(self.o2, 1),
            "temperature":    round(self.temperature, 1),
            "breathing_rate": round(self.breathing_rate, 1),
            "movement":       self.movement.value,
            "status":         self.status.value,
        }

# ---------------------------------------------------------------------------
# Worker roster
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
        # Randomise initial vitals slightly for variety
        w.heart_rate     = random.uniform(62, 90)
        w.o2             = random.uniform(96, 100)
        w.temperature    = random.uniform(36.1, 37.4)
        w.breathing_rate = random.uniform(13, 19)
        workers.append(w)
    return workers

# ---------------------------------------------------------------------------
# Alert generation
# ---------------------------------------------------------------------------

def generate_alerts(workers: list[Worker]) -> list[dict]:
    alerts: list[dict] = []

    # --- Individual EMERGENCY alerts ---
    for w in workers:
        if w.status == WorkerStatus.EMERGENCY:
            alerts.append({
                "type":     "EMERGENCY",
                "badge_id": w.badge_id,
                "name":     w.name,
                "zone":     w.zone,
                "message":  (
                    f"FALL DETECTED – Worker {w.name} ({w.badge_id}) "
                    f"in Zone {w.zone} has been motionless for "
                    f"≥{FALL_STOP_THRESHOLD}s after sudden impact."
                ),
            })

    # --- Collective ZONE_ALERT ---
    zone_map: dict[str, list[Worker]] = defaultdict(list)
    for w in workers:
        zone_map[w.zone].append(w)

    for zone, zone_workers in zone_map.items():
        at_risk = [
            w for w in zone_workers
            if (
                w.status in (WorkerStatus.CRITICAL, WorkerStatus.EMERGENCY)
                or w.heart_rate > 140
                or w.o2 < 90
                or w.temperature > 39.0
            )
        ]
        if len(at_risk) >= ZONE_ALERT_THRESHOLD:
            alerts.append({
                "type":    "ZONE_ALERT",
                "zone":    zone,
                "count":   len(at_risk),
                "workers": [w.badge_id for w in at_risk],
                "message": (
                    f"ZONE {zone} ALERT – {len(at_risk)} workers simultaneously "
                    f"showing critical/emergency conditions: "
                    + ", ".join(f"{w.name} ({w.badge_id})" for w in at_risk)
                ),
            })

    return alerts

# ---------------------------------------------------------------------------
# Snapshot builder
# ---------------------------------------------------------------------------

def build_snapshot(workers: list[Worker]) -> dict:
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workers":   [w.to_dict() for w in workers],
        "alerts":    generate_alerts(workers),
    }

# ---------------------------------------------------------------------------
# Output handlers
# ---------------------------------------------------------------------------

def output_file(snapshot: dict) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = OUTPUT_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    tmp.replace(OUTPUT_FILE)   # atomic rename


def output_stdout(snapshot: dict) -> None:
    sys.stdout.write(json.dumps(snapshot) + "\n")
    sys.stdout.flush()


# WebSocket broadcaster – shared queue populated by the simulation loop
_ws_queue: asyncio.Queue | None = None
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
        payload = json.dumps(snapshot)
        if _ws_clients:
            await asyncio.gather(
                *[client.send(payload) for client in list(_ws_clients)],
                return_exceptions=True,
            )


async def _ws_server_main(workers: list[Worker]) -> None:
    """Async entry-point for WebSocket mode."""
    global _ws_queue
    _ws_queue = asyncio.Queue(maxsize=4)

    try:
        import websockets
    except ImportError:
        sys.exit(
            "ERROR: 'websockets' package is required for WebSocket mode.\n"
            "Install it with:  pip install websockets"
        )

    print(
        f"[simulator] WebSocket server listening on "
        f"ws://{WEBSOCKET_HOST}:{WEBSOCKET_PORT}",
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
                    pass   # drop frame if no consumer
                elapsed = asyncio.get_event_loop().time() - t0
                await asyncio.sleep(max(0.0, TICK_INTERVAL - elapsed))
        finally:
            broadcast_task.cancel()

# ---------------------------------------------------------------------------
# Simulation loops
# ---------------------------------------------------------------------------

def run_sync_loop(workers: list[Worker], output_fn) -> None:
    """Blocking simulation loop for file / stdout modes."""
    print(
        f"[simulator] Starting in sync mode → "
        f"{'stdout' if output_fn is output_stdout else OUTPUT_FILE}",
        file=sys.stderr,
    )
    try:
        while True:
            t0 = time.monotonic()
            for w in workers:
                w.tick()
            snapshot = build_snapshot(workers)
            output_fn(snapshot)

            # Log a brief summary to stderr so the operator can monitor
            n_critical  = sum(1 for w in workers if w.status == WorkerStatus.CRITICAL)
            n_emergency = sum(1 for w in workers if w.status == WorkerStatus.EMERGENCY)
            ts = snapshot["timestamp"]
            alerts_summary = (
                f"  ⚠ {n_critical} critical  🚨 {n_emergency} emergency"
                if n_critical or n_emergency
                else "  ✓ all normal"
            )
            print(f"[{ts}]{alerts_summary}", file=sys.stderr)

            elapsed = time.monotonic() - t0
            time.sleep(max(0.0, TICK_INTERVAL - elapsed))

    except KeyboardInterrupt:
        print("\n[simulator] Shutting down.", file=sys.stderr)

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Construction-site smartwatch safety simulator",
    )
    parser.add_argument(
        "--mode",
        choices=["file", "stdout", "websocket"],
        default="file",
        help=(
            "Output mode: "
            "'file' → writes data/live_data.json each second; "
            "'stdout' → prints NDJSON to stdout; "
            "'websocket' → serves ws://localhost:8765"
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    workers = build_workers()

    if args.mode == "file":
        run_sync_loop(workers, output_file)
    elif args.mode == "stdout":
        run_sync_loop(workers, output_stdout)
    elif args.mode == "websocket":
        asyncio.run(_ws_server_main(workers))


if __name__ == "__main__":
    main()
