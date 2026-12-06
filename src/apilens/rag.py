"""검색 -> 근거 문장 추출 -> 인용 포함 답변. 근거가 약하면 기권한다."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .bm25 import BM25, tokenize
from .chunker import Chunk, load_chunks

# The wheel includes resources alongside the module; source checkouts
# keep the original dataset location.
_bundled_corpus = Path(__file__).resolve().parent / "_specs"
DEFAULT_SPECS = _bundled_corpus if _bundled_corpus.is_dir() else Path(__file__).resolve().parents[2] / "specs"
ABSTAIN_MSG = "로드된 OpenAPI 명세에서 근거를 찾지 못했습니다. API 문서 담당자에게 문의하세요."


@dataclass
class Citation:
    chunk_id: str
    kind: str
    score: float


@dataclass
class Answer:
    question: str
    abstained: bool
    text: str
    coverage: float
    citations: list[Citation] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class ApiLens:
    def __init__(self, chunks: list[Chunk], min_coverage: float = 0.3, top_k: int = 3):
        self.chunks, self.min_coverage, self.top_k = chunks, min_coverage, top_k
        self.index = BM25([f"{c.id} {c.title} {c.text}" for c in chunks])

    @classmethod
    def from_dir(cls, path: str | Path = DEFAULT_SPECS, **kw) -> "ApiLens":
        return cls(load_chunks(path), **kw)

    # BM25의 순위는 후보끼리의 상대적인 유사도이고, coverage는 질문의 고유 토큰 중 해당 후보가 얼마나 설명하는지 따로 잰다. 드문 단어의 일치는 IDF로 더 크게 반영한다.
    def _coverage(self, q_tokens: list[str], chunk_idx: int) -> float:
        """질의 용어 중 청크가 덮는 IDF 가중 비율. 명세에 없는 용어는 미충족으로 계산."""
        uniq = set(q_tokens)
        total = sum(self.index.idf(t) for t in uniq)
        hit = sum(self.index.idf(t) for t in uniq if t in self.index.tf[chunk_idx])
        return hit / total if total else 0.0

    # 검색 결과가 있다는 이유만으로 답하지 않는다. 최고 후보의 coverage가 기준 미만이면 기권하고, 통과했을 때만 인용 목록과 추출형 답변을 만든다.
    def ask(self, question: str) -> Answer:
        hits = self.index.search(question, self.top_k)
        if not hits:
            return Answer(question, True, ABSTAIN_MSG, 0.0)
        q = tokenize(question)
        cov = self._coverage(q, hits[0][0])
        if cov < self.min_coverage:
            return Answer(question, True, ABSTAIN_MSG, round(cov, 3))
        cites = [Citation(self.chunks[i].id, self.chunks[i].kind, round(s, 3)) for i, s in hits]
        return Answer(question, False, self._compose(q, hits[:2]), round(cov, 3), cites)

    # 후보 청크에서 질의와 공통 단어가 많은 문장을 고르고, 골라낸 문장을 문서 순서로 다시 배열한다. 임의로 새 문장을 생성하지 않는 방식이다.
    # 검색된 청크가 적절한지는 앞 단계에서 판단하고, 여기서는 반환 문장을 조립합니다.
    # 질문의 주제와 같은 문서라도 세부 조건을 담은 문장이 빠질 수 있으므로 문장과 인용 위치를 함께 읽으세요.
    def _compose(self, q: list[str], hits: list[tuple[int, float]]) -> str:
        qs, parts = set(q), []
        for i, _ in hits:
            c = self.chunks[i]
            cand = [(len(qs & set(tokenize(l))), n, l.strip())
                    for n, l in enumerate(c.text.splitlines()) if l.strip()]
            top = sorted(cand, key=lambda x: (-x[0], x[1]))[:3]
            picked = [l for ov, _, l in sorted(top, key=lambda x: x[1]) if ov > 0]
            if picked:
                parts.append(f"[{c.id}]\n" + "\n".join(picked))
        return "\n\n".join(parts) or ABSTAIN_MSG
