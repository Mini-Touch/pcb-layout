"""Unit tests (valid cases + counterexamples) for tiered hard gates in check_layout.py."""

import json
import tempfile
import unittest
from pathlib import Path

import check_layout as cl


class TestCheckLayoutGates(unittest.TestCase):
    def test_routing_role_parity_valid_and_counterexample(self):
        parts = {
            'C6': {'RoutingRole': 'CAP_HF_BYPASS'},
            'C23': {'RoutingRole': 'CAP_LDO_BYPASS'},
            'U1': {'RoutingRole': ''},
        }
        self.assertEqual(cl.check_routing_role_parity(parts, {'C6': 'CAP_HF_BYPASS', 'C23': 'CAP_LDO_BYPASS'}), [])
        errs = cl.check_routing_role_parity(parts, {'C6': 'CAP_HF_BYPASS', 'C23': 'CAP_HF_BYPASS', 'X1': 'ESD_CLAMP'})
        self.assertEqual(len(errs), 2)
        self.assertTrue(any('C23 RoutingRole mismatch' in e for e in errs))
        self.assertTrue(any('X1' in e for e in errs))

    def test_distance_rules_physics_vs_wide_connector(self):
        c6 = {'RoutingRole': 'CAP_HF_BYPASS', 'Priority': 'critical', 'PlaceRule': 'Place at U1 pin 2', 'MaxDist_mm': ''}
        self.assertEqual(cl.evaluate_distance_rule(c6, 0, 1, 'U1.2', 2.72, '+3V3', False)[2], 'PASS')
        self.assertEqual(cl.evaluate_distance_rule(c6, 0, 1, 'U1.2', 7.47, '+3V3', False)[2], 'FAIL')

        c8 = {'RoutingRole': 'CAP_ADC_RESERVOIR', 'Priority': 'high', 'PlaceRule': 'Place close to U1 GPIO1', 'MaxDist_mm': ''}
        self.assertEqual(cl.evaluate_distance_rule(c8, 0, 2, 'U1.39', 28.58, '/BAT_ADC', False)[2], 'FAIL')
        self.assertEqual(cl.evaluate_distance_rule(c8, 0, 2, 'U1.39', 3.48, '/BAT_ADC', False)[2], 'PASS')
        # Passive divider anchor R11.2 is not forced to <= 6 mm when capacitor belongs at MCU pin
        self.assertEqual(cl.evaluate_distance_rule(c8, 1, 2, 'R11.2', 26.05, '/BAT_ADC', False)[2], '-')

        # Wide connector (>= 20 pads) is WARN/advisory rather than false FAIL
        c10 = {'RoutingRole': 'CAP_HF_BYPASS', 'Priority': 'high', 'PlaceRule': 'Near J2 pin 2', 'MaxDist_mm': ''}
        self.assertEqual(cl.evaluate_distance_rule(c10, 0, 1, 'J2.2', 17.34, '/VCOM', True)[2], '-')

        # Explicit MaxDist_mm overrides defaults and supports '-' exemption per anchor
        c5 = {'RoutingRole': 'CAP_LOCAL_BULK', 'Priority': 'critical', 'PlaceRule': '', 'MaxDist_mm': '3.0|-'}
        self.assertEqual(cl.evaluate_distance_rule(c5, 0, 2, 'U1.2', 2.52, '+3V3', False)[2], 'PASS')
        self.assertEqual(cl.evaluate_distance_rule(c5, 0, 2, 'U1.2', 5.13, '+3V3', False)[2], 'FAIL')
        self.assertEqual(cl.evaluate_distance_rule(c5, 1, 2, 'U1.1', 4.73, 'GND', False)[2], '-')

    def test_bypass_ordering_valid_and_counterexample(self):
        good = {
            'U1.2': [
                {'ref': 'C6', 'role': 'CAP_HF_BYPASS', 'value': '100nF 16V', 'cap_nf': 100.0, 'dist_mm': 2.72, 'net': '+3V3'},
                {'ref': 'C5', 'role': 'CAP_LOCAL_BULK', 'value': '22uF 10V', 'cap_nf': 22000.0, 'dist_mm': 2.52, 'net': '+3V3'},
            ]
        }
        self.assertEqual(cl.evaluate_bypass_ordering(good, tol_mm=0.5), [])

        bad = {
            'U1.2': [
                {'ref': 'C6', 'role': 'CAP_HF_BYPASS', 'value': '100nF 16V', 'cap_nf': 100.0, 'dist_mm': 7.47, 'net': '+3V3'},
                {'ref': 'C5', 'role': 'CAP_LOCAL_BULK', 'value': '22uF 10V', 'cap_nf': 22000.0, 'dist_mm': 5.13, 'net': '+3V3'},
            ]
        }
        issues = cl.evaluate_bypass_ordering(bad, tol_mm=0.5)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0][0], 'BYPASS_ORDER:U1.2')

    def test_project_rule_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            pcb = Path(td) / 'board.kicad_pcb'
            pro = Path(td) / 'board.kicad_pro'
            pcb.write_text('(kicad_pcb)', encoding='utf-8')
            pro.write_text(json.dumps({
                'board': {'design_settings': {'rule_severities': {
                    'silk_overlap': 'ignore',
                    'silk_over_copper': 'warning',
                    'clearance': 'error',
                }}}
            }), encoding='utf-8')
            self.assertEqual(cl.audit_project_rules(pcb), ['silk_overlap'])

            pro.write_text(json.dumps({
                'board': {'design_settings': {'rule_severities': {
                    'silk_overlap': 'warning',
                    'silk_over_copper': 'warning',
                    'silk_edge_clearance': 'warning',
                }}}
            }), encoding='utf-8')
            self.assertEqual(cl.audit_project_rules(pcb), [])

    def test_critical_net_detection(self):
        self.assertTrue(cl.is_critical_net('/USB_DP'))
        self.assertTrue(cl.is_critical_net('/USB_DM'))
        self.assertTrue(cl.is_critical_net('Net-(U3-SW)'))
        self.assertTrue(cl.is_critical_net('/EPD_SWH'))
        self.assertTrue(cl.is_critical_net('/BUCK_SW'))
        # Slow MOSFET-switched nets should not false-positive
        self.assertFalse(cl.is_critical_net('/VBAT_SW'))
        self.assertFalse(cl.is_critical_net('/BTN_SW'))


if __name__ == '__main__':
    unittest.main()
