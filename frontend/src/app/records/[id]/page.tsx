"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import MindMap from "@/components/MindMap";
import RecordCard from "@/components/RecordCard";
import { formatDate, getRecord, type RecordDetail } from "@/lib/records";

const NO_IDS = new Set<string>();

function RecordView() {
  const { id } = useParams<{ id: string }>();
  const [record, setRecord] = useState<RecordDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    getRecord(id)
      .then(setRecord)
      .catch((e) => setError(e instanceof Error ? e.message : "読み込みに失敗しました"));
  }, [id]);

  return (
    <main className="mx-auto w-full max-w-2xl space-y-6 px-4 pt-10 pb-28">
      <nav>
        <Link href="/records" className="text-sm text-navy/70 underline">
          ← 記録一覧へ
        </Link>
      </nav>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {!record && !error && <p className="text-center text-navy/60">読み込み中…</p>}

      {record && (
        <>
          <p className="text-xs text-navy/60">{formatDate(record.created_at)}</p>
          <RecordCard record={record} />

          <section className="space-y-2">
            <h2 className="font-bold text-navy">このときのマップ</h2>
            <p className="text-xs text-navy/60">言葉を押すと、そのときの説明と答えが見られます。</p>
            {/* マップは親の大きさいっぱいに広がるので、高さを決めた枠に入れる */}
            <div className="h-[60vh] min-h-[420px] overflow-hidden rounded-2xl border border-zinc-200 bg-transparent">
              <MindMap
                nodes={record.map.nodes}
                rootId={record.map.root_id}
                selectedId={selectedId}
                loadingIds={NO_IDS}
                nextIds={NO_IDS}
                focusId={record.map.root_id}
                onSelect={setSelectedId}
              />
            </div>
          </section>
        </>
      )}
    </main>
  );
}

export default function RecordPage() {
  // useParams は実行時にしか値がないため Suspense で包む（Next.js 16）
  return (
    <Suspense fallback={<p className="pt-10 text-center text-navy/60">読み込み中…</p>}>
      <RecordView />
    </Suspense>
  );
}
