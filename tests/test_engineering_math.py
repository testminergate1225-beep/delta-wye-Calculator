"""Comprehensive automated test suite for the DELTA <-> WYE & EE Calculator Suite."""

from __future__ import annotations

import cmath
import math
import os
import sys
import tempfile
import unittest

import numpy as np

# Ensure project root is on sys.path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ee_suite.core.circuit_analysis import (
    analyze_bridge_network,
    analyze_series_parallel_with_dw,
    analyze_three_phase_network,
)
from ee_suite.core.complex_math import (
    complex_op,
    format_polar,
    format_rect,
    from_polar,
    parallel,
    parse_complex,
)
from ee_suite.core.delta_wye import delta_to_wye, wye_to_delta
from ee_suite.core.transients import extract_rlc_from_impedance, simulate_transient
from ee_suite.core.transmission_line import (
    EndNetworkConfig,
    simulate_transmission_line,
)
from ee_suite.utils.exporter import export_csv_report, export_pdf_report, export_text_report
from ee_suite.utils.session import load_session, save_session


class TestComplexMath(unittest.TestCase):
    def test_parsing_formats(self):
        self.assertAlmostEqual(parse_complex("30"), 30 + 0j)
        self.assertAlmostEqual(parse_complex("3 + j4"), 3 + 4j)
        self.assertAlmostEqual(parse_complex("10-j6"), 10 - 6j)
        self.assertAlmostEqual(parse_complex("-2.5+4.5j"), -2.5 + 4.5j)
        self.assertAlmostEqual(parse_complex("j8"), 8j)
        self.assertAlmostEqual(parse_complex("-j3.5"), -3.5j)
        self.assertAlmostEqual(parse_complex("5∠36.86989765"), 4 + 3j, places=5)
        self.assertAlmostEqual(parse_complex("10<-90°"), -10j, places=6)

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            parse_complex("")
        with self.assertRaises(ValueError):
            parse_complex("abc+jdef")
        with self.assertRaises(ZeroDivisionError):
            complex_op(3 + 4j, 0j, "/")

    def test_parallel(self):
        self.assertAlmostEqual(parallel(10 + 0j, 10 + 0j), 5 + 0j)
        self.assertAlmostEqual(parallel(10j, -5j), -10j)


class TestDeltaWye(unittest.TestCase):
    def test_balanced_resistive(self):
        res = delta_to_wye(30 + 0j, 30 + 0j, 30 + 0j, unit="Ω")
        self.assertTrue(res.is_balanced)
        self.assertTrue(res.is_resistive)
        self.assertAlmostEqual(res.za_si, 10 + 0j)
        self.assertAlmostEqual(res.zb_si, 10 + 0j)
        self.assertAlmostEqual(res.zc_si, 10 + 0j)

    def test_unbalanced_complex_round_trip(self):
        zab, zbc, zca = 12 + 9j, 15 + 12j, 18 - 6j
        r1 = delta_to_wye(zab, zbc, zca, unit="kΩ")
        self.assertFalse(r1.is_balanced)
        self.assertFalse(r1.is_resistive)
        self.assertLess(r1.round_trip_error, 1e-10)

        w = r1.wye_display
        r2 = wye_to_delta(w["Za"], w["Zb"], w["Zc"], unit="kΩ")
        d = r2.delta_display
        self.assertAlmostEqual(d["Zab"], zab, places=9)
        self.assertAlmostEqual(d["Zbc"], zbc, places=9)
        self.assertAlmostEqual(d["Zca"], zca, places=9)

    def test_singular_errors(self):
        with self.assertRaises(ZeroDivisionError):
            delta_to_wye(10j, -5j, -5j)
        with self.assertRaises(ZeroDivisionError):
            wye_to_delta(0j, 5 + 0j, 10 + 0j)


