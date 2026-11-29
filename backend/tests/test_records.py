import pytest
from fastapi.testclient import TestClient

from app import records
from app.config import settings
from app.main import app
from app.records import InMemoryRepository, MapNode, RecordSummary, get_repository

USER = "user-aaaaaaaa"
OTHER = "user-bbbbbbbb"


def node(id, word, status="none", parent=None, children=(), kind=None, expanded=False, meaning=""):
    return {
        "id": id,
        "word": word,
        "meaning": meaning or f"{word}ができる",
        "kind": kind,
        "parentId": parent,
        "children": list(children),
        "status": status,
        "expanded": expanded,
        "x": 0,
        "y": 0,
    }


# 微分（×）─ 極限（○）・導関数（×）─ 関数（○）
MAP = {
    "n0": node("n0", "微分", "unknown", children=["n1", "n2"], expanded=True, meaning="変化の割合を求めること"),
    "n1": node("n1", "極限", "known", parent="n0", kind="before"),
    "n2": node("n2", "導関数", "unknown", parent="n0", children=["n3"], kind="inside", expanded=True),
    "n3": node("n3", "関数", "known", parent="n2", kind="before"),
}


@pytest.fixture
def repo():
    r = InMemoryRepository()
    app.dependency_overrides[get_repository] = lambda: r
    yield r
    app.dependency_overrides.clear()


@pytest.fixture
def client(repo):
    return TestClient(app)


@pytest.fixture
def fake_ai(monkeypatch):
    prompts: list[str] = []

    def fake(prompt):
        prompts.append(prompt)
        return RecordSummary(summary="微分は変化の割合。極限はわかっている。", next_step="導関数から勉強しよう")

    monkeypatch.setattr(settings, "gemini_api_key", "dummy")
    monkeypatch.setattr(records, "_generate", fake)
    return prompts


def as_nodes(m):
    return {k: MapNode(**v) for k, v in m.items()}


def test_next_to_study_picks_unknown_with_known_prerequisites():
    # 導関数は先の「関数」が○なので始められる。微分は導関数が×なのでまだ
    assert [n.word for n in records.next_to_study(as_nodes(MAP))] == ["導関数"]


def test_prompt_contains_map_state():
    nodes = as_nodes(MAP)
    prompt = records.build_prompt(nodes["n0"], nodes)
    assert "微分：変化の割合を求めること" in prompt
    assert "- 極限：極限ができる" in prompt
    assert "今すぐ勉強を始められる見出し" in prompt
    assert "- 導関数：導関数ができる" in prompt


def test_create_record_saves_summary_next_step_and_map(client, repo, fake_ai):
    res = client.post("/api/records", json={"user_id": USER, "nodes": MAP})
    assert res.status_code == 200
    body = res.json()
    assert body["root_word"] == "微分"
    assert body["summary"] == "微分は変化の割合。極限はわかっている。"
    assert body["next_step"] == "導関数から勉強しよう"
    assert (body["known_count"], body["unknown_count"]) == (2, 1)
    assert body["map"]["root_id"] == "n0"
    assert body["map"]["nodes"]["n2"]["children"] == ["n3"]
    assert len(fake_ai) == 1


def test_create_record_falls_back_when_ai_fails(client, monkeypatch):
    def boom(prompt):
        raise RuntimeError("busy")

    monkeypatch.setattr(settings, "gemini_api_key", "dummy")
    monkeypatch.setattr(records, "_generate", boom)
    body = client.post("/api/records", json={"user_id": USER, "nodes": MAP}).json()
    assert "微分" in body["summary"]
    assert body["next_step"] == "まず「導関数」から勉強を始めましょう。"


def test_fallback_when_root_is_known():
    m = {**MAP, "n0": {**MAP["n0"], "status": "known"}}
    nodes = as_nodes(m)
    assert "使って" in records.fallback_summary(nodes["n0"], nodes).next_step


def test_list_and_get_are_per_user(client, fake_ai):
    rid = client.post("/api/records", json={"user_id": USER, "nodes": MAP}).json()["id"]
    client.post("/api/records", json={"user_id": OTHER, "nodes": MAP})

    mine = client.get("/api/records", params={"user_id": USER}).json()
    assert len(mine) == 1
    assert "map" not in mine[0]
    assert client.get(f"/api/records/{rid}", params={"user_id": USER}).json()["map"]["nodes"]["n1"]["word"] == "極限"
    # 他人の記録は見られない
    assert client.get(f"/api/records/{rid}", params={"user_id": OTHER}).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"user_id": "x", "nodes": MAP},  # 端末IDの形が違う
        {"user_id": USER, "root_id": "n9", "nodes": MAP},  # 知りたい言葉がない
        {"user_id": USER, "nodes": {"n0": MAP["n1"]}},  # キーとIDが食い違う
    ],
)
def test_invalid_requests_rejected(client, fake_ai, payload):
    assert client.post("/api/records", json=payload).status_code == 422


def test_supabase_repository_calls_table_url():
    """Supabase へのURLが …/rest/v1/mindmap_records（末尾 / なし）になる。"""
    import httpx

    from app.records import SupabaseRepository

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        if request.method == "POST":
            return httpx.Response(201, json=[{"id": "x"}])
        return httpx.Response(200, json=[])

    repo = SupabaseRepository("https://example.supabase.co", "key")
    repo.client = httpx.Client(base_url=repo.client.base_url, transport=httpx.MockTransport(handler))
    repo.create({"user_id": USER})
    repo.list(USER, 10)
    assert seen == ["POST /rest/v1/mindmap_records", "GET /rest/v1/mindmap_records"]
