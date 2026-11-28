"""記録：ことばマップを終えたときに、AI解説の要約・次の一歩・マップの図を保存して、あとで見返せるようにする。

- 要約と次の一歩は、マップにある見出し（AIが作った一言説明・「〜できる」）と ○× の結果から Gemini がまとめる
- マップの図は、言葉・位置・○×・つながりをそのまま保存し、記録ページで同じ図を描き直す
- 保存先は Supabase（未設定ならメモリ。再起動で消える）
"""

import copy
import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Literal, Protocol

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from google.genai import errors, types
from pydantic import BaseModel, Field

from . import gemini, mindmap
from .config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/records", tags=["records"])

USER_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"
MAX_NODES = 300
# 一覧に返す列（マップの図は重いので含めない）
LIST_COLUMNS = ["id", "root_word", "summary", "next_step", "known_count", "unknown_count", "created_at"]


# ---- 画面から受け取るマップ（frontend/src/lib/mindmap.ts の MapNode と同じ形） ----


class MapNode(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    word: str = Field(min_length=1, max_length=50)
    meaning: str = Field(default="", max_length=200)
    kind: Literal["before", "inside"] | None = None
    # 画面側（MapNode）の名前に合わせてキャメルケースにしている
    parentId: str | None = Field(default=None, max_length=20)
    children: list[str] = Field(default_factory=list, max_length=MAX_NODES)
    status: Literal["none", "known", "unknown"]
    expanded: bool = False
    x: float
    y: float


class CreateRecordRequest(BaseModel):
    user_id: str = Field(pattern=USER_ID_PATTERN, description="端末ID")
    root_id: str = Field(default="n0", max_length=20)
    nodes: dict[str, MapNode]


# ---- AI に返させる形 ----


class RecordSummary(BaseModel):
    summary: str = Field(description="AI解説の要約。2〜3文、150文字以内")
    next_step: str = Field(description="次の一歩。具体的な行動を1文、60文字以内")


# ---- マップの読み取り ----


def _depth(nodes: dict[str, MapNode], node: MapNode) -> int:
    depth, cur = 0, node.parentId
    while cur and cur in nodes and depth <= MAX_NODES:
        depth, cur = depth + 1, nodes[cur].parentId
    return depth


def next_to_study(nodes: dict[str, MapNode]) -> list[MapNode]:
    """× の見出しのうち、その先に学ぶ見出しがすべて ○ のもの（画面の「次に勉強すること」と同じ考え方）。"""
    ready = [
        n
        for n in nodes.values()
        if n.status == "unknown" and n.expanded and all(c in nodes and nodes[c].status == "known" for c in n.children)
    ]
    return sorted(ready, key=lambda n: -_depth(nodes, n))


def _lines(nodes: list[MapNode]) -> str:
    return "\n".join(f"- {n.word}：{n.meaning or '（説明なし）'}" for n in nodes) or "（なし）"


def build_prompt(root: MapNode, nodes: dict[str, MapNode]) -> str:
    others = [n for n in nodes.values() if n.id != root.id]
    by_status = {s: [n for n in others if n.status == s] for s in ("known", "unknown", "none")}
    root_state = {"known": "わかるようになった", "unknown": "まだわからない", "none": "まだわからない"}[root.status]
    return f"""あなたは、勉強をする人の学習記録をまとめる先生です。
相手は「{root.word}」を知りたくて、ことばマップで教科書の目次の見出しをたどり、見出しごとに「わかる（○）／わからない（×）」を答えました。
各見出しの説明は、AIが示した「その見出しがわかるとは何ができることか」です。

# 知りたい言葉
{root.word}：{root.meaning or "（説明なし）"}（今の状態：{root_state}）

# わかる（○）と答えた見出し
{_lines(by_status["known"])}

# わからない（×）と答えた見出し
{_lines(by_status["unknown"])}

# まだ答えていない見出し
{_lines(by_status["none"])}

# 今すぐ勉強を始められる見出し（その前提がすべてわかっている × の見出し）
{_lines(next_to_study(nodes))}

# まとめ方
- summary：上の説明をもとに、「{root.word}」とは何か、理解するのに必要な前提と中身、相手がどこまでわかっていてどこでつまずいているかを2〜3文でまとめる。150文字以内
- next_step：相手が次にとる具体的な一歩を1文で。今すぐ勉強を始められる見出しがあれば、その見出しを使う。知りたい言葉がわかるようになっていれば、それを使ってできることにつなげる。60文字以内
- 相手に語りかける、やさしい言葉で書く
"""


def fallback_summary(root: MapNode, nodes: dict[str, MapNode]) -> RecordSummary:
    """AIが使えないときに、マップから機械的に作る要約と次の一歩。"""
    others = [n for n in nodes.values() if n.id != root.id]
    known = [n.word for n in others if n.status == "known"]
    unknown = [n.word for n in others if n.status == "unknown"]
    parts = [f"「{root.word}」は{root.meaning}。" if root.meaning else f"「{root.word}」について調べました。"]
    if known:
        parts.append(f"{'・'.join(known[:3])}などはわかっています。")
    if unknown:
        parts.append(f"{'・'.join(unknown[:3])}でつまずいています。")
    ready = next_to_study(nodes)
    if root.status == "known":
        step = f"わかった「{root.word}」を使って、例題や小さなコードで試してみましょう。"
    elif ready:
        step = f"まず「{ready[0].word}」から勉強を始めましょう。"
    else:
        step = "まだ ○× を付けていない見出しを確かめて、つまずいている所を見つけましょう。"
    return RecordSummary(summary="".join(parts), next_step=step)


def _generate(prompt: str) -> RecordSummary:
    """ことばマップと同じ速いモデルを順に試す。"""
    last_error: Exception | None = None
    for model, thinking in mindmap.MODELS:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RecordSummary,
            thinking_config=types.ThinkingConfig(thinking_level=thinking) if thinking else None,
            http_options=types.HttpOptions(timeout=mindmap.TIMEOUT_MS),
        )
        try:
            response = gemini.get_client().models.generate_content(model=model, contents=prompt, config=config)
        except errors.APIError as e:
            if e.code not in gemini.RETRYABLE_CODES:
                raise
            logger.warning("記録の要約: %s が使えないため次のモデルを試します: %s %s", model, e.code, e.status)
            last_error = e
            continue
        except httpx.TimeoutException as e:
            logger.warning("記録の要約: %s が時間切れのため次のモデルを試します", model)
            last_error = e
            continue
        if isinstance(response.parsed, RecordSummary):
            return response.parsed
        return RecordSummary.model_validate_json(response.text or "")
    raise gemini.GeminiUnavailableError("AIが混み合っています。") from last_error