class TestCircuitAnalysis(unittest.TestCase):
    def test_bridge_against_nodal_matrix(self):
        """Cross-check Δ->Y bridge reduction against independent direct nodal matrix solver."""
        vs = 120 + 0j
        zser = 2 + 1j
        z1, z2, z3, z4, z5 = 10 + 5j, 12 + 8j, 15 - 4j, 20 + 6j, 8 + 3j
        res = analyze_bridge_network(vs, zser, z1, z2, z3, z4, z5, mode="AC", frequency_hz=60.0)

        # Direct 3-node KCL for (V_top, V_a, V_b)
        yser, y1, y2, y3, y4, y5 = [1.0 / z for z in (zser, z1, z2, z3, z4, z5)]
        Y = np.array(
            [
                [yser + y1 + y2, -y1, -y2],
                [-y1, y1 + y3 + y5, -y5],
                [-y2, -y5, y2 + y4 + y5],
            ],
            dtype=np.complex128,
        )
        rhs = np.array([vs * yser, 0, 0], dtype=np.complex128)
        v_top, v_a, v_b = np.linalg.solve(Y, rhs)
        i_src_expected = (vs - v_top) * yser
        i5_expected = (v_a - v_b) * y5

        self.assertAlmostEqual(res.source_current_a, i_src_expected, places=10)
        self.assertAlmostEqual(res.voltage_phasors["Va"], v_a, places=10)
        self.assertAlmostEqual(res.voltage_phasors["Vb"], v_b, places=10)
        self.assertAlmostEqual(res.current_phasors["I5"], i5_expected, places=10)

    def test_series_parallel_delta_identity(self):
        zab, zbc, zca = 12 + 9j, 15 + 12j, 18 - 6j
        res = analyze_series_parallel_with_dw(
            v_source=100 + 0j,
            z_series=2 + 1j,
            z_shunt=None,
            net_type="delta",
            z_a_or_ab=zab,
            z_b_or_bc=zbc,
            z_c_or_ca=zca,
        )
        z_ab_direct = parallel(zab, zbc + zca)
        self.assertAlmostEqual(res.z_eq_si, (2 + 1j) + z_ab_direct, places=10)

    def test_three_phase_unbalanced_and_pfc(self):
        res = analyze_three_phase_network(
            v_ll_rms=480.0,
            frequency_hz=60.0,
            z_line=0.5 + 1.0j,
            load_connection="delta",
            z1=24 + 18j,
            z2=30 + 15j,
            z3=20 + 25j,
            target_pf=0.95,
        )
        # 3-wire KCL: Ia + Ib + Ic == 0
        i_sum = res.current_phasors["Ia"] + res.current_phasors["Ib"] + res.current_phasors["Ic"]
        self.assertLess(abs(i_sum), 1e-10)
        # PFC capacitor brings reactive power down accurately
        self.assertGreater(res.power.c_required_f, 0.0)
        q_after = res.power.reactive_q_var - res.power.qc_required_var
        pf_after = res.power.active_p_w / math.hypot(res.power.active_p_w, q_after)
        self.assertAlmostEqual(pf_after, 0.95, places=6)


