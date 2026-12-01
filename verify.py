import unittest
from fastapi.testclient import TestClient
from app import app, load_sample
from engine import evaluate, first_match

class PolicyRegressionTests(unittest.TestCase):
    def setUp(self):
        self.data = load_sample()

    def test_sample_distinguishes_two_regression_types(self):
        result = evaluate(self.data)
        self.assertEqual(result["decision"], "退回变更")
        self.assertEqual(result["metrics"], {"通过": 1, "已纠正": 1,
            "业务误拦": 1, "隔离回归": 1, "历史偏差": 1})

    def test_first_match_wins(self):
        self.assertEqual(first_match(self.data["after"], self.data["contracts"][0]), ("deny", "NEW-DENY"))
        self.data["after"][0], self.data["after"][2] = self.data["after"][2], self.data["after"][0]
        self.assertEqual(evaluate(self.data)["rows"][0]["状态"], "通过")

    def test_implicit_deny(self):
        self.assertEqual(first_match([], self.data["contracts"][0]), ("deny", "默认拒绝"))

    def test_prior_deviation_is_not_new_regression(self):
        self.data["after"] = self.data["before"]
        result = evaluate(self.data)
        self.assertEqual(result["decision"], "交人工复核")
        self.assertEqual(result["metrics"]["业务误拦"], 0)
        self.assertEqual(result["metrics"]["历史偏差"], 2)

    def test_fixed_change_passes(self):
        self.data["after"] = [self.data["before"][0], self.data["after"][-1],
                              {"id": "PRINT", "from": "员工", "to": "平台",
                               "service": "打印", "action": "allow"}]
        self.assertEqual(evaluate(self.data)["decision"], "样例验收通过")

    def test_bad_contract_and_http(self):
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/evaluate", json=self.data).status_code, 200)
            self.data["contracts"][0]["to"] = "未登记区域"
            self.assertEqual(client.post("/api/evaluate", json=self.data).status_code, 422)

if __name__ == "__main__":
    unittest.main(verbosity=2)
