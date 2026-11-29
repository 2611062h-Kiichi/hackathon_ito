"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, type ReactNode } from "react";

// ことばマップ（言葉が糸でつながった形）
function MapIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <circle cx="12" cy="12" r="3" />
      <circle cx="4.5" cy="6" r="2" />
      <circle cx="19.5" cy="6" r="2" />
      <circle cx="6" cy="19.5" r="2" />
      <path d="M9.6 10.2 6.2 7.3M14.4 10.2l3.4-2.9M10 14.3l-2.7 3.6" />
    </svg>
  );
}

// 記録（毛糸玉）
function YarnIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden>
      <circle cx="11" cy="12" r="7" />
      <path d="M5.5 9.5c3-1.5 7-1 10.5 1.5" />
      <path d="M5 13.5c3.5-1.5 8-1 11.5 2" />
      <path d="M9 5.5c-1.5 3-1.5 9 0.5 13" />
      <path d="M17.5 15.5c1.5 1 2.5 2.5 2.5 4" />
    </svg>
  );
}

// 下部ナビの項目。機能を増やすときはここに追加する
const NAV_ITEMS: { href: string; label: string; icon: ReactNode; match: (p: string) => boolean }[] = [
  { href: "/", label: "ことばマップ", icon: <MapIcon />, match: (p) => p === "/" },
  { href: "/records", label: "記録", icon: <YarnIcon />, match: (p) => p.startsWith("/records") },
];

function NavBar({ pathname }: { pathname: string | null }) {
  return (
    // 高さは h-16（4rem）。全画面のマップは、この高さの分だけ下をあけている（page.tsx）
    <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-zinc-200 bg-paper/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
      <ul className="mx-auto flex h-16 max-w-2xl">
        {NAV_ITEMS.map((item) => {
          const active = pathname !== null && item.match(pathname);
          return (
            <li key={item.href} className="flex-1">
              <Link
                href={item.href}
                className={`flex h-full flex-col items-center justify-center gap-0.5 text-xs font-bold transition ${
                  active ? "text-leaf" : "text-navy/40 hover:text-navy/70"
                }`}
                aria-current={active ? "page" : undefined}
              >
                {item.icon}
                {item.label}
                <span className={`h-1 w-6 rounded-full ${active ? "bg-sun" : "bg-transparent"}`} aria-hidden />
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function ActiveNavBar() {
  return <NavBar pathname={usePathname()} />;
}

export default function BottomNav() {
  // URL は実行時にしかわからないため、事前レンダリング時は選択状態なしで表示する（Next.js 16）
  return (
    <Suspense fallback={<NavBar pathname={null} />}>
      <ActiveNavBar />
    </Suspense>
  );
}
