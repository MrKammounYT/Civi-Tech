"""
In-app smartwatch simulator.
Called once per worker on each Workers page refresh.
Inserts a new row into smartwatch_data and returns the vitals dict.
"""
import random

random.seed(42)


def generate_vitals(worker_id: int) -> dict:
    """
    Generate one realistic biometric snapshot for a worker.
    5 % chance of warning zone, 2 % chance of critical zone per metric.
    """
    def _pick(normal, warn, crit, hi=True):
        r = random.random()
        if r < 0.02:
            return round(random.uniform(*crit), 1)
        if r < 0.07:
            return round(random.uniform(*warn), 1)
        return round(random.uniform(*normal), 1)

    hr   = int(_pick((65, 100), (101, 130), (131, 160)))
    o2   = int(_pick((95, 100), (91, 94),   (82, 90),  hi=False))
    temp = _pick((36.1, 37.5), (37.6, 38.5), (38.6, 40.0))
    br   = int(_pick((12, 20), (21, 25), (26, 35)))

    prev = random.choices(["Active", "Slow", "Stopped"], weights=[0.80, 0.15, 0.05])[0]
    curr = random.choices(["Active", "Slow", "Stopped"], weights=[0.80, 0.15, 0.05])[0]
    fall = 1 if prev == "Active" and curr == "Stopped" else 0

    return {
        "heart_rate":       hr,
        "oxygen_level":     o2,
        "body_temperature": round(temp, 1),
        "breathing_rate":   br,
        "mouvement":        curr,
        "fall_detected":    fall,
    }


def get_worker_status(vitals: dict) -> str:
    """Return the overall risk level string from a vitals dict."""
    hr   = vitals.get("heart_rate", 80)
    o2   = vitals.get("oxygen_level", 97)
    temp = vitals.get("body_temperature", 36.8)
    br   = vitals.get("breathing_rate", 16)
    fall = vitals.get("fall_detected", 0)

    if fall or hr > 130 or o2 < 91 or temp > 38.5 or br > 25:
        return "Critique"
    if hr > 100 or o2 < 95 or temp > 37.5 or br > 20:
        return "Élevé"
    if hr > 90 or temp > 37.2:
        return "Moyen"
    return "Faible"
