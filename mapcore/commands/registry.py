"""Reading the command list, registry.yaml (AD-3): the commands, where each works and its menu.

The keys are in the key maps (keys.py, P3-T31a). The functions here that need keys take "keys", the
keys in use by command name, as the session makes them from the chosen key map and your keys. A
command missing from them has the key of its version's Windows key map, and with no keys at all
that key map's keys are used.

Key names are shared by both shells. Each shell turns its own key events into
these names, then looks them up in the keys built here:

* letters and digits: "C", "R", "1"
* named keys: Up, Down, Left, Right, Page Up, Page Down, Home, End, Space,
  Enter, Backspace, Delete, Escape, Tab, F1 to F12
* the number pad's digits: Num 0 to Num 9. Where no command is on one, it is the same digit's key (P6-T45)
* modifiers first, in the order Ctrl, Alt, Shift, Cmd, joined with "+":
  "Shift+Space", "Ctrl+Space", "Ctrl+Shift+Page Up", "Shift+Cmd+F". On a Mac,
  Ctrl is the Control key, Alt is Option and Cmd is Command; Windows has no Cmd.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from mapcore import load_yaml

from mapcore.commands import keys as keymaps
from mapcore.commands.keys import MODIFIERS, split_key

__all__ = ["MODIFIERS", "split_key"]   # kept here too, for the shells and tools that read them from here

REGISTRY_FILE = Path(__file__).resolve().parent / "registry.yaml"
ALL_PLATFORMS = ("desktop", "web")
NAMED_KEYS = {"Up", "Down", "Left", "Right", "Page Up", "Page Down", "Home", "End", "Space", "Enter",
              "Backspace", "Delete", "Escape", "Tab", "Insert", "Caps Lock", *(f"F{i}" for i in range(1, 13)),
              *(f"Num {i}" for i in range(10))}
# A region whose keys come before another's, which has every other key: roaming's before shape mode's (P6-T45).
FALLS_TO = {"shape_roam": "shape"}


@dataclass(frozen=True)
class Command:
    name: str
    label: str
    region: str
    menu: str
    platforms: tuple[str, ...]
    latest_only: bool = False
    pointer: bool = False
    held: bool = False
    toggle: bool = False


def key_text(key: str, system: str = "windows") -> str:
    """A key as it is said and shown: a symbol becomes a word, so a screen reader
    that does not say punctuation still says it: "Ctrl+," is "Ctrl+Comma" (PO
    feedback on checklist 2, second pass). Any symbol works: one not in the
    templates is named from its Unicode name. On a Mac the modifiers have the
    Mac's names: "Shift+Cmd+F" is "Shift+Command+F", "Alt+Left" is "Option+Left"."""
    if not key:
        return key
    from mapcore.describe import templates

    mods, base = split_key(key)
    if system == "mac":
        names = templates().get("mac_modifiers", {})
        mods = [names.get(m, m) for m in mods]
    if len(base) == 1 and not base.isalnum():
        word = templates().get("key_names", {}).get(base)
        if word is None:
            import unicodedata

            word = unicodedata.name(base, base).capitalize()
        base = word
    elif base.startswith("Num "):
        base = templates()["number_pad_key"].format(digit=base[4:])
    return "+".join(mods + [base])


def without_pad(key: str) -> str:
    """The number pad's digit as the same digit's key: "Ctrl+Num 7" is "Ctrl+7". Any other key as it is."""
    mods, base = split_key(key)
    return keymaps.join_key(mods, base[4:]) if base.startswith("Num ") else key


def valid_key(key: str) -> bool:
    mods, base = split_key(key)
    if any(m not in MODIFIERS for m in mods) or len(set(mods)) != len(mods):
        return False
    if mods != sorted(mods, key=MODIFIERS.index):
        return False
    return base in NAMED_KEYS or (len(base) == 1 and (base.isupper() or base.isdigit() or not base.isalpha()))


@lru_cache(maxsize=1)
def _raw() -> dict:
    return load_yaml(REGISTRY_FILE.read_text(encoding="utf-8"))


def panel_groups() -> list[str]:
    """The Information panel's groups, by id, in order."""
    return list(_raw()["panel_groups"])


def _entries() -> list[dict]:
    """The registry's commands, with an each_panel_group entry made into one command for each
    panel group: panel.within, panel.nearby, and so on. Their keys are in the key maps."""
    from mapcore.describe import say

    out = []
    for c in _raw()["commands"]:
        if not c.get("each_panel_group"):
            out.append(c)
            continue
        for group in panel_groups():
            out.append({**c, "name": f"panel.{group}", "label": c["label"].format(group=say(f"panel.{group}"))})
    return out


MENU_STATES = ("fixed", "cardinal", "free", "hierarchy")   # the ways of moving a menu item can be shown in


def _menu_items(menu: dict) -> list[dict]:
    """A menu's items as {"command", "when"}, with {"command": "-"} for a line between sections."""
    out = []
    for item in menu.get("items") or []:
        if isinstance(item, str):
            out.append({"command": item, "when": MENU_STATES})
        else:
            out.append({"command": item["command"], "when": tuple(item.get("when") or MENU_STATES)})
    return out


def _expand(name: str) -> list[str]:
    """A command name in a menu, as the commands it stands for."""
    return [f"panel.{g}" for g in panel_groups()] if name == "panel.group" else [name]


@lru_cache(maxsize=1)
def _menu_of() -> dict[str, str]:
    """The menu each command is in, by command name."""
    out: dict[str, str] = {}
    for menu in _raw()["menus"]:
        for item in _menu_items(menu):
            for name in _expand(item["command"]):
                if name != "-":
                    out.setdefault(name, menu["label"])
    return out