def summarize(root: MapNode, nodes: dict[str, MapNode]) -> RecordSummary:
    """AIでまとめる。キー未設定・失敗のときは、マップから機械的に作る（記録は必ず残す）。"""
    if not settings.gemini_api_key:
        return fallback_summary(root, nodes)
    try:
        result = _generate(build_prompt(root, nodes))
    except Exception:
        logger.exception("記録の要約に失敗しました（マップから作った要約で保存します）")
        return fallback_summary(root, nodes)
    return RecordSummary(summary=result.summary.strip()[:300], next_step=result.next_step.strip()[:150])


# ---- 保存先 ----


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


class Repository(Protocol):
    def create(self, row: dict) -> dict: ...
    def list(self, user_id: str, limit: int) -> list[dict]: ...
    def get(self, record_id: str) -> dict | None: ...


class SupabaseRepository:
    """Supabase の Data API（PostgREST）を httpx で直接呼ぶ。"""

    # 先頭の / なしで書く（base_url に続けてつなぐため。末尾に / が付くと 404 になる）
    TABLE = "mindmap_records"

    def __init__(self, url: str, key: str):
        self.client = httpx.Client(
            base_url=f"{url}/rest/v1",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=15,
        )

    def create(self, row: dict) -> dict:
        res = self.client.post(self.TABLE, json=row, headers={"Prefer": "return=representation"})
        res.raise_for_status()
        return res.json()[0]

    def list(self, user_id: str, limit: int) -> list[dict]:
        params = {
            "select": ",".join(LIST_COLUMNS),
            "user_id": f"eq.{user_id}",
            "order": "created_at.desc",
            "limit": limit,
        }
        res = self.client.get(self.TABLE, params=params)
        res.raise_for_status()
        return res.json()

    def get(self, record_id: str) -> dict | None:
        if not _is_uuid(record_id):
            return None
        res = self.client.get(self.TABLE, params={"select": "*", "id": f"eq.{record_id}", "limit": 1})
        res.raise_for_status()
        rows = res.json()
        return rows[0] if rows else None


