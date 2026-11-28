"""Agent SDK 로 총괄 에이전트 + 분야별 전문 에이전트를 실행한다.

사용: python run_agents.py <config.json>
config.json: {budget_usd, max_turns, model, task, common, agents: {name: {description, prompt, tools}}}
"""
import asyncio
import json
import os
import sys

from claude_agent_sdk import (
    AgentDefinition,
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

LEAD_SYSTEM = """너는 이 저장소 작업의 총괄(lead) 에이전트다. 직접 모든 걸 하지 말고, 작업을 분야별로 나눠 아래 전문 에이전트에게 Agent(Task) 도구로 배정한다.
- 시작할 때 저장소 구조·기존 테스트·열린 작업 상태를 파악하고 분야별 작업 목록을 세운다.
- 서로 겹치지 않는 작업은 여러 전문 에이전트에게 나눠 맡긴다. 각 배정 메시지에는 대상 파일, 완료 기준, 하지 말아야 할 것을 분명히 적는다.
- 전문 에이전트가 끝나면 결과를 확인하고, 마지막에 code-reviewer 에게 전체 변경 검토를 맡긴 뒤 지적 사항을 반영한다.
- git 브랜치 생성·커밋·push·PR 생성은 총괄인 네가 직접 한다.
- 사용 가능한 전문 에이전트: {agent_list}
"""


def summary(line: str) -> None:
    print(line, flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


async def main(cfg_path: str) -> int:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    agents = {
        name: AgentDefinition(
            description=a["description"],
            prompt=a["prompt"],
            tools=a["tools"],
            model=cfg["model"],
        )
        for name, a in cfg["agents"].items()
    }
    agent_list = ", ".join(f"{n}({a['description']})" for n, a in cfg["agents"].items())
    options = ClaudeAgentOptions(
        cwd=os.getcwd(),
        model=cfg["model"],
        max_turns=cfg["max_turns"],
        max_budget_usd=cfg["budget_usd"],
        permission_mode="bypassPermissions",
        allowed_tools=["Agent", "Task", "Bash", "Read", "Write", "Edit",
                       "Glob", "Grep", "WebSearch", "WebFetch", "TodoWrite"],
        system_prompt={"type": "preset", "preset": "claude_code",
                       "append": LEAD_SYSTEM.format(agent_list=agent_list)},
        agents=agents,
    )
    prompt = cfg["task"] + "\n\n" + cfg["common"].replace("{RUN_ID}", os.environ.get("GITHUB_RUN_ID", "local"))

    result = None
    async for msg in query(prompt=prompt, options=options):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, ToolUseBlock) and block.name in ("Agent", "Task"):
                    who = block.input.get("subagent_type", "?")
                    print(f"[배정] {who}: {str(block.input.get('description', ''))[:80]}", flush=True)
                elif isinstance(block, TextBlock):
                    print(block.text[:300], flush=True)
        elif isinstance(msg, ResultMessage):
            result = msg

    if result is None:
        summary("결과 메시지 없음")
        return 1
    summary(f"## 결과\n- cost_usd: {result.total_cost_usd}\n- turns: {result.num_turns}\n"
            f"- subtype: {result.subtype}\n- is_error: {result.is_error}\n")
    summary(result.result or "")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))
