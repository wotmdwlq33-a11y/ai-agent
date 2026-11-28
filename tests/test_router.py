import pytest

from jev.router import route


@pytest.mark.parametrize(
    "text, skill",
    [
        ("몇 시야?", "time"),
        ("지금 몇시", "time"),
        ("시간?", "time"),
        ("오늘 날짜", "date"),
        ("오늘 무슨 요일이야?", "date"),
        ("며칠이야", "date"),
        ("/help", "help"),
        ("도움말", "help"),
        ("/reset", "reset"),
        ("초기화", "reset"),
        ("/status", "status"),
        ("설정 확인", "status"),
    ],
)
def test_local_requests(text, skill):
    r = route(text)
    assert r.target == "local"
    assert r.skill == skill


@pytest.mark.parametrize(
    "text",
    [
        "회의 몇 시야?",
        "크리스마스는 무슨 요일이야?",
        "서울에서 부산까지 몇 시간 걸려?",
    ],
)
def test_contextual_questions_go_to_claude(text):
    assert route(text).target == "claude"


def test_short_chat_is_low_effort():
    r = route("안녕 Jev!")
    assert (r.target, r.effort) == ("claude", "low")


def test_keyword_request_is_high_effort():
    r = route("이 코드 왜 에러 나는지 봐줘")
    assert (r.target, r.effort) == ("claude", "high")


def test_long_request_is_high_effort():
    assert route("가" * 300).effort == "high"


def test_medium_request():
    r = route("이번 주말에 가볍게 다녀올 만한 서울 근교 여행지 몇 곳 추천해 줄래?")
    assert (r.target, r.effort) == ("claude", "medium")


def test_route_is_backward_compatible():
    r = route("몇 시야?")
    assert r.args == ""
    assert route("안녕").args == ""


@pytest.mark.parametrize(
    "text, skill, args",
    [
        # 메모
        ("메모: 우유 사기", "memo_add", "우유 사기"),
        ("메모 : 우유 사기", "memo_add", "우유 사기"),
        ("메모해줘 우유 사기", "memo_add", "우유 사기"),
        ("메모해줘: 우유 사기", "memo_add", "우유 사기"),
        ("메모 추가 우유 사기", "memo_add", "우유 사기"),
        ("우유 사기 메모해줘", "memo_add", "우유 사기"),
        ("우유 사기라고 메모해 줘", "memo_add", "우유 사기"),
        ("메모해줘", "memo_add", ""),
        ("메모 목록", "memo_list", ""),
        ("메모 보여줘", "memo_list", ""),
        ("내 메모 목록 보여줘", "memo_list", ""),
        ("메모 검색 우유", "memo_search", "우유"),
        ("메모 찾기: 우유 사기", "memo_search", "우유 사기"),
        ("메모에서 우유 찾아줘", "memo_search", "우유"),
        ("메모 삭제 3", "memo_delete", "3"),
        ("메모 삭제 3번", "memo_delete", "3"),
        ("3번 메모 지워줘", "memo_delete", "3"),
        # 리마인더
        ("10분 뒤에 회의 알려줘", "remind_add", "10분 뒤에 회의"),
        ("내일 9시에 병원 가기 알려줘", "remind_add", "내일 9시에 병원 가기"),
        (
            "모레 오후 3시에 엄마한테 전화하라고 알려줘",
            "remind_add",
            "모레 오후 3시에 엄마한테 전화하라고",
        ),
        ("30초 뒤에 알려줘", "remind_add", "30초 뒤에"),
        ("25시에 회의 알려줘", "remind_add", "25시에 회의"),  # 시간 해석 실패도 로컬에서 안내
        ("10분 뒤 회의 리마인드 해줘", "remind_add", "10분 뒤 회의"),
        ("12월 25일 9시에 파티 알려줘", "remind_add", "12월 25일 9시에 파티"),
        ("내일 9시 회의 알림 맞춰줘", "remind_add", "내일 9시 회의"),
        ("리마인더: 내일 9시 회의", "remind_add", "내일 9시 회의"),
        ("알림 추가 10분 뒤 라면", "remind_add", "10분 뒤 라면"),
        ("리마인더 목록", "remind_list", ""),
        ("알림 목록", "remind_list", ""),
        ("알림 보여줘", "remind_list", ""),
        # 단위 변환
        ("10km는 몇 마일", "convert", "10km는 몇 마일"),
        ("100 화씨를 섭씨로", "convert", "100 화씨를 섭씨로"),
        ("30평은 몇 제곱미터", "convert", "30평은 몇 제곱미터"),
        ("5 lb to kg", "convert", "5 lb to kg"),
        ("3인치 몇 cm", "convert", "3인치 몇 cm"),
        ("10km는 몇 kg", "convert", "10km는 몇 kg"),  # 차원이 달라도 로컬에서 안내
        # 공휴일 / D-day
        ("다음 공휴일", "holiday_next", ""),
        ("다음 공휴일 언제야?", "holiday_next", ""),
        ("다음 공휴일은 언제예요", "holiday_next", ""),
        ("올해 공휴일", "holiday_year", "올해"),
        ("2027년 공휴일", "holiday_year", "2027년"),
        ("내년 공휴일 알려줘", "holiday_year", "내년"),
        ("오늘 공휴일이야?", "holiday_check", "오늘"),
        ("내일 쉬는 날이야?", "holiday_check", "내일"),
        ("12월 25일까지 며칠", "dday", "12월 25일"),
        ("2027년 1월 1일까지 며칠 남았어?", "dday", "2027년 1월 1일"),
        ("D-day 2026-12-25", "dday", "2026-12-25"),
        ("디데이 2026.12.25", "dday", "2026.12.25"),
    ],
)
def test_new_local_skills(text, skill, args):
    r = route(text)
    assert (r.target, r.skill, r.args) == ("local", skill, args)