class InMemoryRepository:
    def __init__(self) -> None:
        self._rows: dict[str, dict] = {}

    def create(self, row: dict) -> dict:
        saved = {"id": str(uuid.uuid4()), "created_at": datetime.now(UTC).isoformat(), **copy.deepcopy(row)}
        self._rows[saved["id"]] = saved
        return copy.deepcopy(saved)

    def list(self, user_id: str, limit: int) -> list[dict]:
        rows = sorted((r for r in self._rows.values() if r["user_id"] == user_id), key=lambda r: r["created_at"])
        return [{c: r[c] for c in LIST_COLUMNS} for r in reversed(rows)][:limit]

    def get(self, record_id: str) -> dict | None:
        row = self._rows.get(record_id)
        return copy.deepcopy(row) if row else None


@lru_cache
def get_repository() -> Repository:
    if settings.supabase_url and settings.supabase_key:
        return SupabaseRepository(settings.supabase_url, settings.supabase_key)
    logger.warning("SUPABASE_URL / SUPABASE_KEY が未設定のため、記録はメモリに保存します（再起動で消えます）")
    return InMemoryRepository()


Repo = Annotated[Repository, Depends(get_repository)]
UserIdQuery = Annotated[str, Query(pattern=USER_ID_PATTERN)]


# ---- API ----


@router.post("")
def create_record(req: CreateRecordRequest, repo: Repo) -> dict:
    """マップを受け取り、AI解説の要約と次の一歩を作って、マップの図と一緒に保存する。"""
    nodes = req.nodes
    if len(nodes) > MAX_NODES:
        raise HTTPException(status_code=422, detail=f"マップの言葉は{MAX_NODES}個までです")
    root = nodes.get(req.root_id)
    if root is None:
        raise HTTPException(status_code=422, detail="知りたい言葉がマップにありません")
    if any(k != n.id for k, n in nodes.items()):
        raise HTTPException(status_code=422, detail="マップの形が正しくありません")

    result = summarize(root, nodes)
    others = [n for n in nodes.values() if n.id != root.id]
    row = {
        "user_id": req.user_id,
        "root_word": root.word,
        "summary": result.summary,
        "next_step": result.next_step,
        "known_count": sum(n.status == "known" for n in others),
        "unknown_count": sum(n.status == "unknown" for n in others),
        "map": {"root_id": root.id, "nodes": {k: n.model_dump() for k, n in nodes.items()}},
    }
    try:
        return repo.create(row)
    except httpx.HTTPError as e:
        logger.exception("記録の保存に失敗しました")
        raise HTTPException(status_code=502, detail="記録を保存できませんでした。もう一度お試しください。") from e


@router.get("")
def list_records(repo: Repo, user_id: UserIdQuery, limit: Annotated[int, Query(ge=1, le=100)] = 50) -> list[dict]:
    """自分の記録の一覧（新しい順、マップの図は含まない）。"""
    return repo.list(user_id, limit)


@router.get("/{record_id}")
def get_record(record_id: str, repo: Repo, user_id: UserIdQuery) -> dict:
    """記録1件（マップの図を含む）。他人の記録は「存在しない」として扱う。"""
    row = repo.get(record_id)
    if row is None or row["user_id"] != user_id:
        raise HTTPException(status_code=404, detail="記録が見つかりません")
    return row
