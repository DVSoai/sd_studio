import unittest
from gpu_monitor import busiest_engine


class GpuTests(unittest.TestCase):
    def test_sum_processes_per_engine_only(self):
        samples = [
            ("pid_11_luid_0x0_0x1_phys_0_eng_0_engtype_3D", 10.5),
            ("pid_12_luid_0x0_0x1_phys_0_eng_0_engtype_3D", 14.1),
            ("pid_11_luid_0x0_0x2_phys_0_eng_0_engtype_3D", 20.0),
            ("pid_12_luid_0x0_0x1_phys_0_eng_1_engtype_Copy", 17.0),
        ]
        self.assertEqual(busiest_engine(samples), 25)

    def test_idle_unavailable_and_overflow(self):
        self.assertEqual(busiest_engine([("engine", 0)]), 0)
        self.assertIsNone(busiest_engine([]))
        self.assertEqual(busiest_engine([("engine", 101)]), 100)


if __name__ == "__main__":
    unittest.main()
