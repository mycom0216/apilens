import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from apilens.bm25 import tokenize
from apilens.chunker import load_spec
from apilens.evaluate import run_eval
from apilens.rag import ApiLens

SPECS = Path(__file__).resolve().parents[1] / "specs"


class TestApiLens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lens = ApiLens.from_dir()

    def test_tokenize_strips_endings_and_josa(self):
        self.assertEqual(tokenize("주문을"), ["주문"])
        self.assertIn("idempotency-key", tokenize("Idempotency-Key 헤더"))
        self.assertNotIn("어떤", tokenize("어떤 에러가 오나요"))

    def test_chunker_kinds_and_ids(self):
        chunks = load_spec(SPECS / "orders.json")
        ids = {c.id for c in chunks}
        self.assertIn("orders.json:POST /orders/{orderId}/cancel", ids)
        self.assertIn("orders.json:schema OrderCreate", ids)
        self.assertIn("orders.json:error OUT_OF_STOCK", ids)
        self.assertEqual({c.kind for c in chunks}, {"endpoint", "schema", "error"})

    def test_answer_cites_endpoint(self):
        a = self.lens.ask("주문을 취소할 수 있는 조건은?")
        self.assertFalse(a.abstained)
        self.assertEqual(a.citations[0].chunk_id, "orders.json:POST /orders/{orderId}/cancel")
        self.assertIn(a.citations[0].chunk_id, a.text)

    # 근거가 없는 질문에 가짜 답이나 무관한 링크를 돌려주지 않는지, 검색이 성공하는 사례와 별도로 확인한다.
    def test_abstains_out_of_scope(self):
        self.assertTrue(self.lens.ask("점심 메뉴 추천해줘").abstained)
        self.assertTrue(self.lens.ask("GraphQL 쿼리를 지원하나요?").abstained)

    def test_golden_quality_gate(self):
        r = run_eval(self.lens)
        self.assertGreaterEqual(r["hit@3"], 0.9, r["misses"])
        self.assertLessEqual(r["false_abstain_rate"], 0.1)
        self.assertGreaterEqual(r["abstain_accuracy"], 0.75)


if __name__ == "__main__":
    unittest.main()
