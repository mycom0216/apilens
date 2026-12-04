# ApiLens

OpenAPI 명세 질의 RAG — **명세 원문 인용 + 근거 없으면 기권**. Python 표준 라이브러리만 사용합니다.

## 실행
```powershell
cd apilens
$env:PYTHONPATH = "src"
python -m apilens ask "주문을 취소할 수 있는 조건은?"
python -m apilens eval     # 골든셋 평가
python -m apilens serve    # http://127.0.0.1:8000
python -m unittest discover -s tests
```

설치 후에는 `python -m pip install .`을 실행하고, 다른 디렉터리에서도 `apilens eval`로 내장 예제의 평가를 실행할 수 있습니다.

## 구조
```
specs/           가상 OpenAPI 명세 2개 (orders.json, payments.json)
src/apilens/     chunker · bm25 · rag · evaluate · cli · server
eval/golden.json 골든셋 (답변 13 + 기권 4)
docs/            요구사항 분석서·명세서, 데이터 정의서, 개발일정표, 포트폴리오, 순서도
```

## 동작
질문 → 토큰화(어미·조사 제거 + 한글 bigram) → BM25 상위 3 청크 → IDF 가중 커버리지 검사(미달 시 기권) → 겹침 문장 추출 → `파일:METHOD /path` 인용과 함께 답변.

## 현재 평가 (가상 명세, 회귀 방지용)
hit@1 1.00 · hit@3 1.00 · 오기권 0.00 · 기권 정확도 1.00 (기권 임계값 여유가 작음 — 포트폴리오 참고)

문서는 [docs/](docs/) 참고.
