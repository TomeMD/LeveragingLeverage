import itertools
import pandas as pd

# Default length of the evaluation periods, in years
DEFAULT_PERIOD_YEARS = 5


def build_periods(first_date, last_date, years=DEFAULT_PERIOD_YEARS):
    """Consecutive evaluation periods of `years` years from the first date of the data, without overlapping (each one
    starts the day after the previous one ends). The last period also takes the remaining time when it is shorter than
    `years`, and with less than `years` years of data there is a single period."""
    start, end = pd.Timestamp(first_date).normalize(), pd.Timestamp(last_date).normalize()
    years = max(1, int(years))
    # Start of each period (computed from the first date, so leap days do not shift the next ones)
    starts = [start]
    while start + pd.DateOffset(years=years * len(starts)) <= end:
        starts.append(start + pd.DateOffset(years=years * len(starts)))
    # An incomplete last period is merged into the previous one (if it only lacks a few days, e.g. because the data
    # ends on the last trading day of the year, it counts as complete)
    if len(starts) > 1 and starts[-1] + pd.DateOffset(years=years) - pd.Timedelta(days=1) > end + pd.Timedelta(days=7):
        starts.pop()
    ends = [s - pd.Timedelta(days=1) for s in starts[1:]] + [end]
    return {(f"{s:%Y}-{e:%Y}" if s.year != e.year else f"{s:%Y}"): (f"{s:%Y-%m-%d}", f"{e:%Y-%m-%d}") for s, e in zip(starts, ends)}


t_x2_30_x3_70 = {
    -0.10: (0.05, "x2"),
    -0.15: (0.15, "x2"),
    -0.20: (0.30, "x2"),
    -0.30: (0.10, "x3"),
    -0.40: (0.30, "x3"),
    -0.50: (0.50, "x3"),
    -0.60: (0.70, "x3"),
}

t_two_zones = {
    -0.05: (0.05, "x2"),
    -0.10: (0.15, "x2"),
    -0.20: (0.30, "x2"),
    -0.35: (0.10, "x3"),
    -0.50: (0.30, "x3"),
    -0.65: (0.70, "x3"),
}

t_two_zones_v2 = {
    # Good years
    -0.05: (0.05, "x2"),
    -0.10: (0.10, "x2"),
    -0.15: (0.15, "x2"),

    # Bad years
    -0.40: (0.10, "x3"),
    -0.50: (0.25, "x3"),
    -0.60: (0.50, "x3"),
    -0.70: (0.85, "x3"),
}

t_two_zones_soft = {
    -0.05: (0.05, "x2"),
    -0.10: (0.10, "x2"),
    -0.15: (0.15, "x2"),
    -0.25: (0.30, "x2"),

    -0.35: (0.15, "x3"),
    -0.45: (0.25, "x3"),
    -0.55: (0.40, "x3"),
    -0.65: (0.70, "x3"),
}

# Top 1 right now
t_two_zones_convex = {
    -0.07: (0.05, "x2"),
    -0.15: (0.20, "x2"),
    -0.25: (0.40, "x2"),

    -0.30: (0.15, "x3"),
    -0.40: (0.30, "x3"),
    -0.50: (0.45, "x3"),
    -0.60: (0.60, "x3"),
}

t_two_zones_defensive = {
    -0.05: (0.03, "x2"),
    -0.10: (0.10, "x2"),
    -0.20: (0.25, "x2"),

    -0.35: (0.10, "x3"),
    -0.50: (0.20, "x3"),
    -0.65: (0.45, "x3"),
    -0.75: (0.75, "x3"),
}

t_x2_50_x3_50 = {
    -0.10: (0.05, "x2"),
    -0.20: (0.25, "x2"),
    -0.30: (0.50, "x2"),
    -0.40: (0.20, "x3"),
    -0.50: (0.40, "x3"),
    -0.60: (0.50, "x3"),
}

t_robust_optimal = {
    # Low corrections
    -0.05: (0.05, "x1"),
    -0.10: (0.10, "x1"),
    -0.15: (0.10, "x2"),

    # Serious corrections
    -0.25: (0.20, "x2"),

    # Crisis
    -0.35: (0.10, "x3"),
    -0.45: (0.30, "x3"),
    -0.55: (0.50, "x3"),
    -0.65: (0.70, "x3"),
}


t_crisis_only = {
    -0.30: (0.30, "x2"),
    -0.40: (0.30, "x3"),
    -0.50: (0.70, "x3"),
}

