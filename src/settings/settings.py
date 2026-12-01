import streamlit as st
from dataclasses import fields
from src.settings.config import Settings, SECTIONS
from src.utils.utils import _get_settings


def _restore_defaults():
    # Callbacks run before the next script run, so the inputs can be reset before they are created
    for f in fields(Settings):
        st.session_state.pop(f"settings_{f.name}", None)
    st.session_state['settings'] = Settings()


def run():
    st.markdown("Global parameters of the simulations. **Evaluation** uses them for every configuration and "
                "**Backtest** takes the initial capital and the debt yield as default values (editable in each run).")

    current = _get_settings()
    values = {}
    for section, title in SECTIONS.items():
        st.subheader(title)
        section_fields = [f for f in fields(Settings) if f.metadata["section"] == section]
        cols = st.columns(4)
        for i, f in enumerate(section_fields):
            key = f"settings_{f.name}"
            # Inputs start from the saved settings (Streamlit removes their state when this page is not shown)
            if key not in st.session_state:
                st.session_state[key] = getattr(current, f.name)
            values[f.name] = cols[i % 4].number_input(f.metadata["label"], key=key, help=f.metadata["help"], **f.metadata["input"])

    # Save the settings for the rest of the pages
    st.session_state['settings'] = Settings(**values)

    st.button("Restore defaults", on_click=_restore_defaults)
