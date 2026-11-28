from datetime import date, datetime

import pytest

from jev import integrations, local_skills, tools

NOW = datetime(2026, 11, 5, 10, 0, tzinfo=local_skills.TIMEZONE)


def _echo(args, current, data_dir):
    return f"echo:{args}"


def test_register_get_names():
    registry = tools.ToolRegistry()
    a = registry.register(tools.Tool("a", "첫째", _echo))
    registry.register(tools.Tool("b", "둘째", _echo))
    assert registry.get("a") is a
    assert registry.names() == ["a", "b"]
    assert "a" in registry and "z" not in registry
    assert len(registry) == 2
    assert [t.name for t in registry] == ["a", "b"]
    assert a("x", NOW, None) == "echo:x"


def test_duplicate_name_rejected():
    registry = tools.ToolRegistry()
    registry.register(tools.Tool("a", "", _echo))
    with pytest.raises(ValueError, match="이미 등록"):
        registry.register(tools.Tool("a", "다른 설명", _echo))
    assert registry.get("a").description == ""


@pytest.mark.parametrize("name", ["", " a", "a "])
def test_bad_name_rejected(name):
    with pytest.raises(ValueError):
        tools.ToolRegistry().register(tools.Tool(name, "", _echo))


def test_unknown_tool():
    registry = tools.ToolRegistry()
    with pytest.raises(KeyError):
        registry.get("nope")
    with pytest.raises(tools.UnknownToolError) as info:
        registry.get("nope")
    assert info.value.name == "nope"
    assert str(info.value) == "등록되지 않은 도구: nope"


def test_default_registry_exposes_local_handlers():
    registry = tools.default_registry()
    assert registry.names() == list(local_skills._HANDLERS)
    for name, handler in local_skills._HANDLERS.items():
        assert registry.get(name).handler is handler
    # 모든 로컬 기능에 설명이 있다 (기능을 추가하면 설명도 추가할 것)
    assert set(tools.LOCAL_TOOL_DESCRIPTIONS) == set(local_skills._HANDLERS)


def test_default_registry_is_fresh_each_time():
    first = tools.default_registry()
    first.register(tools.Tool("extra", "", _echo))
    assert "extra" not in tools.default_registry()


def test_registry_tool_runs_like_local_skill(tmp_path):
    registry = tools.default_registry()
    assert registry.get("todo_add")("보고서 쓰기", NOW, tmp_path).startswith("할 일에 넣었어요")
    assert local_skills.run("todo_list", NOW, args="", data_dir=tmp_path).endswith("#1 보고서 쓰기")
    assert "12월 25일" in registry.get("dday")("2026-12-25", NOW, tmp_path)


# ---- 외부 연동 인터페이스 ----


def test_stubs_satisfy_protocols_and_raise():
    calendar = integrations.UnconfiguredCalendar()
    weather = integrations.UnconfiguredWeather()
    notifier = integrations.UnconfiguredNotifier()
    assert isinstance(calendar, integrations.CalendarProvider)
    assert isinstance(weather, integrations.WeatherProvider)
    assert isinstance(notifier, integrations.NotificationSender)
    event = integrations.CalendarEvent("회의", NOW)
    with pytest.raises(NotImplementedError):
        calendar.list_events(NOW, NOW)
    with pytest.raises(NotImplementedError):
        calendar.add_event(event)
    with pytest.raises(NotImplementedError):
        weather.forecast("서울", date(2026, 11, 5))
    with pytest.raises(NotImplementedError):
        notifier.send("알림", "본문")


def test_fake_implementation_fits_protocol():
    class FakeWeather:
        def forecast(self, location, day):
            return integrations.WeatherReport(location, day, "맑음", temperature_c=12.5)

    provider: integrations.WeatherProvider = FakeWeather()
    report = provider.forecast("서울", date(2026, 11, 5))
    assert (report.summary, report.temperature_c, report.high_c) == ("맑음", 12.5, None)
    assert not isinstance(object(), integrations.WeatherProvider)


def test_integration_error_is_runtime_error():
    assert issubclass(integrations.IntegrationError, RuntimeError)
