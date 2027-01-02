"""Single source of truth for CS2 weapon and utility classification and labels.

Previously the rifle / SMG / pistol / grenade / ignored-item lists were
duplicated across ``src/economy.py``, ``app.py``'s freeze-end table, and the
JavaScript OB HUD inside ``round_playback_html``.  The copies had already
drifted (the HUD missed SMGs/shotguns, and the freeze-end panel looked for
``"he grenade"`` instead of ``"high explosive grenade"``).

Keeping classification rules and localized display labels here ensures the
economy classifier, Python tables, and browser HUD always agree.
"""

from __future__ import annotations

from collections.abc import Mapping

from .i18n import is_english

RIFLES: frozenset[str] = frozenset({
    "ak-47", "m4a1", "m4a1-s", "m4a4", "galil ar", "famas",
    "aug", "sg 553", "ssg 08", "scar-20", "g3sg1",
})
SNIPERS: frozenset[str] = frozenset({"awp"})
SMGS_SHOTGUNS: frozenset[str] = frozenset({
    "mac-10", "mp9", "mp7", "mp5-sd", "ump-45", "p90", "pp-bizon",
    "nova", "xm1014", "mag-7", "sawed-off", "m249", "negev",
})
UPGRADED_PISTOLS: frozenset[str] = frozenset({
    "p250", "cz75-auto", "five-seven", "tec-9", "desert eagle", "r8 revolver",
})
STARTER_PISTOLS: frozenset[str] = frozenset({
    "glock-18", "usp-s", "usp", "p2000", "dual berettas",
})
SPECIAL_WEAPONS: frozenset[str] = frozenset({"zeus x27", "taser"})

IGNORED_ITEMS: frozenset[str] = frozenset({
    "knife", "karambit", "m9 bayonet", "butterfly knife", "bayonet",
    "flip knife", "gut knife", "huntsman knife", "falchion knife",
    "shadow daggers", "navaja knife", "stiletto knife", "talon knife",
    "skeleton knife", "paracord knife", "survival knife", "nomad knife",
    "classic knife", "ursus knife", "kukri knife", "bowie knife",
    "c4", "c4 explosive",
})

GRENADE_WORDS: frozenset[str] = frozenset({
    "grenade", "flashbang", "smoke", "molotov", "incendiary", "hegrenade",
    "decoy", "breach charge", "fire bomb",
})

# Canonical display mapping for normalized grenade inventory names.
GRENADE_KINDS: Mapping[str, tuple[str, str, str]] = {
    "smoke grenade": ("smoke", "烟", "SMK"),
    "smoke": ("smoke", "烟", "SMK"),
    "smokegrenade": ("smoke", "烟", "SMK"),
    "flashbang": ("flash", "闪", "FLS"),
    "flash": ("flash", "闪", "FLS"),
    "high explosive grenade": ("he", "雷", "HE"),
    "he grenade": ("he", "雷", "HE"),
    "hegrenade": ("he", "雷", "HE"),
    "he": ("he", "雷", "HE"),
    "molotov": ("fire", "火", "MOL"),
    "incendiary": ("fire", "火", "INC"),
    "incendiary grenade": ("fire", "火", "INC"),
    "inferno": ("fire", "火", "MOL"),
    "decoy": ("decoy", "诱", "DEC"),
    "decoy grenade": ("decoy", "诱", "DEC"),
}

