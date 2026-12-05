"""의존성 없는 BM25. 한글은 어미/조사 제거 후 글자 bigram으로 처리한다."""
from __future__ import annotations
import math
import re
from collections import Counter

_TOKEN = re.compile(r"[A-Za-z0-9_\-.]+|[가-힣]+")
_ENDING = re.compile(r"(인가요|한가요|하나요|되나요|있나요|할까요|나요|가요|까요|죠|요)$")
_JOSA = re.compile(r"(에서|으로|은|는|이|가|을|를|에|의|도|로|와|과)$")

# 질문 어미/의문사 성격이라 검색 변별력이 없는 토큰
STOP = frozenset(
    "어떻 떻게 어떤 하나 되면 있으 으면 알려 려줘 얼마 며칠 안에 먼저 해야 무엇 엇이 이었 "
    "있나 까지 개까 하면 하는 대해 어디 어느 무슨 몇 뭘 뭐 수가 할까 해줘 주세 세요".split()
)


# 공백 기준 단어만 사용하면 한국어에 조사가 붙었을 때 같은 검색어가 다르게 보일 수 있다. 이 함수는 일부 접미 표현을 다듬고 인접한 두 글자 단위를 만들며, 형태소 전체를 분석하는 모델은 아니다.
def _hangul_tokens(run: str) -> list[str]:
    if len(run) >= 3:
        run = _ENDING.sub("", run) or run
    if len(run) >= 3:
        run = _JOSA.sub("", run) or run
    return [run] if len(run) == 1 else [run[i:i + 2] for i in range(len(run) - 1)]


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for m in _TOKEN.findall(text.lower()):
        if "가" <= m[0] <= "힣":
            out.extend(_hangul_tokens(m))
        else:
            out.append(m)
    return [t for t in out if t not in STOP]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenize(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(docs)) if docs else 0.0
        self.n = len(docs)
        df: Counter = Counter()
        for c in self.tf:
            df.update(c.keys())
        self.df = df

    def idf(self, term: str) -> float:
        # 인덱스에 없는 용어(df=0)는 가장 희귀한 용어로 취급한다.
        d = self.df.get(term, 0)
        return math.log(1 + (self.n - d + 0.5) / (d + 0.5))

    # 검색어가 문서에 여러 번 나오는 정도와 전체 문서에서 그 말이 얼마나 흔한지를 함께 반영한다. 문서 길이를 보정해 긴 문서가 단어 수만으로 유리하지 않도록 한다.
    def score(self, q_tokens: list[str], i: int) -> float:
        s, tf, dl = 0.0, self.tf[i], self.len[i]
        for t in set(q_tokens):
            f = tf.get(t, 0)
            if f:
                s += self.idf(t) * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * dl / self.avg))
        return s

    def search(self, query: str, k: int = 3) -> list[tuple[int, float]]:
        q = tokenize(query)
        ranked = sorted(((i, self.score(q, i)) for i in range(self.n)),
                        key=lambda x: -x[1])
        return [r for r in ranked[:k] if r[1] > 0]