class TestTransients(unittest.TestCase):
    def test_series_rl_step_and_switching_continuity(self):
        r, l, vs = 10.0, 0.1, 100.0
        tau = l / r
        res = simulate_transient("series_rl", "step", r_ohm=r, l_henry=l, source_val=vs, t_end_s=5 * tau, n_points=501)
        idx_tau = int(np.argmin(np.abs(res.t - tau)))
        expected = (vs / r) * (1.0 - math.exp(-res.t[idx_tau] / tau))
        self.assertAlmostEqual(res.current[idx_tau], expected, places=8)
        # KVL everywhere: v_R + v_L == Vs
        self.assertLess(float(np.max(np.abs(res.primary_v + res.secondary_v - vs))), 1e-10)

        # Switching continuity test
        res_sw = simulate_transient(
            "series_rl", "switching", r_ohm=10.0, l_henry=0.1, source_val=100.0,
            t_end_s=0.05, t_switch_s=0.02, source_val_2=0.0, r_ohm_2=30.0, n_points=1000
        )
        sw_idx = int(np.searchsorted(res_sw.t, 0.02))
        self.assertAlmostEqual(res_sw.current[sw_idx], res_sw.current[sw_idx - 1], delta=0.15)

    def test_series_rlc_all_three_regimes_kvl(self):
        l, c, vs = 0.05, 10e-6, 100.0
        r_crit = 2.0 * math.sqrt(l / c)
        for r_val, expected_tag in [(20.0, "Underdamped"), (r_crit, "Critically"), (300.0, "Overdamped")]:
            res = simulate_transient("series_rlc", "step", r_ohm=r_val, l_henry=l, c_farad=c, source_val=vs)
            self.assertIn(expected_tag, res.damping_regime)
            # Exact KVL: v_C + v_L + v_R == Vs at all 800 samples!
            kvl_err = float(np.max(np.abs(res.primary_v + res.secondary_v + res.tertiary_v - vs)))
            self.assertLess(kvl_err, 1e-9)

    def test_parallel_rlc_kcl(self):
        res = simulate_transient("parallel_rlc", "step", r_ohm=100.0, l_henry=0.025, c_farad=10e-6, source_val=2.0)
        i_total = res.current + res.extra_currents["i_R(t) [A]"] + res.extra_currents["i_C(t) [A]"]
        self.assertLess(float(np.max(np.abs(i_total - 2.0))), 1e-9)

    def test_extract_rlc_from_dw_impedance(self):
        r, l, c, ct = extract_rlc_from_impedance(10 + 18.8495559j, 60.0)
        self.assertAlmostEqual(r, 10.0, places=5)
        self.assertAlmostEqual(l, 0.05, places=5)
        self.assertIsNone(c)
        self.assertEqual(ct, "series_rl")


class TestTransmissionLine(unittest.TestCase):
    def test_all_models_reciprocity_and_exact_hyperbolic(self):
        for model in ("short", "medium_pi", "medium_t", "long_exact", "long_approx"):
            res = simulate_transmission_line(
                length_km=250.0,
                frequency_hz=60.0,
                r_ohm_km=0.055,
                l_mh_km=1.05,
                c_uf_km=0.0112,
                g_us_km=0.0,
                model=model,
                vr_ll_v=230_000.0,
                load_mode="power_pf",
                pr_3ph_w=180e6,
                pf_r=0.92,
                pf_type="Lagging",
            )
            if model != "long_approx":
                self.assertAlmostEqual(res.abcd_line.det, 1.0 + 0j, places=9)
            self.assertGreater(res.bus_line_send.p_3ph_w, res.bus_line_recv.p_3ph_w)
            self.assertGreater(res.efficiency_line_pct, 80.0)
            self.assertLessEqual(res.efficiency_line_pct, 100.0)
            self.assertEqual(len(res.v_profile_kv), 200)

    def test_ferranti_effect_light_load(self):
        # Light lagging load on 400 km 500 kV line -> Ferranti voltage rise |Vr| > |Vs|
        res = simulate_transmission_line(
            length_km=400.0,
            frequency_hz=60.0,
            r_ohm_km=0.028,
            l_mh_km=0.88,
            c_uf_km=0.0132,
            model="long_exact",
            vr_ll_v=500_000.0,
            load_mode="power_pf",
            pr_3ph_w=50e6,
            pf_r=0.98,
            pf_type="Lagging",
        )
        self.assertTrue(res.ferranti_detected)
        self.assertGreater(res.bus_line_recv.v_ll_mag, res.bus_line_send.v_ll_mag)
        self.assertGreater(res.v_nl_line_ll_kv, res.bus_line_send.v_ll_mag / 1e3)

        # Leading PF load -> negative voltage regulation (VR% < 0)
        res_lead = simulate_transmission_line(
            length_km=200.0,
            frequency_hz=60.0,
            r_ohm_km=0.055,
            l_mh_km=1.05,
            c_uf_km=0.0112,
            model="long_exact",
            vr_ll_v=230_000.0,
            load_mode="power_pf",
            pr_3ph_w=150e6,
            pf_r=0.85,
            pf_type="Leading",
        )
        self.assertLess(res_lead.vr_line_pct, 0.0)

    def test_abcd_cascade_with_transformers_and_dw(self):
        send_tx = EndNetworkConfig(
            kind="transformer",
            label="Step-Up 13.8/230 kV",
            v_primary_kv=13.8,
            v_secondary_kv=230.0,
            vector_group="Δ-Y",
            phase_shift_deg=30.0,
            z_tx_ohm_line_side=1.0 + 18.0j,
        )
        recv_shunt = EndNetworkConfig(
            kind="dw_shunt",
            label="Delta Shunt Reactor",
            dw_connection="delta",
            dw_z_ohm=0 + 3600j,
        )
        res = simulate_transmission_line(
            length_km=200.0,
            frequency_hz=60.0,
            r_ohm_km=0.06,
            l_mh_km=1.1,
            c_uf_km=0.011,
            model="long_exact",
            vr_ll_v=230_000.0,
            pr_3ph_w=150e6,
            pf_r=0.9,
            send_net=send_tx,
            recv_net=recv_shunt,
        )
        # Verify cascaded matrix produces IDENTICAL (V_src, I_src) to bus-by-bus stepping
        v_chk, i_chk = res.abcd_total.apply(res.bus_load.v_ph, res.bus_load.i_line)
        self.assertAlmostEqual(v_chk, res.bus_source.v_ph, places=6)
        self.assertAlmostEqual(i_chk, res.bus_source.i_line, places=6)
        # Source voltage should be stepped down to generator bus range (~13.8 kV nominal + drop compensation)
        self.assertGreater(res.bus_source.v_ll_mag / 1e3, 12.0)
        self.assertLess(res.bus_source.v_ll_mag / 1e3, 18.0)
        # Verify active power loss consistency across cascaded system
        self.assertAlmostEqual(
            res.bus_source.p_3ph_w - res.bus_load.p_3ph_w,
            res.p_loss_total_w,
            places=3,
        )


