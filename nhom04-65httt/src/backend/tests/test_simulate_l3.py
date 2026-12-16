"""Kiểm thử L3 giả lập (crm/simulate_l3.py): đọc file quyết định và sinh lịch sử trạng thái, không cần CSDL."""
import unittest
from datetime import datetime, timedelta, timezone

from crm import simulate_l3 as sim

REF_END = datetime(2026, 12, 15, 18, 0, tzinfo=timezone(timedelta(hours=7)))


class SimulateL3Test(unittest.TestCase):
    def test_csv_hop_le(self):
        decisions = sim.read_decisions(sim.CSV_PATH)
        self.assertGreaterEqual(len(decisions), 40)
        self.assertEqual(len({d.poster_key for d in decisions}), len(decisions), "trùng poster_key")
        self.assertTrue(all(d.reason for d in decisions), "mỗi quyết định phải có lý do")
        verified = [d for d in decisions if d.group in sim.GROUPS]
        self.assertTrue(40 <= len(verified) <= 70, len(verified))

    def test_lich_su_trang_thai(self):
        decisions = [sim.Decision(1, "chinh_chu", "x"), sim.Decision(2, "moi_gioi", "x"),
                     sim.Decision(3, "van_hanh_mini", "x"), sim.Decision(4, sim.SKIP, "x")] * 10
        decisions = [sim.Decision(i, d.group, d.reason) for i, d in enumerate(decisions)]
        steps = sim.plan_steps(decisions, REF_END)
        self.assertEqual(steps, sim.plan_steps(decisions, REF_END), "seed cố định phải ra cùng kết quả")
        by_lead = {}
        for s in steps:
            by_lead.setdefault(s["lead"], []).append(s)
        for d in decisions:
            path = by_lead[f"SIM-{d.poster_key}"]
            codes = [s["to"] for s in path]
            self.assertEqual(codes[0], "moi")
            self.assertIsNone(path[0]["from"])
            self.assertTrue(all(a["at"] < b["at"] for a, b in zip(path, path[1:])), "thời điểm phải tăng dần")
            self.assertTrue(all(s["at"] <= REF_END for s in path))
            self.assertTrue(all(REF_END - s["at"] <= timedelta(weeks=sim.WEEKS) for s in path))
            self.assertTrue(all(b["from"] == a["to"] for a, b in zip(path, path[1:])))
            if d.group == sim.SKIP:
                self.assertNotIn("xac_minh_chinh_chu", codes)
                self.assertNotIn("loai_moi_gioi", codes)
            elif d.group == "chinh_chu" and len(codes) >= 3:
                self.assertEqual(codes[2], "xac_minh_chinh_chu")
            elif len(codes) >= 3:
                self.assertEqual(codes, ["moi", "dang_lien_he", "loai_moi_gioi"])
        self.assertEqual({s["broker"] for s in steps}, {uid for uid, _ in sim.BROKERS})
        self.assertTrue(all(s["lead"].startswith(sim.PREFIX) and s["broker"].startswith(sim.PREFIX) for s in steps))


if __name__ == "__main__":
    unittest.main()