@pytest.mark.parametrize(
    "text",
    [
        "메모 앱 추천해줘",
        "메모하는 습관 들이는 법",
        "메모장에서 글자 크기 바꾸는 법",
        "단위 변환 원리 설명해줘",
        "마일이 몇 km인지 왜 그런지 설명해줘",
        "내일 날씨 알려줘",
        "9시 뉴스 알려줘",
        "오늘 9시에 뭐 있는지 알려줘",
        "알림이 안 와요",
        "공휴일 제도에 대해 알려줘",
        "크리스마스까지 며칠 남았어?",
        "다음 공휴일에 어디 갈까?",
        "리마인더 앱 뭐가 좋아?",
        # 리뷰에서 찾은 오분류 (회귀 테스트)
        "메모 추가 기능 어떻게 써?",
        "메모 추가 방법 알려줘",
        "메모 검색 기능 좋은 앱 추천해줘",
        "메모 찾기 단축키가 뭐야",
        "뭐라고 메모해줘?",
        "오늘 날짜 기준으로 계약 만료일 계산해줘",
        "오늘 며칠 남았는지 계산해줘",
        "3일 뒤 날씨 알려줘",
        "1시간 후 환율 알려줘",
        "2주 후 일정 알려줘",
        "10분 뒤 회의 알려줘",  # '에'가 없으면 Claude (README 예시는 "10분 뒤에 회의 알려줘")
        "알림 설정 방법 알려줘",
        "리마인더 추가 앱 추천",
        "카카오톡 알림 설정해줘",
        "아이폰 알림 맞춰줘",
        "회의 리마인드 해줘",  # 시간 표현이 없으면 Claude
    ],
)
def test_near_misses_go_to_claude(text):
    assert route(text).target == "claude"


@pytest.mark.parametrize(
    "text",
    ["오늘 날짜", "오늘 날짜 알려줘", "오늘 며칠이야?", "오늘 무슨 요일이에요", "날짜 좀 알려줘"],
)
def test_date_endings(text):
    assert route(text).skill == "date"


@pytest.mark.parametrize(
    "text, args",
    [
        ("고양이라고 메모해줘", "고양이"),
        ("고양이 메모해줘", "고양이"),
        ("회의라고 메모해줘", "회의"),
        ("메모: 우유 뭐 사지?", "우유 뭐 사지?"),  # ':'를 쓴 명시적 형태는 그대로 메모
    ],
)
def test_memo_add_args(text, args):
    r = route(text)
    assert (r.skill, r.args) == ("memo_add", args)


def test_memo_search_colon_form_allows_any_text():
    assert route("메모 검색: 앱").args == "앱"


@pytest.mark.parametrize("text", ["이 문장 번역해줘: 메모해줘", "요약해줘 메모해줘"])
def test_other_request_before_memo_verb_goes_to_claude(text):
    assert route(text).target == "claude"


def test_month_day_question_is_local_date():
    r = route("오늘 몇 월 며칠이야")
    assert (r.target, r.skill) == ("local", "date")


