import type { RecordSummary } from "@/lib/records";

/** 記録の「AI解説の要約」と「次の一歩」 */
export default function RecordCard({ record }: { record: RecordSummary }) {
  return (
    <article className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-4">
      <div>
        <p className="text-xs font-bold text-navy/60">知りたかった言葉</p>
        <h2 className="text-xl font-black text-navy">{record.root_word}</h2>
        <p className="mt-1 text-xs text-navy/60">
          ○ わかる {record.known_count} ・ × わからない {record.unknown_count}
        </p>
      </div>
      <div>
        <p className="text-xs font-bold text-leaf">AI解説の要約</p>
        <p className="mt-1 leading-relaxed text-navy/90">{record.summary}</p>
      </div>
      <div className="rounded-xl bg-[#fde7c4] p-3">
        <p className="text-xs font-bold text-amber-700">次の一歩</p>
        <p className="mt-1 font-bold text-navy">{record.next_step}</p>
      </div>
    </article>
  );
}
