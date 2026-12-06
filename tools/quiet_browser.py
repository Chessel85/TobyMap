"""Options that start a browser with no sound, for the timing tools (P4-T7b).

Chromium makes no sound with no window on the screen, but Firefox still plays
TobyMap's earcons through the laptop's speakers. These options turn the sound
off in both, so a long timing run is never heard. The page still makes its
sounds as it would; only what reaches the speakers is silenced.
"""
from __future__ import annotations


def launch_options(name: str) -> dict:
    """Keyword arguments for Playwright's launch or launch_persistent_context, for browser name."""
    if name == "firefox":
        return {"firefox_user_prefs": {"media.volume_scale": "0.0"}}
    if name == "chromium":
        return {"args": ["--mute-audio"]}
    return {}
