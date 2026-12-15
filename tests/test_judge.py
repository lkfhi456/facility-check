import datetime as dt
import unittest

from checker.criteria import load
from checker.forms import MOLD, MOTOR, INSULATION
from checker.judge import Record, judge, judge_single
from tests.helpers import CRIT

C = load(CRIT)


def mold(**kw):
    v = dict(MOLD.normal_example)
    v.update(kw)
    return v


def ids(fs):
    return {f.rule_id for f in fs}


class Boundary(unittest.TestCase):
    def test_normal_example_clean(self):
        for form in (MOLD, MOTOR, INSULATION):
            self.assertEqual(judge_single(form, dict(form.normal_example), C), [], form.key)

    def test_upper_limit_strict(self):
        # 주의 120 '초과' → 120.0은 정상, 120.1은 주의, 130.1은 이상
        v = {"권선온도 U(℃)": 120, "권선온도 V(℃)": 118, "권선온도 W(℃)": 119, "냉각팬": "운전"}
        self.assertNotIn("mold_temp", ids(judge_single(MOLD, mold(**v), C)))
        v["권선온도 U(℃)"] = 120.1
        f = [f for f in judge_single(MOLD, mold(**v), C) if f.rule_id == "mold_temp"]
        self.assertEqual(f[0].level, "주의")
        v["권선온도 U(℃)"] = 130.1
        f = [f for f in judge_single(MOLD, mold(**v), C) if f.rule_id == "mold_temp"]
        self.assertEqual(f[0].level, "이상")

    def test_lower_voltage(self):
        self.assertIn("mold_v_low", ids(judge_single(MOLD, mold(**{"2차전압 R-S(V)": 355}), C)))
        self.assertNotIn("mold_v_low", ids(judge_single(MOLD, mold(**{"2차전압 R-S(V)": 361}), C)))

    def test_fan_condition(self):
        hot = {"권선온도 U(℃)": 95, "권선온도 V(℃)": 96, "권선온도 W(℃)": 95}
        self.assertIn("mold_fan", ids(judge_single(MOLD, mold(**hot, 냉각팬="정지"), C)))
        self.assertNotIn("mold_fan", ids(judge_single(MOLD, mold(**hot, 냉각팬="운전"), C)))

    def test_text_in_number_cell(self):
        fs = judge_single(MOLD, mold(**{"권선온도 U(℃)": "칠십"}), C)
        self.assertIn("_format", ids(fs))

    def test_abnormal_example_flags(self):
        for form in (MOLD, MOTOR, INSULATION):
            fs = judge_single(form, dict(form.abnormal_example), C)
            self.assertTrue(any(f.level == "이상" for f in fs), form.key)

    def test_stopped_motor_excluded(self):
        v = dict(MOTOR.normal_example)
        v.update({"운전상태": "정지", "전류 R(A)": 0, "전류 S(A)": 0, "전류 T(A)": 3, "베어링온도 부하측(℃)": 12,
                  "주위온도(℃)": 20})
        self.assertEqual(judge_single(MOTOR, v, C), [])


class Trend(unittest.TestCase):
    def recs(self, temps, amb=20.0):
        out = []
        for i, t in enumerate(temps):
            v = mold(**{"권선온도 U(℃)": t, "권선온도 V(℃)": t, "권선온도 W(℃)": t, "주위온도(℃)": amb, "냉각팬": "운전"})
            out.append(Record(MOLD, "t.xlsx", None, "s", i + 2, dt.date(2026, 11, 1) + dt.timedelta(i), "TR-9", v))
        return out

    def test_rising_new_high_flags(self):
        temps = [60] * 10 + [62, 66, 70, 74, 78, 82]
        self.assertIn("mold_trend", ids(judge(self.recs(temps), C)))

    def test_rising_but_not_new_high(self):
        # 앞서 더 높았던 값이 있으면 (주말 뒤 회복) 추세로 보지 않음
        temps = [60, 90, 60, 60, 60, 60, 60, 61, 64, 67, 70, 73, 76]
        self.assertNotIn("mold_trend", ids(judge(self.recs(temps), C)))

    def test_consecutive_days_grouped(self):
        temps = [70] * 5 + [125, 126, 127] + [70] * 3
        fs = [f for f in judge(self.recs(temps), C) if f.rule_id == "mold_temp"]
        self.assertEqual(len(fs), 1)
        self.assertEqual(fs[0].days, 3)


if __name__ == "__main__":
    unittest.main()
