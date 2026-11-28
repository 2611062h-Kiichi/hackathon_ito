"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { formatDate, listRecords, type RecordSummary } from "@/lib/records";

export default function RecordsPage() {
  const [records, setRecords] = useState<RecordSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listRecords()
      .then(setRecords)
      .catch((e) => setError(e instanceof Error ? e.message : "読み込みに失敗しました"));
  }, []);

  return (
    <main className="mx-auto w-full max-w-2xl px-4 pt-10 pb-12">
      <nav className="mb-2">
        <Link href="/" className="text-sm text-navy/70 underline">
          ← ことばマップへ
        </Link>
      </nav>
      <h1 className="text-3xl font-black text-navy">記録</h1>
      <p className="mt-1 mb-6 text-sm text-navy/70">これまでにたどった、ことばマップの記録です。</p>

      {error && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {!records && !error && <p className="text-center text-navy/60">読み込み中…</p>}

      {records && records.length === 0 && (
        <div className="space-y-4 rounded-2xl border border-zinc-200 p-6 text-center">
          <p className="text-navy/70">まだ記録がありません。</p>
          <Link href="/" className="inline-block rounded-lg bg-leaf px-4 py-2 font-bold text-white">
            ことばマップをはじめる
          </Link>
        </div>
      )}

      {records && records.length > 0 && (
        <ul className="space-y-3">
          {records.map((r) => (
            <li key={r.id}>
              <Link
                href={`/records/${r.id}`}
                className="block rounded-2xl border border-zinc-200 p-4 transition hover:border-leaf"
              >
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-lg font-black text-navy">{r.root_word}</p>
                  <p className="shrink-0 text-xs text-navy/50">{formatDate(r.created_at)}</p>
                </div>
                <p className="mt-1 line-clamp-2 text-sm text-navy/80">{r.summary}</p>
                <p className="mt-2 line-clamp-1 text-sm font-bold text-amber-700">次の一歩：{r.next_step}</p>
                <p className="mt-1 text-xs text-navy/50">
                  ○ {r.known_count} ・ × {r.unknown_count}
                </p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
