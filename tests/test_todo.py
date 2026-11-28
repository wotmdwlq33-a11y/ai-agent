import json
from datetime import date, datetime

import pytest

from jev import local_skills
from jev.router import route
from jev.skills import todo
from jev.storage import StorageError

NOW = datetime(2026, 11, 5, 10, 0, tzinfo=todo.TIMEZONE)


# ---- 저장소 ----


def test_missing_file_is_empty(tmp_path):
    assert todo.list_todos(tmp_path / "nope") == []
    assert todo.list_todos(tmp_path / "nope", include_done=True) == []


def test_add_and_list(tmp_path):
    data_dir = tmp_path / "new" / "dir"
    first = todo.add(data_dir, "  보고서 쓰기 ", now=NOW)
    second = todo.add(data_dir, "장보기", now=NOW, due=date(2026, 11, 7))
    assert (first.id, first.text, first.done, first.due) == (1, "보고서 쓰기", False, None)
    assert first.created_at == "2026-11-05T10:00:00+09:00"
    assert (second.id, second.due, second.due_date) == (2, "2026-11-07", date(2026, 11, 7))
    assert todo.list_todos(data_dir) == [first, second]
    assert sorted(p.name for p in data_dir.iterdir()) == ["todos.json", "todos.json.lock"]


def test_file_format_has_meta_and_utf8(tmp_path):
    todo.add(tmp_path, "한글 할 일", now=NOW)
    data = json.loads((tmp_path / "todos.json").read_text(encoding="utf-8"))
    assert data[0] == {"_meta": {"next_id": 2}}
    assert data[1]["text"] == "한글 할 일"


def test_complete(tmp_path):
    todo.add(tmp_path, "a", now=NOW)
    todo.add(tmp_path, "b", now=NOW)
    later = datetime(2026, 11, 6, 9, 30, tzinfo=todo.TIMEZONE)
    done = todo.complete(tmp_path, 1, now=later)
    assert done is not None
    assert (done.done, done.done_at) == (True, "2026-11-06T09:30:00+09:00")
    assert [t.text for t in todo.list_todos(tmp_path)] == ["b"]
    assert [t.text for t in todo.list_todos(tmp_path, include_done=True)] == ["a", "b"]
    with pytest.raises(todo.TodoError, match="이미 완료"):
        todo.complete(tmp_path, 1)
    assert todo.complete(tmp_path, 99) is None


def test_delete_and_ids_not_reused(tmp_path):
    todo.add(tmp_path, "a", now=NOW)
    todo.add(tmp_path, "b", now=NOW)
    removed = todo.delete(tmp_path, 2)
    assert removed is not None and removed.text == "b"
    assert todo.delete(tmp_path, 2) is None
    assert todo.add(tmp_path, "c", now=NOW).id == 3


def test_done_todo_can_be_deleted(tmp_path):
    todo.add(tmp_path, "a", now=NOW)
    todo.complete(tmp_path, 1, now=NOW)
    assert todo.delete(tmp_path, 1) is not None
    assert todo.list_todos(tmp_path, include_done=True) == []


def test_empty_rejected(tmp_path):
    with pytest.raises(todo.TodoError, match="비어"):
        todo.add(tmp_path, "   ")


def test_too_long_rejected(tmp_path):
    todo.add(tmp_path, "가" * todo.MAX_TODO_LENGTH, now=NOW)
    with pytest.raises(todo.TodoError, match="너무 길어요"):
        todo.add(tmp_path, "가" * (todo.MAX_TODO_LENGTH + 1))


def test_max_count_includes_done(tmp_path, monkeypatch):
    monkeypatch.setattr(todo, "MAX_TODOS", 2)
    todo.add(tmp_path, "a", now=NOW)
    todo.add(tmp_path, "b", now=NOW)
    todo.complete(tmp_path, 1, now=NOW)
    with pytest.raises(todo.TodoError, match="최대 2개"):
        todo.add(tmp_path, "c", now=NOW)