# Internal kill/event weapon codes -> (zh, en).
_WEAPON_DISPLAY_NAMES: Mapping[str, tuple[str, str]] = {
    "ak47": ("AK-47", "AK-47"),
    "awp": ("AWP", "AWP"),
    "aug": ("AUG", "AUG"),
    "bizon": ("PP-Bizon", "PP-Bizon"),
    "cz75a": ("CZ75-Auto", "CZ75-Auto"),
    "deagle": ("沙漠之鹰", "Desert Eagle"),
    "elite": ("双持贝瑞塔", "Dual Berettas"),
    "famas": ("FAMAS", "FAMAS"),
    "fiveseven": ("Five-SeveN", "Five-SeveN"),
    "g3sg1": ("G3SG1", "G3SG1"),
    "galilar": ("Galil AR", "Galil AR"),
    "glock": ("Glock-18", "Glock-18"),
    "hegrenade": ("高爆手雷", "HE grenade"),
    "hkp2000": ("P2000", "P2000"),
    "incgrenade": ("燃烧弹", "Incendiary"),
    "inferno": ("燃烧弹", "Molotov"),
    "knife": ("匕首", "Knife"),
    "knife_m9_bayonet": ("M9 刺刀", "M9 Bayonet"),
    "m249": ("M249", "M249"),
    "m4a1": ("M4A4", "M4A4"),
    "m4a1_silencer": ("M4A1-S", "M4A1-S"),
    "mac10": ("MAC-10", "MAC-10"),
    "mag7": ("MAG-7", "MAG-7"),
    "molotov": ("燃烧弹", "Molotov"),
    "mp5sd": ("MP5-SD", "MP5-SD"),
    "mp7": ("MP7", "MP7"),
    "mp9": ("MP9", "MP9"),
    "negev": ("Negev", "Negev"),
    "nova": ("Nova", "Nova"),
    "p250": ("P250", "P250"),
    "p90": ("P90", "P90"),
    "revolver": ("R8 左轮", "R8 Revolver"),
    "sawedoff": ("Sawed-Off", "Sawed-Off"),
    "scar20": ("SCAR-20", "SCAR-20"),
    "sg556": ("SG 553", "SG 553"),
    "ssg08": ("SSG 08", "SSG 08"),
    "taser": ("电击枪", "Zeus x27"),
    "tec9": ("Tec-9", "Tec-9"),
    "ump45": ("UMP-45", "UMP-45"),
    "usp_silencer": ("USP-S", "USP-S"),
    "xm1014": ("XM1014", "XM1014"),
}


def clean_item_name(value: object) -> str:
    """Normalize an inventory item string for consistent lookup."""
    return " ".join(str(value).strip().lower().replace("_", "-").split())


def is_grenade(item: str) -> bool:
    """Return True when a normalized item string represents utility."""
    cleaned = clean_item_name(item)
    return cleaned in GRENADE_KINDS or any(word in cleaned for word in GRENADE_WORDS)


def grenade_badge(item: str, *, english: bool | None = None) -> tuple[str, str] | None:
    """Return ``(kind, short_label)`` for a utility item, or ``None``."""
    use_english = is_english() if english is None else english
    cleaned = clean_item_name(item)
    entry = GRENADE_KINDS.get(cleaned)
    if entry is None:
        return None
    kind, zh_label, en_label = entry
    return kind, (en_label if use_english else zh_label)


def weapon_tier(item: str) -> str | None:
    """Map an inventory item to an economy weapon tier."""
    cleaned = clean_item_name(item)
    if not cleaned or cleaned in IGNORED_ITEMS or is_grenade(cleaned):
        return None
    if cleaned in RIFLES:
        return "rifle"
    if cleaned in SNIPERS:
        return "sniper"
    if cleaned in SMGS_SHOTGUNS:
        return "smg_shotgun"
    if cleaned in UPGRADED_PISTOLS:
        return "upgraded_pistol"
    if cleaned in STARTER_PISTOLS:
        return "starter_pistol"
    if cleaned in SPECIAL_WEAPONS:
        return "special"
    return "unknown_weapon"


def weapon_display_name(internal: str, *, english: bool | None = None) -> str:
    """Return the localized display name for a kill/event weapon code.

    Resolved dynamically on every call so switching the UI language always
    updates weapon names immediately (unlike a module-level ``t()`` dict).
    """
    use_english = is_english() if english is None else english
    key = str(internal).strip().lower()
    entry = _WEAPON_DISPLAY_NAMES.get(key)
    if entry is None:
        return str(internal)
    return entry[1] if use_english else entry[0]


def hud_weapon_rules_payload(*, english: bool | None = None) -> dict[str, object]:
    """Export the exact weapon and grenade tables consumed by the replay HUD JS."""
    use_english = is_english() if english is None else english
    return {
        "skip": sorted(IGNORED_ITEMS),
        "primary": sorted(RIFLES | SNIPERS | SMGS_SHOTGUNS),
        "secondary": sorted(UPGRADED_PISTOLS | STARTER_PISTOLS | SPECIAL_WEAPONS),
        "grenades": {
            name: [en_label if use_english else zh_label, kind]
            for name, (kind, zh_label, en_label) in GRENADE_KINDS.items()
        },
    }
