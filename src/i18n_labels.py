"""Label tables and player-payload translations.

Three small catalogs that do not key on whole UI sentences:

``LABEL_CATALOG``
    Chinese rendering → English, for the label tables in :mod:`src` that the
    interface maps values through (map areas, zone groups, economy classes,
    utility names, weapon names).  The tables themselves stay Chinese so every
    export, CSV column and test contract is untouched.
``PLAYER_CATALOG``
    Whole-segment replacements for the replay player document, which is a
    standalone HTML/CSS/JS payload rather than Streamlit-rendered markup.
"""

from __future__ import annotations

#: Chinese label → English.  Sorted by area; comments mirror :mod:`src.tactics`.
LABEL_CATALOG: dict[str, str] = {
    # Zone groups
    "A 区": "A site",
    "B 区": "B site",
    "中路": "Mid",
    "分散站位": "Split",
    "出生点附近": "Near spawn",
    # Mirage areas
    "A 包点": "A site",
    "B 包点": "B site",
    "A1": "A ramp",
    "A2 入口": "A palace entrance",
    "A2（二楼）": "A palace (upper)",
    "A2 平台": "A palace balcony",
    "B 二楼": "B apartments",
    "B 二楼后段": "B apps back",
    "B 二楼外": "B apps outside",
    "B 小": "Catwalk",
    "拱门": "Connector",
    "匪二楼": "T apps",
    "丛林（Jungle）": "Jungle",
    "黑屋": "Underpass",
    "超市": "Shop",
    "狙击房（Sniper's Nest，俗称 VIP）": "Sniper's nest (VIP)",
    "跳台": "Stairs",
    "匪家": "T spawn",
    "警家": "CT spawn",
    "中远": "Top mid",
    "白车": "Truck",
    "下水道": "Underpass",
    # Weapon names
    "沙漠之鹰": "Desert Eagle",
    "双持贝瑞塔": "Dual Berettas",
    "M9 刺刀": "M9 Bayonet",
    # Utility names
    "烟雾弹": "Smoke",
    "闪光弹": "Flashbang",
    "燃烧弹": "Molotov",
    "高爆手雷": "HE grenade",
    "诱饵弹": "Decoy",
    # Smoke callouts
    "警家烟": "CT smoke",
    "拱门烟": "Connector smoke",
    "Jungle 烟": "Jungle smoke",
    "超市烟": "Shop smoke",
    "VIP 烟": "VIP smoke",
    "普通烟雾": "Smoke",
    "明确目标区域": "Named target area",
    # Boundary table values
    "有效接触前样本": "Valid pre-contact samples",
    "交火过早而排除": "Excluded: contact before sample",
    "结束或缺位置": "Excluded: round ended or missing position",
    # Economy class labels are also used as table cell values
    "手枪局": "Pistol round",
    "全起": "Full buy",
    "半起": "Half buy",
    "刚枪": "Force buy",
    "经济局": "Eco",
    "混合 / 英雄枪": "Mixed / hero buy",
    "不确定": "Uncertain",
    "胜者": "Winner",
    "high": "high",
    "medium": "medium",
    "low": "low",
}

#: Player document replacements.  Ordered longest-first at use time so a short
#: key cannot eat part of a longer one.
PLAYER_CATALOG: dict[str, str] = {
    # Static markup
    "装备与道具随本回合 Demo 记录更新；余额为冻结结束快照。":
        "Loadout and utility follow this round's demo records; cash is the freeze-end snapshot.",
    ">▶ 播放<": ">▶ Play<",
    ">Ⅱ 暂停<": ">Ⅱ Pause<",
    "播放进度": "Playback progress",
    "比赛时钟 · 回合 1:55.00": "Match clock · round 1:55.00",
    "红点 = 击杀 · 开启道具图层后显示金点 · 点击标记跳转 · 1× = 现实 1 秒":
        "Red dot = kill · gold dots appear with the utility layer · click a marker to jump · 1× = 1 real second",
    "比赛时钟 · ": "Match clock · ",
    " · 已进行 ": " · elapsed ",
    # Bomb clock labels
    "label:'炸弹'": "label:'Bomb'",
    "label:'回合'": "label:'Round'",
    # HUD row labels
    "'甲'": "'Armor '",
    "'头'": "'Helmet'",
    "'钳'": "'Kit'",
    "装 $": "Eq $",
    "余 ": "Cash ",
    # Marker tooltips
    "' 击杀 '": "' killed '",
    "' 投出'": "' threw '",
    # Grenade abbreviations in the HUD
    "'烟','smoke'": "'SMK','smoke'",
    "'闪','flash'": "'FLS','flash'",
    "'雷','he'": "'HE','he'",
    "'火','fire'": "'MOL','fire'",
    "'诱','decoy'": "'DEC','decoy'",
    # Player name font stack preference in the canvas label
    "Microsoft YaHei": "Inter",
}
