"""외부 서비스 연동 인터페이스 (일정/캘린더, 날씨, 알림 전송).

여기에는 인터페이스(typing.Protocol)와 자료형만 둔다. 실제 구현(네트워크 호출)은 아직 없고,
`Unconfigured*` 스텁은 호출하면 NotImplementedError를 낸다.

구현을 추가할 때 지킬 것:
- API 키 등 비밀값은 환경변수(또는 .env)로만 받는다. 코드·저장 파일·로그에 남기지 않는다.
- 네트워크 오류, 시간 초과, 인증 실패는 IntegrationError로 바꿔서 던진다
  (메시지는 사용자에게 그대로 보여줄 수 있게, 비밀값을 넣지 않는다).
- 시각은 시간대가 있는 datetime(jev.korean.TIMEZONE 기준)으로 주고받는다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol, runtime_checkable

__all__ = [
    "CalendarEvent",
    "CalendarProvider",
    "IntegrationError",
    "NotificationSender",
    "UnconfiguredCalendar",
    "UnconfiguredNotifier",
    "UnconfiguredWeather",
    "WeatherProvider",
    "WeatherReport",
]


class IntegrationError(RuntimeError):
    """외부 서비스 호출 실패. 메시지는 사용자에게 그대로 보여줘도 된다(비밀값 금지)."""


@dataclass(frozen=True)
class CalendarEvent:
    """일정 하나. id는 외부 서비스가 정한 식별자(새로 만들 일정이면 None)."""

    title: str
    start: datetime
    end: datetime | None = None
    location: str | None = None
    id: str | None = None


@dataclass(frozen=True)
class WeatherReport:
    """한 지역·한 날짜의 날씨 요약."""

    location: str
    day: date
    summary: str  # 예: "맑음", "흐리고 비"
    temperature_c: float | None = None
    low_c: float | None = None
    high_c: float | None = None
    precipitation_chance: float | None = None  # 0.0~1.0


@runtime_checkable
class CalendarProvider(Protocol):
    """일정/캘린더 서비스."""

    def list_events(self, start: datetime, end: datetime) -> list[CalendarEvent]:
        """[start, end) 사이에 시작하는 일정을 시작 시각 순으로."""
        ...

    def add_event(self, event: CalendarEvent) -> CalendarEvent:
        """일정을 만들고 서비스가 준 id가 채워진 일정을 돌려준다."""
        ...


@runtime_checkable
class WeatherProvider(Protocol):
    """날씨 서비스."""

    def forecast(self, location: str, day: date) -> WeatherReport:
        """location의 day 날씨. 지원하지 않는 날짜·지역이면 IntegrationError."""
        ...


@runtime_checkable
class NotificationSender(Protocol):
    """알림 전송(푸시, 메신저 등). 리마인더를 터미널 밖으로 보낼 때 쓴다."""

    def send(self, title: str, body: str) -> None:
        """알림 하나를 보낸다. 실패하면 IntegrationError."""
        ...


_NOT_CONFIGURED = "{name} 연동은 아직 구현되지 않았어요."


class UnconfiguredCalendar:
    """CalendarProvider 자리표시자. 모든 호출이 NotImplementedError."""

    def list_events(self, start: datetime, end: datetime) -> list[CalendarEvent]:
        raise NotImplementedError(_NOT_CONFIGURED.format(name="캘린더"))

    def add_event(self, event: CalendarEvent) -> CalendarEvent:
        raise NotImplementedError(_NOT_CONFIGURED.format(name="캘린더"))


class UnconfiguredWeather:
    """WeatherProvider 자리표시자. 모든 호출이 NotImplementedError."""

    def forecast(self, location: str, day: date) -> WeatherReport:
        raise NotImplementedError(_NOT_CONFIGURED.format(name="날씨"))


class UnconfiguredNotifier:
    """NotificationSender 자리표시자. 모든 호출이 NotImplementedError."""

    def send(self, title: str, body: str) -> None:
        raise NotImplementedError(_NOT_CONFIGURED.format(name="알림 전송"))
