"""Audited de_dust2 utility callout anchors, navmesh mapping, and execute families.

All anchors below were verified jointly against:
1. Unsupervised greedy clustering across 39 local Tier-1 LAN de_dust2 matches.
2. Valve navmesh `area` names from `positions.parquet`.
3. Visual overlay inspection on `data/map_assets/de_dust2.png` (1024x1024).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UtilityAnchor:
    id: str
    grenade_type: str  # "smoke" | "molotov" | "flash"
    label_zh: str
    label_en: str
    x: float  # CS2 world x
    y: float  # CS2 world y
    radius: float  # matching radius in CS2 world units
    region: str  # "A_EXEC" | "B_EXEC" | "MID_CTRL" | "LONG_CTRL" | "ROTATE"


# Audited T-side Smoke anchors (from S01..S12 visual overlay)
SMOKE_ANCHORS: tuple[UtilityAnchor, ...] = (
    UtilityAnchor("sm_mid_doors", "smoke", "中门烟", "Mid Doors", -433.2, 1621.8, 130.0, "MID_CTRL"),
    UtilityAnchor("sm_xbox", "smoke", "X箱烟", "Xbox", -295.4, 1433.7, 115.0, "MID_CTRL"),
    UtilityAnchor("sm_ct_spawn", "smoke", "警家烟", "CT Spawn", -161.6, 2206.9, 150.0, "A_EXEC"),
    UtilityAnchor("sm_b_tunnel", "smoke", "B洞烟", "B Tunnel Exit", -1959.5, 1869.9, 135.0, "B_EXEC"),
    UtilityAnchor("sm_long_cross", "smoke", "A大过点烟", "Long Cross", 1136.1, 2156.0, 150.0, "A_EXEC"),
    UtilityAnchor("sm_b_doors", "smoke", "B门烟", "B Doors", -1287.4, 2270.2, 145.0, "B_EXEC"),
    UtilityAnchor("sm_short_site", "smoke", "A小包点烟", "Short / A Site", 588.4, 2368.4, 140.0, "A_EXEC"),
    UtilityAnchor("sm_long_corner", "smoke", "A大拐角烟", "Long Corner", 1330.0, 1210.0, 160.0, "LONG_CTRL"),
    UtilityAnchor("sm_ct_elevator", "smoke", "电梯/警家斜坡烟", "CT / Elevator", 530.8, 2114.2, 135.0, "A_EXEC"),
    UtilityAnchor("sm_ct_left", "smoke", "警家左侧/中夹B烟", "Mid-to-B / CT Left", -574.3, 2162.5, 145.0, "B_EXEC"),
    UtilityAnchor("sm_short_close", "smoke", "A小近点烟", "Short Close", 407.3, 1943.4, 120.0, "A_EXEC"),
)

# Audited T-side Molotov anchors (from M01..M21 visual overlay)
MOLOTOV_ANCHORS: tuple[UtilityAnchor, ...] = (
    UtilityAnchor("mol_catwalk", "molotov", "X箱/A小火", "Catwalk / Xbox", -120.0, 1475.0, 135.0, "MID_CTRL"),
    UtilityAnchor("mol_short_stairs", "molotov", "A小楼梯火", "Short Stairs", 370.0, 1650.0, 145.0, "MID_CTRL"),
    UtilityAnchor("mol_short_corner", "molotov", "A小转角火", "Short Corner", 458.1, 1984.9, 135.0, "A_EXEC"),
    UtilityAnchor("mol_lower_tun", "molotov", "B1火", "Lower Tunnel", -666.1, 1380.6, 130.0, "MID_CTRL"),
    UtilityAnchor("mol_b_doors_out", "molotov", "B门外/沙袋火", "B Doors / Outside", -1145.9, 2630.8, 145.0, "B_EXEC"),
    UtilityAnchor("mol_elevator", "molotov", "电梯/A大下火", "Elevator / Under A", 700.0, 2170.0, 135.0, "A_EXEC"),
    UtilityAnchor("mol_car", "molotov", "蓝车火", "A Long Car", 1754.7, 1962.2, 155.0, "A_EXEC"),
    UtilityAnchor("mol_a_site", "molotov", "A包点火", "A Site Default", 1070.0, 2565.0, 155.0, "A_EXEC"),
    UtilityAnchor("mol_a_ramp", "molotov", "A斜坡火", "A Ramp", 1440.4, 2506.1, 145.0, "A_EXEC"),
    UtilityAnchor("mol_mid_doors", "molotov", "中门内火", "Mid Doors", -360.0, 1730.0, 130.0, "MID_CTRL"),
    UtilityAnchor("mol_b_site", "molotov", "B包点火", "B Site Default", -1608.7, 2726.0, 170.0, "B_EXEC"),
    UtilityAnchor("mol_ct_deep", "molotov", "警家深点火", "CT Spawn", 49.2, 2061.9, 140.0, "ROTATE"),
    UtilityAnchor("mol_goose", "molotov", "大鹅位火", "Goose", 1153.8, 2939.8, 155.0, "A_EXEC"),
    UtilityAnchor("mol_b_backplat", "molotov", "B后花园/死点火", "B Back Plat", -2053.0, 3068.8, 165.0, "B_EXEC"),
    UtilityAnchor("mol_b_car", "molotov", "B白车火", "B Car / Closet", -2078.8, 1967.9, 150.0, "B_EXEC"),
)

# Audited T-side Flash zones (coarser radius since pops happen in mid-air/lanes)
FLASH_ANCHORS: tuple[UtilityAnchor, ...] = (
    UtilityAnchor("fl_long_doors", "flash", "A大闪", "Long Doors / A Long", 980.0, 620.0, 380.0, "LONG_CTRL"),
    UtilityAnchor("fl_mid_doors", "flash", "中门闪", "Mid Doors", -445.0, 1788.0, 240.0, "MID_CTRL"),
    UtilityAnchor("fl_lower_tun", "flash", "B1闪", "Lower Tunnel", -720.0, 1400.0, 260.0, "MID_CTRL"),
    UtilityAnchor("fl_short", "flash", "A小闪", "Short / Catwalk", 280.0, 1620.0, 280.0, "A_EXEC"),
    UtilityAnchor("fl_a_cross", "flash", "A包点/过点闪", "A Site / Cross", 680.0, 2274.0, 260.0, "A_EXEC"),
    UtilityAnchor("fl_b_site", "flash", "B包点闪", "B Site / Tunnel Exit", -2100.0, 2100.0, 360.0, "B_EXEC"),
)

ALL_ANCHORS: dict[str, UtilityAnchor] = {
    a.id: a for a in (*SMOKE_ANCHORS, *MOLOTOV_ANCHORS, *FLASH_ANCHORS)
}

NAVMESH_ZH: dict[str, str] = {
    "BombsiteA": "A包点",
    "BombsiteB": "B包点",
    "LongA": "A大",
    "LongDoors": "A门",
    "OutsideLong": "A大外",
    "Pit": "大坑",
    "ARamp": "A斜坡",
    "ExtendedA": "A小道",
    "ShortStairs": "A小楼梯",
    "Catwalk": "A小平台",
    "UnderA": "电梯/A大下",
    "CTSpawn": "警家",
    "MidDoors": "中门",
    "Middle": "中路",
    "TopofMid": "匪口/中路上",
    "UpperTunnel": "B二/上洞",
    "LowerTunnel": "B1/下洞",
    "OutsideTunnel": "B洞外",
    "TunnelStairs": "B洞楼梯",
    "BDoors": "B门",
    "Hole": "B狗洞",
    "TSpawn": "匪家",
    "TRamp": "匪坡",
    "Side": "边道",
}

# Player gathering zone buckets for early-tell counting
AREA_TO_ZONE: dict[str, str] = {
    "LongA": "LONG",
    "LongDoors": "LONG",
    "OutsideLong": "LONG",
    "Pit": "LONG",
    "ARamp": "A_SITE",
    "BombsiteA": "A_SITE",
    "UnderA": "A_SITE",
    "Catwalk": "SHORT",
    "ShortStairs": "SHORT",
    "ExtendedA": "SHORT",
    "Middle": "MID",
    "MidDoors": "MID",
    "TopofMid": "MID",
    "UpperTunnel": "B_TUN",
    "OutsideTunnel": "B_TUN",
    "TunnelStairs": "B_TUN",
    "LowerTunnel": "LOWER",
    "BDoors": "B_SITE",
    "Hole": "B_SITE",
    "BombsiteB": "B_SITE",
    "CTSpawn": "CT",
    "TSpawn": "T_SPAWN",
    "TRamp": "T_SPAWN",
}

# Strictly anti-leakage boundary for Early Tells.
# Only upstream map-control / opener utility may be inspected as pre-execute tells.
# Site/choke execution utility (e.g., B tunnel smoke, B doors smoke, sandbox molly,
# B site flash, A long car molly, A site/cross flash) is strictly EXCLUDED.
UPSTREAM_TELL_ANCHORS: frozenset[str] = frozenset({
    "sm_long_corner",
    "sm_xbox",
    "sm_mid_doors",
    "mol_catwalk",
    "mol_short_stairs",
    "mol_lower_tun",
    "mol_mid_doors",
    "fl_long_doors",
    "fl_mid_doors",
    "fl_lower_tun",
})

EXCLUDED_EXECUTE_ANCHORS: frozenset[str] = frozenset(ALL_ANCHORS.keys()) - UPSTREAM_TELL_ANCHORS

# Upstream staging zones used for positioning tells (strictly excludes bombsites,
# B Doors, Hole, A Ramp, Under A, and Extended A close to site).
UPSTREAM_AREA_TO_ZONE: dict[str, str] = {
    "OutsideLong": "LONG_UP",
    "LongDoors": "LONG_UP",
    "LongA": "LONG_UP",
    "Catwalk": "SHORT_UP",
    "ShortStairs": "SHORT_UP",
    "TopofMid": "MID_UP",
    "Middle": "MID_UP",
    "MidDoors": "MID_UP",
    "LowerTunnel": "LOWER_UP",
    "OutsideTunnel": "B_TUN_UP",
    "UpperTunnel": "B_TUN_UP",
    "TunnelStairs": "B_TUN_UP",
    "TSpawn": "T_SPAWN",
    "TRamp": "T_SPAWN",
}

FAMILY_META: dict[str, dict[str, str]] = {
    "A_SPLIT": {"zh": "A 大小夹击", "en": "A Split", "site": "A"},
    "A_SHORT": {"zh": "A 小爆弹", "en": "A Short Execute", "site": "A"},
    "A_LONG": {"zh": "A 大爆弹", "en": "A Long Execute", "site": "A"},
    "B_SPLIT": {"zh": "中路夹 B", "en": "Mid-to-B Split", "site": "B"},
    "B_TUNNEL": {"zh": "B 洞爆弹", "en": "B Tunnel Execute", "site": "B"},
    "A_LONG_CTRL": {"zh": "抢 A 大控图", "en": "A Long Control", "site": "CTRL"},
    "MID_DEFAULT": {"zh": "默认控中 / 探测", "en": "Mid Default / Probe", "site": "CTRL"},
}


def assign_subvariant(family: str, sig_nodes: list[str]) -> tuple[str, str, str]:
    """Collapse exact smoke+molly hashes into crisp tactical sub-variants."""
    ids = set(sig_nodes)
    if family == "B_TUNNEL":
        if "sm_b_doors" in ids and bool(ids & {"mol_b_doors_out", "mol_b_site", "mol_b_backplat", "mol_b_car"}):
            return ("btun_doors_clear", "B门烟 + 清包点/沙袋火", "B Doors smoke + site/sandbox clear")
        if "sm_b_tunnel" in ids and bool(ids & {"sm_ct_spawn", "sm_b_doors", "sm_ct_left"}):
            return ("btun_wall_cross", "B洞烟 + 过点/警家封锁", "B Tunnel smoke + cross/CT block")
        if bool(ids & {"sm_b_doors", "sm_b_tunnel"}) and not any(i.startswith("mol_") for i in ids):
            return ("btun_smoke_wall", "B洞/B门纯烟阵快扑", "Smoke-only B rush wall")
        if any(i.startswith("mol_") for i in ids) and not bool(ids & {"sm_b_doors", "sm_b_tunnel"}):
            return ("btun_molly_hit", "纯火清点强提", "Molotov-heavy B entry")
        return ("btun_other", "其余 B洞组合", "Other B Tunnel mix")

    if family == "B_SPLIT":
        if "sm_ct_left" in ids and ("sm_ct_spawn" in ids or "mol_ct_deep" in ids or "sm_b_doors" in ids):
            return ("bsplit_ct_wall", "警家双烟/深点中夹", "CT Spawn dual-smoke split")
        if "sm_b_doors" in ids and bool(ids & {"mol_b_doors_out", "mol_b_site", "mol_b_backplat"}):
            return ("bsplit_doors_clear", "B门烟 + 包点/沙袋协同火", "B Doors + site clear support")
        if bool(ids & {"sm_b_doors", "sm_b_tunnel"}) and bool(ids & {"sm_ct_spawn", "sm_mid_doors", "sm_ct_left"}):
            return ("bsplit_dual_sm", "B洞/B门 + 中警协同烟", "Tunnel + Mid/CT dual smokes")
        return ("bsplit_other", "其余中夹 B 组合", "Other Mid-to-B mix")

    if family == "A_SPLIT":
        if "sm_long_cross" in ids and bool(ids & {"sm_short_close", "sm_short_site", "sm_ct_elevator", "mol_short_corner"}):
            return ("asplit_long_short_sm", "A大过点 + A小协同烟火", "Long Cross + Short synergy")
        if bool(ids & {"sm_short_site", "sm_ct_elevator"}) and bool(ids & {"mol_goose", "mol_a_site", "mol_a_ramp", "mol_elevator"}):
            return ("asplit_short_clear", "A小/电梯烟 + 清包点火", "Short/Elevator + site clear")
        if "sm_long_cross" in ids and "mol_car" in ids:
            return ("asplit_long_car", "过点烟 + 蓝车火压制", "Long Cross + Car molly")
        if "sm_ct_spawn" in ids or "mol_short_corner" in ids or "mol_short_stairs" in ids:
            return ("asplit_mid_setup", "警家/A小转角牵制", "CT / Short corner setup")
        return ("asplit_other", "其余 A夹击组合", "Other A Split mix")

    if family == "A_SHORT":
        if "sm_ct_elevator" in ids and bool(ids & {"sm_short_site", "sm_ct_spawn", "sm_short_close"}):
            return ("ashort_dual_sm", "电梯 + A小/警家双烟", "Elevator + Short/CT smokes")
        if "sm_short_site" in ids and bool(ids & {"mol_goose", "mol_a_site", "mol_a_ramp"}):
            return ("ashort_site_clear", "A小烟 + 大鹅/包点火", "Short smoke + site/goose clear")
        if "sm_ct_spawn" in ids:
            return ("ashort_ct_probe", "警家烟 + A小前压", "CT Spawn smoke + Short push")
        if any(i.startswith("mol_") for i in ids):
            return ("ashort_molly_hit", "A小清点火阵", "Short molly-led hit")
        return ("ashort_other", "其余 A小组合", "Other A Short mix")

    if family == "A_LONG":
        if "sm_long_cross" in ids and bool(ids & {"mol_car", "mol_a_site", "mol_a_ramp", "mol_elevator", "mol_goose"}):
            return ("along_cross_clear", "A大过点烟 + 清点火", "Long Cross + site/car clear")
        if bool(ids & {"mol_a_ramp", "mol_goose", "mol_a_site", "mol_elevator"}):
            return ("along_molly_hit", "斜坡/大鹅清点火阵", "Ramp/Goose molly hit")
        if "sm_long_cross" in ids:
            return ("along_cross_fast", "A大过点烟快打", "Long Cross fast push")
        return ("along_other", "其余 A大组合", "Other A Long mix")

    if family == "A_LONG_CTRL":
        if "sm_long_cross" in ids and "mol_car" in ids:
            return ("lctrl_std", "过点烟 + 蓝车火（标准抢大）", "Long Cross + Car (standard take)")
        return ("lctrl_other", "其余抢 A大探测", "Other Long control utility")

    if bool(ids & {"mol_short_stairs", "mol_short_corner"}):
        return ("def_short_probe", "A小楼梯/转角试探", "Short stairs/corner probe")
    if "sm_ct_spawn" in ids:
        return ("def_ct_fake", "单警家/中路干扰", "CT Spawn default/fake")
    if bool(ids & {"sm_mid_doors", "sm_xbox", "mol_catwalk"}):
        return ("def_mid_xbox", "中门/X箱默认控图", "Mid Doors / Xbox default")
    return ("def_other", "其余默认探测", "Other default probe")
