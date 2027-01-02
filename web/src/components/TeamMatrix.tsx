import { useEffect, useState } from 'react';
import { fetchMatrix } from '../api';
import { UI_TEXT } from '../i18n';
import type { Lang, MatrixResponse } from '../types';

interface Props {
  lang: Lang;
  onSelectCell: (team: string, mapId: string) => void;
}

export default function TeamMatrix({ lang, onSelectCell }: Props) {
  const t = UI_TEXT[lang];
  const [data, setData] = useState<MatrixResponse | null>(null);

  useEffect(() => {
    fetchMatrix().then(setData).catch(() => setData(null));
  }, []);

  if (!data) {
    return <div className="py-12 text-center text-sm text-[var(--muted)]">{t.loading}</div>;
  }

  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
      <div className="mb-4">
        <h2 className="text-base font-semibold text-[var(--text)]">{t.matrixTitle}</h2>
        <p className="mt-1 text-sm text-[var(--muted)]">{t.matrixSub}</p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-[var(--border-strong)] bg-[var(--surface-2)] text-[var(--muted)]">
              <th className="px-3 py-2.5 text-left font-semibold">{t.teamCol}</th>
              {data.maps.map((m) => (
                <th key={m.id} className="px-2 py-2.5 text-center font-semibold">
                  {m.label}
                </th>
              ))}
              <th className="px-3 py-2.5 text-right font-semibold">{t.totalCol}</th>
            </tr>
          </thead>
          <tbody>
            {data.teams.map((row) => (
              <tr key={row.team} className="border-b border-[var(--border)]/70 hover:bg-[var(--surface-2)]/60">
                <td className="whitespace-nowrap px-3 py-2 font-semibold text-[var(--text)]">{row.team}</td>
                {data.maps.map((m) => {
                  const cell = row.maps[m.id];
                  if (!cell) {
                    return (
                      <td key={m.id} className="px-2 py-2 text-center text-[var(--dim)]">
                        —
                      </td>
                    );
                  }
                  const alpha = cell.matches >= 5 ? 0.28 : cell.matches >= 3 ? 0.17 : 0.08;
                  return (
                    <td key={m.id} className="px-1.5 py-1.5 text-center">
                      <button
                        type="button"
                        onClick={() => onSelectCell(row.team, m.id)}
                        style={{ background: `rgba(44, 110, 88, ${alpha})` }}
                        className="mono w-full rounded-md border border-[var(--border)] px-2 py-1.5 text-xs tabular text-[var(--text)] hover:border-[var(--accent)]"
                        title={`${row.team} · ${m.label} · ${cell.matches}m / ${cell.samples} rds`}
                      >
                        {cell.matches}
                        <span className="ml-0.5 text-[11px] text-[var(--muted)]">/{cell.samples}</span>
                      </button>
                    </td>
                  );
                })}
                <td className="mono whitespace-nowrap px-3 py-2 text-right text-xs tabular text-[var(--muted)]">
                  <strong className="text-[var(--text)]">{row.total_matches}</strong>
                  <span className="ml-1">({row.total_samples})</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
