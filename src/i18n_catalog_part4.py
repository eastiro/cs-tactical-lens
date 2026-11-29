"""Fourth catalog part: the large HTML panel templates, verbatim.

These keys include their original leading newline and indentation because the
catalog lookup is exact. They are the panels the workspace and replay pages
render as raw HTML, so the whole block is translated as one unit and the
``{}`` placeholders stay in their original order unless the English needs a
different word order (which is allowed).
"""

from __future__ import annotations

#: The replay player document.  It is translated by ``player_text()`` using
#: whole-segment replacement rather than being wrapped in ``t()``, because its
#: CSS and JavaScript braces must never pass through ``str.format``.
PLAYER_TEMPLATE_KEY = """
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; }
  html, body { margin: 0; background: #05080d; color: #e9eff7; font-family: Inter, "Microsoft YaHei", sans-serif; overflow-x: hidden; overflow-y: auto; }
  ::selection { background: rgba(86,226,164,.28); color: #f2fbf6; }
  * { scrollbar-width: thin; scrollbar-color: #2b3646 transparent; }
  .shell { width: 100%; padding: 0; }
  .replay-grid { display: grid; grid-template-columns: minmax(0, 650px); grid-template-areas: 'map'; justify-content: center; width: 100%; margin: 0 auto; }
  .stage { grid-area: map; position: relative; width: 100%; aspect-ratio: 1; margin: 0; background: #0c121b; border: 1px solid rgba(151,173,203,.16); border-radius: 12px; overflow: hidden; box-shadow: 0 24px 60px -18px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.03); }
  .stage::before { content: ''; position: absolute; inset: 0 0 auto 0; height: 1px; background: linear-gradient(90deg, rgba(86,226,164,.5), rgba(77,163,255,.2) 45%, transparent 78%); z-index: 2; pointer-events: none; }
  canvas { display: block; width: 100%; height: 100%; }
  .badge { position: absolute; top: 10px; left: 10px; padding: 5px 9px; background: rgba(5,8,13,.88); border: 1px solid rgba(151,173,203,.22); border-radius: 5px; color: #dbe3ec; font: 600 11px ui-monospace, Consolas, monospace; font-variant-numeric: tabular-nums; backdrop-filter: blur(6px); }
  .controls { display: grid; grid-template-columns: auto auto minmax(0,1fr); align-items: center; gap: 8px; width: min(100%, 650px); margin: 10px auto 0; }
  button { height: 34px; padding: 0 13px; border: 1px solid rgba(151,173,203,.22); border-radius: 7px; background: linear-gradient(180deg,#131f2b,#0e1721); color: #e9eff7; font-weight: 650; cursor: pointer; transition: border-color .14s ease, background .14s ease, transform .14s ease; }
  button:hover { transform: translateY(-1px); }
  button:hover, button.active { border-color: rgba(86,226,164,.55); background: linear-gradient(180deg,#182733,#12202b); }
  button.active { box-shadow: 0 0 0 1px rgba(86,226,164,.18) inset; }
  .speeds { display: flex; gap: 4px; }
  .speeds button { padding: 0 9px; color: #8f9bad; font: 600 11px ui-monospace, Consolas, monospace; }
  .speeds button.active { color: #d9f5e7; }
  .timeline-panel { min-width: 0; }
  .timeline-track { position: relative; height: 22px; display: flex; align-items: center; }
  input[type=range] { position: relative; z-index: 2; width: 100%; height: 6px; margin: 0; appearance: none; border-radius: 999px; background: linear-gradient(to right,#56e2a4 0%,#56e2a4 0%,#28313f 0%,#28313f 100%); cursor: pointer; }
  input[type=range]::-webkit-slider-thumb { appearance: none; width: 14px; height: 14px; border-radius: 50%; border: 2px solid #e4f6ec; background: #56e2a4; box-shadow: 0 0 0 4px rgba(86,226,164,.16); }
  .markers { position: absolute; z-index: 3; left: 7px; right: 7px; top: 0; height: 6px; pointer-events: none; }
  .marker { position: absolute; width: 5px; height: 5px; padding: 0; min-width: 0; border: 0; border-radius: 50%; transform: translateX(-50%); pointer-events: auto; transition: transform .12s ease; }
  .marker.kill { background: #ff5f65; box-shadow: 0 0 0 2px rgba(255,95,101,.16); }
  .marker.utility { background: #f0aa3c; box-shadow: 0 0 0 2px rgba(240,170,60,.13); }
  .marker.kill:hover { background: #ff5f65; transform: translateX(-50%) scale(1.6); }
  .marker.utility:hover { background: #f0aa3c; transform: translateX(-50%) scale(1.6); }
</style>
</head>
<body>
</body>
</html>
"""

