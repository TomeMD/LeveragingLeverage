from dataclasses import dataclass, field, fields

# Sections of the Settings page (key -> title)
SECTIONS = {
    "capital": "Capital and debt",
    "costs": "Costs",
    "evaluation": "Evaluation",
}


def _setting(default, section, label, help_text, **input_args):
    # A setting with its default value, the section of the Settings page where it is shown, its help text
    # (one place for the Settings page and the metric helps) and the arguments of its input widget
    return field(default=default, metadata={"section": section, "label": label, "help": help_text, "input": input_args})


@dataclass(frozen=True)
class Settings:
    """Global parameters of the simulations: Evaluation uses them and Backtest takes them as default values."""

    initial_capital: int = _setting(
        10_000, "capital", "Initial capital (€)",
        "Borrowed capital available to invest. Evaluation uses it for every configuration and Backtest as its default value.",
        min_value=1_000, max_value=1_000_000, step=1_000)
    debt_yield: float = _setting(
        0.0325, "capital", "Debt yield (annual)",
        "Annual interest rate of the borrowed money, charged daily (rate / 360) while there is debt. 0.0325 = 3.25%.",
        min_value=0.0, max_value=1.0, step=0.0001, format="%0.4f")
    ter: float = _setting(
        0.0075, "costs", "TER of leveraged assets (annual)",
        "Total expense ratio of the leveraged assets (x2, x3...), discounted daily from their value. 0.0075 = 0.75%.",
        min_value=0.0, max_value=0.1, step=0.0005, format="%0.4f")
    fee_pct: float = _setting(
        0.0012, "costs", "Trading fee (fraction of the amount)",
        "Broker fee paid on every buy and sell, as a fraction of the traded amount. 0.0012 = 0.12%.",
        min_value=0.0, max_value=0.05, step=0.0001, format="%0.4f")
    min_fee: float = _setting(
        1.0, "costs", "Minimum fee per trade (€)",
        "Fees are never lower than this amount.",
        min_value=0.0, max_value=100.0, step=0.5, format="%0.2f")
    min_trade_value: float = _setting(
        5.0, "costs", "Minimum trade (€)",
        "Buys and sells below this amount are skipped, to avoid micro-trades with very high fees.",
        min_value=0.0, max_value=10_000.0, step=1.0, format="%0.2f")
    min_coverage: float = _setting(
        0.9, "evaluation", "Minimum period coverage",
        "Evaluation periods covered by the loaded dataset below this fraction are evaluated anyway, but a warning is shown. 0.9 = 90%.",
        min_value=0.0, max_value=1.0, step=0.05, format="%0.2f")


# Default values (also the defaults of the engine parameters)
DEFAULTS = Settings()


def section_values(settings, *sections):
    # Values of the settings in the given sections (e.g. to detect if they have changed since the last run)
    return {f.name: getattr(settings, f.name) for f in fields(settings) if f.metadata["section"] in sections}