def test_debugging_is_high_effort():
    assert route("메모리 누수 디버깅 도와줘").effort == "high"


def test_noon_reminder_routes_locally():
    r = route("내일 정오에 점심 약속 알려줘")
    assert (r.target, r.skill) == ("local", "remind_add")


def test_noon_inside_word_is_not_reminder():
    assert route("정오표 수정 알림 맞춰줘").target == "claude"


@pytest.mark.parametrize(
    "text, skill, args",
    [
        ("할 일: 보고서 쓰기", "todo_add", "보고서 쓰기"),
        ("할일: 보고서 쓰기", "todo_add", "보고서 쓰기"),
        ("할 일 추가: 보고서 쓰기", "todo_add", "보고서 쓰기"),
        ("할 일 추가 보고서 쓰기", "todo_add", "보고서 쓰기"),
        ("할 일 추가해줘 보고서 쓰기", "todo_add", "보고서 쓰기"),
        ("할 일 등록 장보기", "todo_add", "장보기"),
        ("todo: 장보기", "todo_add", "장보기"),
        ("할 일: 앱 출시 준비 어떻게 할까?", "todo_add", "앱 출시 준비 어떻게 할까?"),
        ("할 일 추가", "todo_add", ""),
        ("할 일 목록", "todo_list", ""),
        ("할일 보여줘", "todo_list", ""),
        ("내 할 일 뭐 있어?", "todo_list", ""),
        ("투두 목록", "todo_list", ""),
        ("투두 리스트", "todo_list", ""),
        ("TODO 목록", "todo_list", ""),
        ("할 일 전체", "todo_list", "전체"),
        ("할 일 전체 목록", "todo_list", "전체"),
        ("할 일 모두 보여줘", "todo_list", "모두"),
        ("할 일 완료 3", "todo_done", "3"),
        ("할 일 완료 #3", "todo_done", "3"),
        ("할 일 3번 완료", "todo_done", "3"),
        ("할 일 3 완료해줘", "todo_done", "3"),
        ("3번 할 일 완료", "todo_done", "3"),
        ("투두 완료 3", "todo_done", "3"),
        ("할 일 삭제 3", "todo_delete", "3"),
        ("할 일 3번 삭제", "todo_delete", "3"),
        ("3번 할 일 지워줘", "todo_delete", "3"),
    ],
)
def test_todo_commands(text, skill, args):
    r = route(text)
    assert (r.target, r.skill, r.args) == ("local", skill, args)


@pytest.mark.parametrize(
    "text",
    [
        "할 일 앱 추천해 줘",
        "오늘 할 일이 뭐가 있을까?",
        "오늘 할 일 정리해줘",
        "할 일 목록 정리하는 법",
        "할 일 관리 방법 알려줘",
        "할 일 추가 기능 어떻게 써?",
        "할 일 추가 방법",
        "투두 앱 뭐가 좋아?",
        "투두리스트 잘 쓰는 법",
        "할 일",
        "할 일 완료",  # 번호가 없으면 명령이 아니다 (메모 삭제와 같음)
        "할 일 삭제",
        "해야 할 일 목록 만들어 줘",
    ],
)
def test_todo_near_misses_go_to_claude(text):
    assert route(text).target == "claude"


@pytest.mark.parametrize(
    "text, skill",
    [
        ("메모: 할 일 정리", "memo_add"),
        ("메모 목록", "memo_list"),
        ("알림 목록", "remind_list"),
        ("내일 9시에 할 일 확인 알려줘", "remind_add"),
    ],
)
def test_todo_does_not_steal_other_commands(text, skill):
    assert route(text).skill == skill


@pytest.mark.parametrize(
    ("text", "skill", "args"),
    [
        ("할 일 추가 해줘", "todo_add", ""),
        ("할 일 추가 해 줘", "todo_add", ""),
        ("할 일 등록 해주세요", "todo_add", ""),
        ("할 일 추가 해줘 보고서 쓰기", "todo_add", "보고서 쓰기"),
        ("메모 추가 해줘", "memo_add", ""),
        ("메모 추가 해 줘요", "memo_add", ""),
        ("메모 추가 해주세요 우유 사기", "memo_add", "우유 사기"),
        ("메모 추가 해외 출장", "memo_add", "해외 출장"),
    ],
)
def test_spaced_please_verb_is_not_saved_as_content(text, skill, args):
    r = route(text)
    assert (r.target, r.skill, r.args) == ("local", skill, args)
