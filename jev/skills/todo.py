"""로컬 할 일(todo): data_dir/todos.json 에 저장한다 (Claude 호출 없음).

저장 방식은 메모(jev.skills.memo)와 같다: 맨 앞의 메타 레코드 {"_meta": {"next_id": N}}로
지운 번호를 다시 쓰지 않고, 읽고-고치고-쓰는 동안 파일을 잠그며, 원자적으로 저장한다.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from pathlib import Path

from jev.korean import TIMEZONE, localize
from jev.storage import StorageError, file_lock, load_records, save_records

TODO_FILE = "todos.json"
MAX_TODO_LENGTH = 500
MAX_TODOS = 1000
_META = "_meta"


class TodoError(ValueError):
    """사용자 입력 문제(빈 할 일, 너무 긴 할 일, 개수 초과, 이미 완료). 그대로 보여줘도 된다."""


@dataclass(frozen=True)
class Todo:
    """할 일 하나. 시각은 한국 시간 ISO 문자열, due는 'YYYY-MM-DD' 또는 None."""

    id: int
    text: str
    created_at: str
    done: bool = False
    done_at: str | None = None
    due: str | None = None

    @property
    def due_date(self) -> date | None:
        """마감일(date). 없으면 None."""
        return date.fromisoformat(self.due) if self.due else None


def todo_path(data_dir: Path) -> Path:
    """할 일 저장 파일 경로."""
    return data_dir / TODO_FILE


def _corrupt(path: Path) -> StorageError:
    return StorageError(
        f"저장 파일({path})에 잘못된 할 일이 있어요. "
        "파일을 고치거나 다른 곳으로 옮긴 뒤 다시 시도해 주세요."
    )


def _valid_due(value: object) -> bool:
    if value is None:
        return True
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _load_state(data_dir: Path) -> tuple[list[Todo], int]:
    """(할 일 목록, 다음에 쓸 번호). 형식이 잘못됐으면 StorageError (파일은 그대로 둔다)."""
    path = todo_path(data_dir)
    todos: list[Todo] = []
    next_id = 1
    for record in load_records(path):
        if _META in record:
            meta = record[_META]
            stored = meta.get("next_id") if isinstance(meta, dict) else None
            if isinstance(stored, int) and not isinstance(stored, bool):
                next_id = max(next_id, stored)
            continue
        todo_id, text, created = record.get("id"), record.get("text"), record.get("created_at")
        done = record.get("done", False)
        done_at = record.get("done_at")
        due = record.get("due")
        if (
            not isinstance(todo_id, int)
            or isinstance(todo_id, bool)
            or not isinstance(text, str)
            or not isinstance(created, str)
            or not isinstance(done, bool)
            or not (done_at is None or isinstance(done_at, str))
            or not _valid_due(due)
        ):
            raise _corrupt(path)
        todos.append(Todo(todo_id, text, created, done, done_at, due))
    next_id = max(next_id, max((t.id for t in todos), default=0) + 1)
    return todos, next_id


def _save(data_dir: Path, todos: list[Todo], next_id: int) -> None:
    records = [{_META: {"next_id": next_id}}, *(asdict(t) for t in todos)]
    save_records(todo_path(data_dir), records)


def _timestamp(now: datetime | None) -> str:
    return localize(now or datetime.now(TIMEZONE)).replace(microsecond=0).isoformat()


def add(data_dir: Path, text: str, now: datetime | None = None, due: date | None = None) -> Todo:
    """할 일을 추가하고 저장된 할 일을 돌려준다. 입력이 잘못되면 TodoError."""
    text = text.strip()
    if not text:
        raise TodoError("할 일 내용이 비어 있어요. '할 일: 보고서 쓰기'처럼 말해 주세요.")
    if len(text) > MAX_TODO_LENGTH:
        raise TodoError(
            f"할 일이 너무 길어요. {MAX_TODO_LENGTH}자 이하로 줄여 주세요. (지금 {len(text)}자)"
        )
    created = _timestamp(now)
    with file_lock(todo_path(data_dir)):
        todos, next_id = _load_state(data_dir)
        if len(todos) >= MAX_TODOS:
            raise TodoError(
                f"할 일은 최대 {MAX_TODOS}개까지 저장할 수 있어요. 완료한 할 일을 먼저 지워 주세요."
            )
        todo = Todo(
            id=next_id,
            text=text,
            created_at=created,
            due=due.isoformat() if due else None,
        )
        _save(data_dir, [*todos, todo], next_id + 1)
    return todo


def list_todos(data_dir: Path, include_done: bool = False) -> list[Todo]:
    """저장된 순서(오래된 것부터)대로 할 일. 기본은 미완료만."""
    todos = _load_state(data_dir)[0]
    return todos if include_done else [t for t in todos if not t.done]


def complete(data_dir: Path, todo_id: int, now: datetime | None = None) -> Todo | None:
    """할 일을 완료로 표시하고 바뀐 할 일을 돌려준다.

    없는 번호면 None, 이미 완료한 할 일이면 TodoError.
    """
    done_at = _timestamp(now)
    with file_lock(todo_path(data_dir)):
        todos, next_id = _load_state(data_dir)
        for i, todo in enumerate(todos):
            if todo.id != todo_id:
                continue
            if todo.done:
                raise TodoError(f"#{todo_id} 할 일은 이미 완료했어요: {todo.text}")
            updated = replace(todo, done=True, done_at=done_at)
            _save(data_dir, [*todos[:i], updated, *todos[i + 1 :]], next_id)
            return updated
    return None


def delete(data_dir: Path, todo_id: int) -> Todo | None:
    """할 일을 지우고 지운 할 일을 돌려준다. 없는 번호면 None."""
    with file_lock(todo_path(data_dir)):
        todos, next_id = _load_state(data_dir)
        for todo in todos:
            if todo.id == todo_id:
                _save(data_dir, [t for t in todos if t.id != todo_id], next_id)
                return todo
    return None
