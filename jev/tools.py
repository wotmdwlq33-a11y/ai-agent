"""도구 레지스트리: Jev가 쓸 수 있는 기능을 이름으로 찾고 실행할 수 있게 모아 둔다.

로컬 기능(jev.local_skills)을 도구로 노출하고, 나중에 외부 연동(jev.integrations)을 감싼
도구도 같은 방식으로 등록할 수 있게 한다. 라우팅·실행 흐름(local_skills.run)은 바꾸지 않는다.

의존 방향: tools → local_skills (반대 방향 import는 없다).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from jev import local_skills

ToolHandler = Callable[[str, datetime, Path], str]
"""도구 실행 함수: (인자 문자열, 현재 시각, 데이터 폴더) -> 사용자에게 보여줄 답."""


class UnknownToolError(KeyError):
    """등록되지 않은 도구 이름으로 조회했을 때."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.name = name

    def __str__(self) -> str:
        return f"등록되지 않은 도구: {self.name}"


@dataclass(frozen=True)
class Tool:
    """이름으로 부를 수 있는 기능 하나."""

    name: str
    description: str
    handler: ToolHandler

    def __call__(self, args: str, current: datetime, data_dir: Path) -> str:
        return self.handler(args, current, data_dir)


class ToolRegistry:
    """도구 모음. 등록 순서를 유지하고, 같은 이름은 한 번만 등록할 수 있다."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> Tool:
        """도구를 등록한다. 이름이 비었거나 이미 있으면 ValueError."""
        if not tool.name or tool.name != tool.name.strip():
            raise ValueError(f"도구 이름이 올바르지 않아요: {tool.name!r}")
        if tool.name in self._tools:
            raise ValueError(f"이미 등록된 도구: {tool.name}")
        self._tools[tool.name] = tool
        return tool

    def get(self, name: str) -> Tool:
        """이름으로 도구를 찾는다. 없으면 UnknownToolError(KeyError의 하위 클래스)."""
        try:
            return self._tools[name]
        except KeyError:
            raise UnknownToolError(name) from None

    def names(self) -> list[str]:
        """등록 순서대로 도구 이름."""
        return list(self._tools)

    def __contains__(self, name: object) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)

    def __iter__(self) -> Iterator[Tool]:
        return iter(list(self._tools.values()))


# 로컬 기능 설명. local_skills._HANDLERS에 기능을 추가하면 여기에도 한 줄 넣는다
# (빠지면 tests/test_tools.py가 알려 준다).
LOCAL_TOOL_DESCRIPTIONS: dict[str, str] = {
    "memo_add": "메모를 저장한다. 인자: 메모 내용",
    "memo_list": "저장된 메모 목록을 보여 준다.",
    "memo_search": "메모를 검색한다. 인자: 검색어(공백으로 나눈 모든 단어 포함)",
    "memo_delete": "메모를 지운다. 인자: 메모 번호",
    "todo_add": "할 일을 추가한다. 인자: 내용 (앞에 '12월 1일까지'처럼 마감일을 붙일 수 있음)",
    "todo_list": "할 일 목록을 보여 준다. 인자가 비어 있으면 미완료만, 아니면 전체",
    "todo_done": "할 일을 완료로 표시한다. 인자: 할 일 번호",
    "todo_delete": "할 일을 지운다. 인자: 할 일 번호",
    "remind_add": "알림을 예약한다. 인자: '내일 9시에 병원 가기'처럼 시간이 든 문장",
    "remind_list": "예약된 알림 목록을 보여 준다.",
    "convert": "단위를 변환한다. 인자: '10km는 몇 마일' 같은 문장",
    "holiday_next": "다음 공휴일을 알려 준다.",
    "holiday_year": "한 해의 공휴일 목록. 인자: '올해', '내년', '2027년' 등",
    "holiday_check": "그날이 공휴일인지 알려 준다. 인자: '오늘', '내일', '모레'",
    "dday": "날짜까지 남은 날을 센다. 인자: '2026-12-25', '12월 25일' 등",
}


def default_registry() -> ToolRegistry:
    """local_skills의 로컬 기능을 모두 등록한 새 레지스트리.

    부를 때마다 새로 만들어 돌려주므로, 호출한 쪽에서 도구를 더 등록해도 다른 곳에
    영향이 없다.
    """
    registry = ToolRegistry()
    for name, handler in local_skills._HANDLERS.items():
        registry.register(Tool(name, LOCAL_TOOL_DESCRIPTIONS.get(name, name), handler))
    return registry
