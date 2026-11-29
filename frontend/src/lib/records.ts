// 記録：ことばマップを終えたときの「AI解説の要約・次の一歩・マップの図」を保存して見返す
import type { MapNode } from "./mindmap";
import { getUserId } from "./userId";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type RecordSummary = {
  id: string;
  root_word: string;
  summary: string;
  next_step: string;
  known_count: number;
  unknown_count: number;
  created_at: string;
};

export type RecordDetail = RecordSummary & {
  map: { root_id: string; nodes: Record<string, MapNode> };
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    const detail = typeof data?.detail === "string" ? data.detail : null;
    throw new Error(detail ?? `APIエラー (${res.status})`);
  }
  return res.json();
}

export const createRecord = (rootId: string, nodes: Record<string, MapNode>) =>
  request<RecordDetail>("/api/records", {
    method: "POST",
    body: JSON.stringify({ user_id: getUserId(), root_id: rootId, nodes }),
  });

export const listRecords = () =>
  request<RecordSummary[]>(`/api/records?${new URLSearchParams({ user_id: getUserId() })}`);

export const getRecord = (id: string) =>
  request<RecordDetail>(
    `/api/records/${encodeURIComponent(id)}?${new URLSearchParams({ user_id: getUserId() })}`,
  );

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("ja-JP", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
