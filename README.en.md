# Jev — a Korean-first personal assistant that routes to Claude only when needed

English · [한국어](README.md) · License: [MIT](LICENSE)

Jev handles everyday requests **locally, with no API call**: time and date, memos, reminders, unit conversion and Korean public holidays. Everything else goes to the Claude API, with a reasoning-effort level picked for each request. Routing is rule-based, so it costs nothing and gives the same result every time.

It is built for Korean speakers. Most assistant templates send every message to an LLM and handle Korean time expressions poorly. Jev parses expressions like `10분 뒤` ("in 10 minutes"), `내일 9시` ("tomorrow at 9") and `다음 주 월요일 10시` ("next Monday at 10") itself, with explicit, tested rules.

## How it works

```
user input ──► router.route()
                ├─ local  : time / date / help / reset / memos / reminders / units / holidays
                │           → no API call
                └─ claude : pick an effort level, then call Claude (streamed by default)
                             ├─ low    : short small talk (≤ 20 characters)
                             ├─ medium : general requests
                             └─ high   : code, analysis or design keywords, or ≥ 300 characters
```

A request is handled locally only when the **whole sentence** matches a local skill. For example, "회의 몇 시야?" ("what time is the meeting?") goes to Claude, while "몇 시야?" ("what time is it?") is answered locally.

## Install and run

Requires Python 3.11 or later.

```bash
pip install -e ".[dev]"
cp .env.example .env              # fill in what you need (.env is git-ignored)
export ANTHROPIC_API_KEY=...      # or log in with `ant auth login`
export JEV_MODEL=...              # Claude model ID; only needed for Claude calls
python -m jev                     # start a conversation (streamed output)
python -m jev --debug             # also print the routing decision
python -m jev --no-stream         # print each answer at once
python -m jev --no-memory         # don't save conversation history to disk
python -m jev 메모 목록             # handle one request and exit (for scripts)
```

The local skills work without an API key or `JEV_MODEL`.

## Local skills

The UI is in Korean. Every request below is answered without calling Claude; type `/help` to see the list.

| Skill | Example input (Korean) | Notes |
|---|---|---|
| Time and date | `몇 시야?`, `오늘 날짜`, `무슨 요일이야?` | Korea Standard Time |
| Add a memo | `메모: 우유 사기`, `우유 사기 메모해줘` | up to 1,000 characters, 1,000 memos |
| List, search, delete memos | `메모 목록`, `메모 검색 우유`, `메모 삭제 3` | |
| Reminders | `10분 뒤에 회의 알려줘`, `내일 9시에 병원 가기 알려줘` | shown with ⏰ when due, also while the CLI waits for input |
| Unit conversion | `10km는 몇 마일`, `100 화씨를 섭씨로`, `30평은 몇 제곱미터`, `5 lb to kg` | length, weight, temperature, area (incl. 평), volume |
| Public holidays | `다음 공휴일`, `올해 공휴일`, `오늘 공휴일이야?` | Korea, 2025–2027 |
| Days until | `12월 25일까지 며칠`, `D-day 2026-12-25` | |
| Reset / status | `/reset`, `/status` | `/status` never prints the API key |

The time-parsing rules (morning vs. evening defaults, "밤 12시" = next day 00:00, past dates without a year roll to next year, and so on) are documented in the [Korean README](README.md#사용-예) and implemented in `jev/skills/timeparse.py`.

## Configuration

Set environment variables or use a `.env` file. Variables already set in the environment take precedence over `.env`. Invalid values stop Jev with a message naming the variable (exit code 2).

| Variable | Default | Description |
|---|---|---|
| `JEV_MODEL` | (none) | Claude model ID; required only for Claude calls |
| `JEV_HOME` | `~/.jev` | folder for history, memos and reminders |
| `JEV_MEMORY` | `on` | save conversation history to disk |
| `JEV_MAX_HISTORY_MESSAGES` | `40` | max messages kept and sent |
| `JEV_MAX_HISTORY_BYTES` | `200000` | max size of the history JSON |
| `JEV_MAX_TOKENS` | `16000` | max tokens per Claude response |
| `JEV_STREAM` | `on` | stream answers |
| `JEV_ENV_FILE` | `./.env` | path of the `.env` file to read |
| `JEV_SEND_TIME` | `on` | prefix each new message to Claude with the current time |

## Data and safety

- Files in `JEV_HOME` are written atomically (temp file, then replace), so an interrupted write never leaves a half-written file.
- Memo and reminder files use cross-process locks (`fcntl` on POSIX, `msvcrt` on Windows), so several Jev processes can write at once without losing data.
- The data folder is created owner-only (folder 700, files 600).
- A corrupt history file is moved to `history.corrupt.json` and Jev starts fresh.

## Design notes

- **One model, tuned by effort.** Instead of switching models, Jev sets the request's effort level to trade cost against quality.
- **Current time goes in the message, not the system prompt.** Claude doesn't know today's date, so Jev prefixes new user messages with `[현재 시각: …]`. Putting the date in the system prompt would change it every day and invalidate the prompt cache.
- **History is append-only** and Claude's response blocks are sent back unchanged. When history exceeds its limits, the oldest turns are dropped down to half the limit in one step, keeping text only.
- **Refusals:** if Claude refuses on safety grounds, the server retries with a fallback model. A refusal that still stands is not stored in history.

## Development

```bash
python -m ruff check .            # lint
python -m ruff format --check .   # format check
python -m mypy                    # type check (strict)
python -m pytest -q               # tests; no API key needed
```

The test suite (466 tests) uses a fake Claude client (`tests/fakes.py`) and never calls the real API. GitHub Actions runs all checks on Linux (Python 3.11, 3.12, 3.13) and Windows (Python 3.13).

## Limitations

- The UI and the local skills understand Korean only. English requests are sent to Claude.
- Holiday data covers 2025–2027. Temporary holidays or by-election days announced later may be missing; sources are listed at the top of `jev/skills/holidays.py`.
- Jev is not on PyPI yet; install it from source.

## Contributing

Issues and pull requests are welcome, in Korean or English. Please run the checks above before opening a PR, and add tests for new behavior.

## License

[MIT](LICENSE)
