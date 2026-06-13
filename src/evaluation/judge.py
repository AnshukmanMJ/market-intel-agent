from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from src.config import settings
from src.graph.graph_builder import run_query

log = structlog.get_logger()

JUDGE_PROMPT = """You are an expert evaluator of competitive intelligence reports.
Score the following report on five dimensions (0-10 each):

1. factual_accuracy: Are claims precise and backed by evidence?
2. completeness: Does the report address all research dimensions?
3. actionability: Are there clear strategic insights and recommendations?
4. citation_quality: Are sources cited and verifiable?
5. clarity: Is the report well-structured and readable?

Respond ONLY in JSON with no markdown:
{"factual_accuracy": 0, "completeness": 0, "actionability": 0, "citation_quality": 0, "clarity": 0, "overall_notes": "one paragraph"}
"""


async def judge_report(report: str) -> dict[str, float | str]:
    llm = ChatOpenAI(
        model=settings.guardrails_model,
        api_key=settings.openrouter_api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=512,
    )
    messages = [
        SystemMessage(content=JUDGE_PROMPT),
        HumanMessage(content=report[:4000]),
    ]
    response = await llm.ainvoke(messages)
    raw = str(response.content).strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw)


async def run_suite(suite_path: Path) -> None:
    with suite_path.open() as f:
        test_cases = json.load(f)

    results = []
    for case in test_cases:
        log.info("judge.running_case", company=case["target_company"])
        state = await run_query(
            query=case["query"],
            target_company=case["target_company"],
            research_scope=case.get("research_scope", ["competitors", "news"]),
        )
        if state["final_report"]:
            scores = await judge_report(state["final_report"])
            results.append({"case": case["target_company"], "scores": scores, "status": state["status"]})
            log.info("judge.case_scored", company=case["target_company"], scores=scores)
        else:
            results.append({"case": case["target_company"], "status": state["status"], "scores": None})

    passed = sum(
        1 for r in results
        if r["scores"] and sum(
            r["scores"][k] for k in ["factual_accuracy", "completeness", "actionability"]
            if isinstance(r["scores"].get(k), (int, float))
        ) / 3 >= 7
    )
    print(f"\nSuite complete: {passed}/{len(results)} cases scored ≥7/10 average")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, help="Path to test_cases.json")
    args = parser.parse_args()
    asyncio.run(run_suite(Path(args.suite)))