t_x2_100 = {
    -0.10: (0.05, "x2"),
    -0.15: (0.15, "x2"),
    -0.20: (0.30, "x2"),
    -0.30: (0.40, "x2"),
    -0.40: (0.50, "x2"),
    -0.50: (0.70, "x2"),
    -0.60: (1.00, "x2"),
}

t_x1_100 = {
    -0.10: (0.05, "x1"),
    -0.15: (0.15, "x1"),
    -0.20: (0.30, "x1"),
    -0.30: (0.40, "x1"),
    -0.40: (0.50, "x1"),
    -0.50: (0.70, "x1"),
    -0.60: (1.00, "x1"),
}

ENTRY_THRESHOLDS_SPACE = {
    "x2_30_x3_70": t_x2_30_x3_70,
    "x2_50_x3_50": t_x2_50_x3_50,
    "two_zones": t_two_zones,
    "two_zones_v2": t_two_zones_v2,
    "two_zones_soft": t_two_zones_soft,
    "two_zones_convex": t_two_zones_convex,
    "two_zones_defensive": t_two_zones_defensive,
    "robust_optimal": t_robust_optimal,
    "crisis_only": t_crisis_only,
    "x2_100": t_x2_100,
    "x1_100": t_x1_100
}


YIELD_TARGETS_SPACE = {
    "x1": ["auto", "num", "none"],
    "x2": ["auto", "num", "none"],
    "x3": ["auto", "num", "none"],
}
YIELD_VALUES_SPACE = [0.25, 0.5, 0.75, 1.0]  # only if yield_target == "num"
ROTATE_SPACE = [True, False]
RISK_CONTROL_SPACE = [True, False]


def _is_valid_config(assets, yield_targets, yield_values, rotate, risk_control):
    # Rotations cannot be performed if there is only one asset
    if rotate and len(assets) < 2:
        return False

    # Risk control pause "x3" investing
    if risk_control and "x3" not in assets:
        return False

    # When yield target is "num" yield values must be a number between 0 and 1
    for asset, target in yield_targets.items():
        if target == "num":
            v = yield_values.get(asset)
            if v is None or not (0 < v <= 1):
                return False
        else:
            v = yield_values.get(asset)
            if v is not None:
                return False

    return True


def _build_config_name(entry_name, yield_targets, yield_values, rotate, risk_control):
    parts = [f"T[{entry_name}]"]

    yt = []
    for a, t in yield_targets.items():
        if t == "num":
            yt.append(f"{a}:{t}{int(yield_values[a]*100)}")
        else:
            yt.append(f"{a}:{t}")

    parts.append("Y[" + ",".join(sorted(yt)) + "]")
    if rotate:
        parts.append("ROT")
    if risk_control:
        parts.append("RC")

    return " | ".join(parts)


def build_all_configurations():
    all_configs = {}
    for et_name, entry_thresholds in ENTRY_THRESHOLDS_SPACE.items():
        assets = sorted({asset for _, asset in entry_thresholds.values()})

        # 1. Yield target
        per_asset_targets = []
        for asset in assets:
            allowed = YIELD_TARGETS_SPACE.get(asset, [])
            # e.g., [('x2', 'auto'), ('x2', 'num'), ('x2', 'none')]
            per_asset_targets.append([(asset, yt) for yt in allowed])

        for targets_combo in itertools.product(*per_asset_targets):
            yield_targets = dict(targets_combo)
            # e.g., {'x2', 'auto'}, {'x3', 'num'}

            # 2. Yield values (only where target == "num")
            per_asset_values = []
            for asset, target in yield_targets.items():
                if target == "num":
                    per_asset_values.append([(asset, v) for v in YIELD_VALUES_SPACE])
                else:
                    per_asset_values.append([(asset, None)])

            for values_combo in itertools.product(*per_asset_values):
                yield_values = dict(values_combo)
                # e.g., {'x2', None}, {'x3', 0.75}

                # 3. Rotation
                for rotate in ROTATE_SPACE:

                    # 4. Risk control
                    for risk_control in RISK_CONTROL_SPACE:
                        # Check if configuration is valid
                        if not _is_valid_config(assets, yield_targets, yield_values, rotate, risk_control):
                            continue

                        # Assign a descriptive name for config
                        config_name = _build_config_name(et_name, yield_targets, yield_values, rotate, risk_control)

                        all_configs[config_name] = {
                            "thresholds": entry_thresholds,
                            "yield_targets": yield_targets,
                            "yield_values": yield_values,
                            "rotate": rotate,
                            "risk_control": risk_control
                        }

    return all_configs