class TestSessionAndExporters(unittest.TestCase):
    def test_session_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            sp = os.path.join(tmp, "test.dwproj")
            save_session(sp, {"theme": "dark", "val": 42})
            loaded = load_session(sp)
            self.assertEqual(loaded["val"], 42)

            tp = os.path.join(tmp, "report.txt")
            export_text_report(tp, "Test Report", "Line 1\nLine 2")
            self.assertTrue(os.path.getsize(tp) > 20)

            cp = os.path.join(tmp, "report.csv")
            export_csv_report(cp, [("Section A", [("V_S", "245 kV", "∠12°")])])
            self.assertTrue(os.path.getsize(cp) > 20)

            pp = os.path.join(tmp, "report.pdf")
            export_pdf_report(pp, "PDF Test", [("V_S", "245 kV", "∠12°")], "Step 1\nStep 2")
            with open(pp, "rb") as fh:
                self.assertEqual(fh.read(5), b"%PDF-")


class TestGUISmoke(unittest.TestCase):
    def test_full_gui_lifecycle(self):
        import matplotlib
        matplotlib.use("Agg")
        import tkinter as tk
        from ee_suite.ui.app import EESuiteApplication

        root = tk.Tk()
        root.withdraw()
        try:
            app = EESuiteApplication(root)
            root.update_idletasks()

            # Exercise cross-tab send bridges
            app.tab_dw.compute(silent=False)
            self.assertIsNotNone(app.tab_dw.latest_result)
            app._send_dw_to_circuit(app.tab_dw.latest_result)
            app._send_dw_to_transient(app.tab_dw.latest_result)
            app._send_dw_to_txline(app.tab_dw.latest_result)

            # Exercise theme toggle dark -> light -> dark
            app.toggle_theme()
            self.assertEqual(app.theme_name, "light")
            app.toggle_theme()
            self.assertEqual(app.theme_name, "dark")

            # Exercise PDF export with embedded Matplotlib plot from Transmission Line tab
            with tempfile.TemporaryDirectory() as tmp:
                title, rows, steps, figs = app.tab_txline.get_export_data()
                pp = os.path.join(tmp, "tx_report.pdf")
                export_pdf_report(pp, title, rows, steps, figures=figs)
                self.assertGreater(os.path.getsize(pp), 10_000)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