@lru_cache(maxsize=1)
def load() -> tuple[Command, ...]:
    return tuple(
        Command(
            name=c["name"], label=c["label"], region=c.get("region", "map"),
            menu=_menu_of().get(c["name"], ""), platforms=tuple(c.get("platforms") or ALL_PLATFORMS),
            latest_only=bool(c.get("latest_only")), pointer=bool(c.get("pointer")),
            held=bool(c.get("held")), toggle=bool(c.get("toggle")),
        )
        for c in _entries()
    )


def by_name(name: str) -> Command:
    for c in load():
        if c.name == name:
            return c
    raise KeyError(name)


def for_platform(platform: str) -> list[Command]:
    return [c for c in load() if platform in c.platforms]


def default_keys(platform: str) -> dict[str, str]:
    """The keys of the platform's Windows key map, by command name: the keys when no others are given."""
    return keymaps.resolve(None, platform, "windows")


def default_key(name: str, platform: str = "desktop") -> str:
    """One command's key in the platform's Windows key map, or "" for none."""
    return default_keys(platform).get(name, "")


def _keys(platform: str, keys: dict | None) -> dict[str, str]:
    return {**default_keys(platform), **keys} if keys else default_keys(platform)


def key_of(command: Command, keys: dict[str, str]) -> str:
    """The command's key in the keys in use, or "" for none."""
    return keys.get(command.name, "")


def keymap(platform: str, keys: dict | None = None) -> dict[str, dict[str, str]]:
    """{region: {key: command name}} for one platform. The number pad's digits, and the keys a region takes from
    another (FALLS_TO), are written out, so a shell only looks a key up."""
    keys = _keys(platform, keys)
    out: dict[str, dict[str, str]] = {"map": {}, "panel": {}, "details": {}, "global": {}}
    for c in for_platform(platform):
        key = key_of(c, keys)
        if key:
            out.setdefault(c.region, {})[key] = c.name
    for of in out.values():
        for key, name in list(of.items()):
            mods, base = split_key(key)
            if len(base) == 1 and base.isdigit():
                of.setdefault(keymaps.join_key(mods, f"Num {base}"), name)
    for region, other in FALLS_TO.items():
        out[region] = {**out.get(other, {}), **out.get(region, {})}
    return out


def command_for_key(platform: str, key: str, region: str = "map", keys: dict | None = None) -> Command | None:
    """The command a key runs when the given region has focus: the region's own
    keys (the map's, or the Information panel's), then the keys that work anywhere."""
    keys = _keys(platform, keys)
    regions = [r for r in (region, FALLS_TO.get(region), "global") if r]
    commands = for_platform(platform)
    for where in regions:
        for name in dict.fromkeys((key, without_pad(key))):
            for c in commands:
                if c.region == where and key_of(c, keys) == name:
                    return c
    return None


def commands_for_key(platform: str, key: str, keys: dict | None = None) -> list[Command]:
    """Every command on a key, in any region: what the key describer lists."""
    keys = _keys(platform, keys)
    return [c for c in for_platform(platform) if key and key_of(c, keys) in (key, without_pad(key))]


def clash(platform: str, command: str, key: str, keys: dict | None = None) -> Command | None:
    """The other command that already has this key where they would meet, or
    None. A global key meets every command; a map key meets map and global ones."""
    keys = _keys(platform, keys)
    mine = by_name(command)
    for c in for_platform(platform):
        if c.name == command or key_of(c, keys) != key:
            continue
        if mine.region == "global" or c.region == "global" or mine.region == c.region:
            return c
    return None


def menus(platform: str, keys: dict | None = None, system: str = "windows", state: str = "fixed") -> list[dict]:
    """The menu bar: [{label, access, items: [{name, label, key, key_text, toggle, section}]}], in the order of
    the registry's menus. state is the way of moving you are in: fixed, cardinal, free or hierarchy. It
    chooses the items shown, and the words of the four moves (the PO, 30 November 2026). section is True
    on an item that starts a new section of its menu, after a line."""
    from mapcore.describe import say

    keys = _keys(platform, keys)
    mine = {c.name: c for c in for_platform(platform)}
    move_words = say(f"controls.labels.{'facing' if state in ('cardinal', 'free') else state}")
    out = []
    for menu in _raw()["menus"]:
        items, line = [], False
        for item in _menu_items(menu):
            if item["command"] == "-":
                line = bool(items)
                continue
            if state not in item["when"]:
                continue
            for name in _expand(item["command"]):
                c = mine.get(name)
                if c is None:
                    continue
                label = move_words.get(name, c.label) if name.startswith(("move.", "zoom.")) else c.label
                items.append({"name": name, "label": label, "key": key_of(c, keys),
                              "key_text": key_text(key_of(c, keys), system), "toggle": c.toggle, "section": line})
                line = False
        if items:
            out.append({"label": menu["label"], "access": menu.get("access", ""), "items": items})
    return out


def latest_only(platform: str) -> list[str]:
    return [c.name for c in for_platform(platform) if c.latest_only]


def held_keys(platform: str) -> list[str]:
    return [c.name for c in for_platform(platform) if c.held]


def describe(platform: str, keys: dict | None = None, system: str = "windows", state: str = "fixed") -> dict:
    """Everything a shell needs from the command list and the keys in use, as plain data."""
    return {"keymap": keymap(platform, keys), "menus": menus(platform, keys, system, state),
            "latest_only": latest_only(platform), "held": held_keys(platform)}