def test_corrupt_file_raises_and_is_preserved(tmp_path):
    path = tmp_path / "todos.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(StorageError, match="손상"):
        todo.list_todos(tmp_path)
    for action in (
        lambda: todo.add(tmp_path, "x", now=NOW),
        lambda: todo.complete(tmp_path, 1),
        lambda: todo.delete(tmp_path, 1),
    ):
        with pytest.raises(StorageError):
            action()
    assert path.read_text(encoding="utf-8") == "{not json"


@pytest.mark.parametrize(
    "record",
    [
        {"id": "1", "text": "a", "created_at": "x"},
        {"id": True, "text": "a", "created_at": "x"},
        {"id": 1, "text": 3, "created_at": "x"},
        {"id": 1, "text": "a"},
        {"id": 1, "text": "a", "created_at": "x", "done": "yes"},
        {"id": 1, "text": "a", "created_at": "x", "done_at": 5},
        {"id": 1, "text": "a", "created_at": "x", "due": "내일"},
        {"id": 1, "text": "a", "created_at": "x", "due": 20261201},
    ],
)
def test_wrong_record_raises(tmp_path, record):
    (tmp_path / "todos.json").write_text(json.dumps([record]), encoding="utf-8")
    with pytest.raises(StorageError, match="잘못된 할 일"):
        todo.list_todos(tmp_path)


def test_missing_optional_fields_default(tmp_path):
    (tmp_path / "todos.json").write_text(
        '[{"id": 4, "text": "옛 할 일", "created_at": "2026-01-01T00:00:00+09:00"}]',
        encoding="utf-8",
    )
    [t] = todo.list_todos(tmp_path)
    assert (t.done, t.done_at, t.due) == (False, None, None)
    assert todo.add(tmp_path, "새 할 일", now=NOW).id == 5


def test_bad_meta_is_ignored(tmp_path):
    (tmp_path / "todos.json").write_text('[{"_meta": {"next_id": "x"}}]', encoding="utf-8")
    assert todo.add(tmp_path, "a", now=NOW).id == 1


# ---- 로컬 기능 (라우터 → local_skills.run) ----


def say(text, data_dir, current=NOW):
    r = route(text)
    assert (r.target, r.skill is not None) == ("local", True), text
    return local_skills.run(r.skill, current, text=text, args=r.args, data_dir=data_dir)


def test_todo_flow(tmp_path):
    assert say("할 일 목록", tmp_path) == "남은 할 일이 없어요."
    assert say("할 일 전체", tmp_path).startswith("저장된 할 일이 없어요")
    assert say("할 일: 보고서 쓰기", tmp_path) == "할 일에 넣었어요 (#1): 보고서 쓰기"
    assert say("할 일 추가 장보기", tmp_path) == "할 일에 넣었어요 (#2): 장보기"
    assert say("투두 목록", tmp_path) == "남은 할 일이 2개 있어요:\n#1 보고서 쓰기\n#2 장보기"
    assert say("할 일 완료 1", tmp_path) == "#1 할 일을 완료했어요: 보고서 쓰기"
    assert say("할 일 완료 1", tmp_path) == "#1 할 일은 이미 완료했어요: 보고서 쓰기"
    assert say("할 일 목록", tmp_path) == "남은 할 일이 1개 있어요:\n#2 장보기"
    assert say("할 일 전체 보여줘", tmp_path) == (
        "할 일이 2개 있어요:\n#1 보고서 쓰기 [완료]\n#2 장보기"
    )
    assert say("2번 할 일 지워줘", tmp_path) == "#2 할 일을 지웠어요: 장보기"
    assert say("할 일 삭제 2", tmp_path).startswith("#2 할 일은 없어요")
    assert say("할 일 완료 9", tmp_path).startswith("#9 할 일은 없어요")


def test_todo_add_without_text_asks(tmp_path):
    assert say("할 일 추가", tmp_path).startswith("무엇을 할 일에 넣을까요?")
    assert say("할 일:", tmp_path).startswith("무엇을 할 일에 넣을까요?")
    assert not (tmp_path / "todos.json").exists()


