"""골든셋 평가: hit@1/hit@3(정답 청크), 기권 정확도, 오기권율."""
from __future__ import annotations
import json
from pathlib import Path

from .rag import ApiLens

_bundled_golden = Path(__file__).resolve().parent / "_eval" / "golden.json"
DEFAULT_GOLDEN = _bundled_golden if _bundled_golden.is_file() else Path(__file__).resolve().parents[2] / "eval" / "golden.json"


# 답할 수 있는 질문의 근거 적중과 근거 없는 질문에 대한 기권을 따로 계산한다. 둘을 나누면 모든 질문에 답하거나 모든 질문을 거절해서 점수가 좋아 보이는 경우를 구분할 수 있다.
def run_eval(lens: ApiLens, golden_path: str | Path = DEFAULT_GOLDEN) -> dict:
    items = json.loads(Path(golden_path).read_text(encoding="utf-8"))
    ans = [i for i in items if i["expect"]]
    una = [i for i in items if not i["expect"]]
    h1 = h3 = false_abstain = correct_abstain = 0
    misses = []
    for it in ans:
        a = lens.ask(it["question"])
        ids = [c.chunk_id for c in a.citations]
        if a.abstained:
            false_abstain += 1
        if ids[:1] and ids[0] in it["expect"]:
            h1 += 1
        if any(i in it["expect"] for i in ids[:3]):
            h3 += 1
        else:
            misses.append(it["question"])
    for it in una:
        if lens.ask(it["question"]).abstained:
            correct_abstain += 1
    n = max(len(ans), 1)
    return {
        "answerable": len(ans), "unanswerable": len(una),
        "hit@1": round(h1 / n, 3),
        "hit@3": round(h3 / n, 3),
        "false_abstain_rate": round(false_abstain / n, 3),
        "abstain_accuracy": round(correct_abstain / max(len(una), 1), 3),
        "misses": misses,
    }
