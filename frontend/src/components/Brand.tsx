import Image from "next/image";

/** ロゴとアプリ名（main のアンケート版と同じ見せ方） */
export default function Brand() {
  return (
    <div className="flex flex-col items-center">
      <div className="flex items-center gap-2">
        <Image src="/brand/icon.png" alt="" width={44} height={44} priority />
        <span className="text-3xl font-black tracking-wider text-navy">ITOGUCHI</span>
      </div>
      <span className="mt-1 text-sm tracking-[0.4em] text-navy/60">イトグチ</span>
    </div>
  );
}
