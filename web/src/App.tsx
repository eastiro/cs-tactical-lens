import { useEffect, useState } from 'react';
import { fetchDust2Summary } from './api_dust2';
import EarlyTellsView from './components/EarlyTellsView';
import EvidenceReplay from './components/EvidenceReplay';
import ExecuteLibrary from './components/ExecuteLibrary';
import type { Dust2Summary, Dust2Tab, Lang, ReplayOpenContext } from './types_dust2';

/** Minimal geometric CS2 tactical lens mark (square reticle + bombsite dot). */
function BrandMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true" className="shrink-0">
      <rect x="2.5" y="2.5" width="19" height="19" rx="4" stroke="#24201b" strokeWidth="1.8" />
      <path d="M12 2.5V7M12 17V21.5M2.5 12H7M17 12H21.5" stroke="#24201b" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="12" cy="12" r="3" fill="#c2631c" />
    </svg>
  );
}

export default function App() {
  const [summary, setSummary] = useState<Dust2Summary | null>(null);
  const [error, setError] = useState('');
  const [tab, setTab] = useState<Dust2Tab>('packages');
  const [lang, setLang] = useState<Lang>('zh');
  const [replayCtx, setReplayCtx] = useState<ReplayOpenContext | null>(null);

  useEffect(() => {
    fetchDust2Summary()
      .then(setSummary)
      .catch((e) => setError(String(e)));
  }, []);

  const navItems: { id: Dust2Tab; zh: string; en: string }[] = [
    { id: 'packages', zh: '爆弹类型', en: 'Execute Types' },
    { id: 'tells', zh: '前兆信号与地图', en: 'Early Tells' },
  ];

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="sticky top-0 z-30 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur-sm">
        <div className="mx-auto flex min-h-14 max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2 sm:flex-nowrap sm:py-0">
          <div className="flex flex-wrap items-center gap-5 sm:gap-7">
            <div className="flex items-center gap-2.5">
              <BrandMark />
              <span className="text-base font-bold tracking-tight text-[var(--text)]">
                {lang === 'zh' ? 'Dust2 爆弹前兆台' : 'Dust2 Execute Tells'}
              </span>
            </div>

            <nav className="flex items-center gap-1">
              {navItems.map(({ id, zh, en }) => {
                const active = !replayCtx && tab === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => {
                      setReplayCtx(null);
                      setTab(id);
                    }}
                    className={`h-9 rounded-md px-3.5 text-sm transition-colors ${
                      active
                        ? 'bg-[var(--accent-soft)] font-semibold text-[var(--accent)]'
                        : 'font-medium text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]'
                    }`}
                  >
                    {lang === 'zh' ? zh : en}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {summary ? (
              <span className="mono hidden text-xs tabular text-[var(--muted)] sm:inline">
                {summary.match_count} {lang === 'zh' ? '场' : 'm'} · {summary.round_count}{' '}
                {lang === 'zh' ? '回合' : 'r'} · {summary.grenade_count.toLocaleString()}{' '}
                {lang === 'zh' ? '道具' : 'util'}
              </span>
            ) : null}
            <div className="flex overflow-hidden rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)]">
              {(['zh', 'en'] as Lang[]).map((code) => (
                <button
                  key={code}
                  type="button"
                  onClick={() => setLang(code)}
                  className={`h-8 px-3 text-xs font-semibold transition-colors ${
                    lang === code
                      ? 'bg-[var(--text)] text-[var(--surface)]'
                      : 'text-[var(--muted)] hover:text-[var(--text)]'
                  }`}
                >
                  {code === 'zh' ? '中文' : 'EN'}
                </button>
              ))}
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1440px] px-4 py-4">
        {error ? (
          <div className="rounded-md border border-[var(--kill)]/40 bg-[#fbeae9] px-4 py-3 text-sm text-[var(--kill)]">
            {error}
          </div>
        ) : !summary ? (
          <div className="py-20 text-center text-sm text-[var(--muted)]">
            {lang === 'zh' ? '正在加载 Dust2 索引…' : 'Loading Dust2 index…'}
          </div>
        ) : replayCtx ? (
          <EvidenceReplay context={replayCtx} lang={lang} onClose={() => setReplayCtx(null)} />
        ) : tab === 'packages' ? (
          <ExecuteLibrary summary={summary} lang={lang} onOpenReplay={setReplayCtx} />
        ) : (
          <EarlyTellsView lang={lang} onOpenReplay={setReplayCtx} />
        )}
      </main>
    </div>
  );
}