def test_todo_add_with_due_date(tmp_path):
    assert say("할 일: 11월 7일까지 보고서 쓰기", tmp_path) == (
        "할 일에 넣었어요 (#1): 보고서 쓰기 (마감 2026년 11월 7일(토))"
    )
    say("할 일: 2026-11-05까지 세금 내기", tmp_path)
    say("할 일: 2026-11-01까지 지난 일", tmp_path)
    listing = say("할 일 목록", tmp_path)
    assert "#1 보고서 쓰기 (마감 11월 7일, D-2)" in listing
    assert "#2 세금 내기 (마감 11월 5일, 오늘)" in listing
    assert "#3 지난 일 (마감 11월 1일, 4일 지남)" in listing


def test_todo_list_shows_year_when_different(tmp_path):
    say("할 일: 2027-01-01까지 신년 계획", tmp_path)
    say("할 일: 2026-12-01까지 보고서", tmp_path)
    listing = say("할 일 목록", tmp_path)
    assert "#1 신년 계획 (마감 2027년 1월 1일, D-57)" in listing
    assert "#2 보고서 (마감 12월 1일, D-26)" in listing


def test_todo_add_past_month_day_rolls_to_next_year(tmp_path):
    # 연도 없이 쓴 날짜가 이미 지났으면 내년으로 본다(D-day와 같은 규칙).
    assert say("할 일: 11월 1일까지 계획 세우기", tmp_path) == (
        "할 일에 넣었어요 (#1): 계획 세우기 (마감 2027년 11월 1일(월))"
    )
    assert "(마감 2027년 11월 1일, D-361)" in say("할 일 목록", tmp_path)


def test_todo_add_due_without_space(tmp_path):
    assert say("할 일: 12월1일까지보고서", tmp_path) == (
        "할 일에 넣었어요 (#1): 보고서 (마감 2026년 12월 1일(화))"
    )
    assert say("할 일: 2026-12-02까지세금 내기", tmp_path) == (
        "할 일에 넣었어요 (#2): 세금 내기 (마감 2026년 12월 2일(수))"
    )


@pytest.mark.parametrize(
    "text", ["할 일: 12월 1일까지", "할 일: 12월 1일까지  ", "할 일: 2026-12-01까지"]
)
def test_todo_add_due_without_text_asks(tmp_path, text):
    assert say(text, tmp_path).startswith("무엇을 할 일에 넣을까요?")
    assert not (tmp_path / "todos.json").exists()


def test_todo_add_plain_text_with_kkaji(tmp_path):
    assert say("할 일: 끝까지 읽기", tmp_path) == "할 일에 넣었어요 (#1): 끝까지 읽기"
    assert say("할 일: 내일까지 숙제", tmp_path) == "할 일에 넣었어요 (#2): 내일까지 숙제"
    assert say("할 일 목록", tmp_path) == (
        "남은 할 일이 2개 있어요:\n#1 끝까지 읽기\n#2 내일까지 숙제"
    )


def test_todo_add_bad_due_date(tmp_path):
    assert say("할 일: 13월 40일까지 보고서", tmp_path).startswith("마감일을 이해하지 못했어요")
    assert not (tmp_path / "todos.json").exists()


def test_todo_errors_are_messages(tmp_path):
    assert "너무 길어요" in say("할 일: " + "가" * (todo.MAX_TODO_LENGTH + 1), tmp_path)
    (tmp_path / "todos.json").write_text("{not json", encoding="utf-8")
    for text in ("할 일 목록", "할 일: a", "할 일 완료 1", "할 일 삭제 1"):
        assert "손상" in say(text, tmp_path)


def test_todo_list_is_limited(tmp_path, monkeypatch):
    monkeypatch.setattr(local_skills, "TODO_LIST_LIMIT", 2)
    for text in ("a", "b", "c"):
        todo.add(tmp_path, text, now=NOW)
    listing = say("할 일 목록", tmp_path)
    assert listing.startswith("남은 할 일이 3개 있어요 (앞의 2개만 보여드려요):")
    assert "#3" not in listing


def test_handlers_without_number(tmp_path):
    run = local_skills.run
    assert "번호" in run("todo_done", NOW, args="", data_dir=tmp_path)
    assert "번호" in run("todo_delete", NOW, args="", data_dir=tmp_path)


def test_help_mentions_todo():
    assert "할 일" in local_skills.run("help", NOW)