PART_FOUR: dict[str, str] = {
    # ── Replay player document ────────────────────────────────────────
    # Translated by player_text(); see PLAYER_CATALOG for the segment rules.
    # (The player template is not a catalog key — its braces belong to CSS/JS.)

    # ── Replay event panel ────────────────────────────────────────────
    """
        <div class="round-panel">
          <div class="round-header">
            <div>
              <div class="round-no">ROUND {}</div>
              <div class="winner">{} 获胜</div>
            </div>
            <div class="running-score">{} : {}</div>
          </div>
          <div class="event-feed-label">{} · {}</div>
          {}
          <div class="event-feed">{}</div>
        </div>
    """: """
        <div class="round-panel">
          <div class="round-header">
            <div>
              <div class="round-no">ROUND {}</div>
              <div class="winner">{} won</div>
            </div>
            <div class="running-score">{} : {}</div>
          </div>
          <div class="event-feed-label">{} · {}</div>
          {}
          <div class="event-feed">{}</div>
        </div>
    """,

    # ── Product rail ──────────────────────────────────────────────────
    """
    <div class="product-rail">
      <span><span class="rail-index">CTL</span>&nbsp;&nbsp; 反恐精英战术分析</span>
      <span class="rail-status">本地语料已载入</span>
    </div>
    """: """
    <div class="product-rail">
      <span><span class="rail-index">CTL</span>&nbsp;&nbsp; Counter-Strike tactical analysis</span>
      <span class="rail-status">Local corpus loaded</span>
    </div>
    """,

    # ── Series summary strip ──────────────────────────────────────────
    '<div class="series-summary"><span class="stat"><span class="stat-value">{} 场比赛</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 个回合样本</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 个接触前有效样本</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{}秒取样点</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">已分类</span><span class="stat-label"> 经济范围</span></span></div>':
        '<div class="series-summary"><span class="stat"><span class="stat-value">{} matches</span></span>'
        '<span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} round samples</span>'
        '</span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} valid '
        'pre-contact samples</span></span><span class="stat-divider">|</span><span class="stat">'
        '<span class="stat-value">{} s sample point</span></span><span class="stat-divider">|</span>'
        '<span class="stat"><span class="stat-value">Classified</span><span class="stat-label"> economy scope'
        '</span></span></div>',
    '<div class="series-summary-card"><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">接触前可用样本</span></div><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">覆盖比赛</span></div><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">至少覆盖 3 场比赛</span></div><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">首次交火中位</span></div><div class="ss-note"><span class="ss-top-label">最高频结构：</span>{}</div></div>':
        '<div class="series-summary-card"><div class="ss-item"><span class="ss-value">{}</span>'
        '<span class="ss-label">Valid pre-contact samples</span></div><div class="ss-item">'
        '<span class="ss-value">{}</span><span class="ss-label">Matches covered</span></div>'
        '<div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">Covering at least 3 '
        'matches</span></div><div class="ss-item"><span class="ss-value">{}</span>'
        '<span class="ss-label">Median first contact</span></div><div class="ss-note">'
        '<span class="ss-top-label">Most frequent structure: </span>{}</div></div>',

    # ── Workspace command panel ───────────────────────────────────────
    """
        <div class="workspace-command">
          <div class="workspace-command-copy">
            <div class="workspace-command-title">先发现差异，再回到具体回合验证。</div>
            <div class="workspace-command-summary">
              将同一地图、相同阵营与经济状态下的接触前结构放到同一口径中比较。
              这里不猜战术意图，只把重复格局、样本覆盖和可回放证据组织成一条审计路径。
            </div>
          </div>
          <div class="workspace-command-stats">
            <div class="workspace-command-stat">
              <span class="stat-name">已验证系列</span>
              <span class="stat-number">{}</span>
            </div>
            <div class="workspace-command-stat">
              <span class="stat-name">样本内队伍</span>
              <span class="stat-number">{}</span>
            </div>
            <div class="workspace-command-stat is-live">
              <span class="stat-name">可比较地图</span>
              <span class="stat-number">{}</span>
            </div>
          </div>
        </div>
        """: """
        <div class="workspace-command">
          <div class="workspace-command-copy">
            <div class="workspace-command-title">Find the difference first, then verify it in a round.</div>
            <div class="workspace-command-summary">
              Compare pre-contact structures on one map, one side and one economy state, on one scope.
              No intent guessing: repeated shapes, sample coverage and replayable evidence are arranged
              as a single audit path.
            </div>
          </div>
          <div class="workspace-command-stats">
            <div class="workspace-command-stat">
              <span class="stat-name">Verified series</span>
              <span class="stat-number">{}</span>
            </div>
            <div class="workspace-command-stat">
              <span class="stat-name">Teams in sample</span>
              <span class="stat-number">{}</span>
            </div>
            <div class="workspace-command-stat is-live">
              <span class="stat-name">Comparable maps</span>
              <span class="stat-number">{}</span>
            </div>
          </div>
        </div>
        """,

    # ── Workspace scope label ────────────────────────────────────────
    """
        <div class="workspace-scope-label">
          <div>
            <div class="scope-title">构建比较</div>
            <div class="scope-copy">固定地图与双方阵容期，再选择阵营和经济状态。</div>
          </div>
          <div class="scope-state">已验证本地系列</div>
        </div>
        """: """
        <div class="workspace-scope-label">
          <div>
            <div class="scope-title">Build the comparison</div>
            <div class="scope-copy">Fix the map and both roster periods, then choose a side and an economy state.</div>
          </div>
          <div class="scope-state">Verified local series</div>
        </div>
        """,

    # ── Workspace duel header ────────────────────────────────────────
    """
            <div class="workspace-duel">
              <div class="workspace-duel-team">
                <div class="workspace-duel-side">队伍 A / 本地系列</div>
                <div class="workspace-duel-name">{}</div>
                <div class="workspace-duel-meta">
                  Series 总计 · <strong>{} 场</strong> ·
                  {} 个有效样本 ·
                  {}
                </div>
              </div>
              <div class="workspace-duel-center">
                <div class="workspace-duel-map">{}</div>
                <div class="workspace-duel-context side-{}">
                  {} side · {} · {}s
                </div>
              </div>
              <div class="workspace-duel-team right">
                <div class="workspace-duel-side">队伍 B / 本地系列</div>
                <div class="workspace-duel-name">{}</div>
                <div class="workspace-duel-meta">
                  Series 总计 · <strong>{} 场</strong> ·
                  {} 个有效样本 ·
                  {}
                </div>
              </div>
            </div>
            """: """
            <div class="workspace-duel">
              <div class="workspace-duel-team">
                <div class="workspace-duel-side">Team A / local series</div>
                <div class="workspace-duel-name">{}</div>
                <div class="workspace-duel-meta">
                  Series total · <strong>{} matches</strong> ·
                  {} valid samples ·
                  {}
                </div>
              </div>
              <div class="workspace-duel-center">
                <div class="workspace-duel-map">{}</div>
                <div class="workspace-duel-context side-{}">
                  {} side · {} · {}s
                </div>
              </div>
              <div class="workspace-duel-team right">
                <div class="workspace-duel-side">Team B / local series</div>
                <div class="workspace-duel-name">{}</div>
                <div class="workspace-duel-meta">
                  Series total · <strong>{} matches</strong> ·
                  {} valid samples ·
                  {}
                </div>
              </div>
            </div>
            """,

    # ── Workspace metric grid ────────────────────────────────────────
    '<div class="workspace-metric-grid"><div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">有效样本 / 覆盖比赛</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">有效样本 / 覆盖比赛</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">有效样本内的首次交火中位</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">有效样本内的首次交火中位</div></div></div>':
        '<div class="workspace-metric-grid"><div class="workspace-metric"><div class="workspace-metric-label">'
        '{} · {} samples</div><div class="workspace-metric-value">{} / {}</div>'
        '<div class="workspace-metric-note">valid samples / matches covered</div></div>'
        '<div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div>'
        '<div class="workspace-metric-value">{} / {}</div>'
        '<div class="workspace-metric-note">valid samples / matches covered</div></div>'
        '<div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div>'
        '<div class="workspace-metric-value">{}</div>'
        '<div class="workspace-metric-note">median first contact within valid samples</div></div>'
        '<div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div>'
        '<div class="workspace-metric-value">{}</div>'
        '<div class="workspace-metric-note">median first contact within valid samples</div></div></div>',

    # ── Workspace signal card ────────────────────────────────────────
    """
                    <div class="workspace-signal">
                      <div class="workspace-signal-main">
                        <div class="workspace-signal-kicker">最大描述性差异 · {}</div>
                        <div class="workspace-signal-title">
                          {}
                          <span class="workspace-signal-value">{}</span>
                        </div>
                        <div class="workspace-signal-copy">
                          当前样本中，{} 在这一结构上的占比更高。
                          {} 为 {}，
                          {} 为 {}。
                        </div>
                      </div>
                      <div class="workspace-signal-note">
                        <strong>该结构的证据覆盖</strong>
                        {}：{} 个样本 / {} 场<br>
                        {}：{} 个样本 / {} 场<br>
                        {}
                      </div>
                    </div>
                    """: """
                    <div class="workspace-signal">
                      <div class="workspace-signal-main">
                        <div class="workspace-signal-kicker">Largest descriptive gap · {}</div>
                        <div class="workspace-signal-title">
                          {}
                          <span class="workspace-signal-value">{}</span>
                        </div>
                        <div class="workspace-signal-copy">
                          {} leans on this structure more in the current sample.
                          {} is {},
                          {} is {}.
                        </div>
                      </div>
                      <div class="workspace-signal-note">
                        <strong>Evidence coverage for this structure</strong>
                        {}: {} samples / {} matches<br>
                        {}: {} samples / {} matches<br>
                        {}
                      </div>
                    </div>
                    """,
}
