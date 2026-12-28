"""Local mode proposals remain distinct from explicitly shared legal issues."""
import unittest

from expansion_catalog import CATALOG, CORRECTIONS, REASONS, project


class ExpansionCatalog(unittest.TestCase):
    def test_local_issues_never_join_on_text_or_input_names(self):
        statement = 'An applicant may file the form.'
        first = project('R1L1', statement)
        second = project('R1L2', statement)
        self.assertEqual(first[0], 'permit')
        self.assertEqual(first[2], 'may')
        self.assertNotEqual(first[1], second[1])
        self.assertRegex(first[1], r'^r1l1\.[a-z][a-z0-9_]*$')

    def test_direction_and_priority_of_cues(self):
        for effect, expected in (
            ('This person may not file the form.', 'forbid'),
            ('This person is not required to file the form.', 'exempt'),
            ('The authority must publish notice.', 'duty'),
            ('The employee is entitled to compensation.', 'right'),
            ('אין לשלם את הגמלה.', 'forbid'),
            ('העובד אינו זכאי לפיצויים.', 'deny'),
            ('ההוראה אינה חלה על הרכב.', 'excludes'),
            ('הרשות אינה רשאית לבטל את האישור.', 'forbid'),
            ('הפעולה אינה מותרת.', 'forbid'),
            ('הנהג לא מילא את חובת הדיווח.', 'holds'),
            ('The notice was late. It must arrive earlier.', 'holds'),
            ('The deadline is 1 May 2018.', 'holds'),
        ):
            with self.subTest(effect=effect):
                mode, atom, _ = project('R1L1', effect)
                self.assertEqual(mode, expected)
                self.assertRegex(atom, r'^r1l1\.[a-z][a-z0-9_]*$')

    def test_reviewed_modes_follow_the_scoped_predicate(self):
        # A permission in the text can describe a limit crossed by the tested
        # action. A relative clause with "may" need not confer a permission.
        for key, claim, cue, expected, reason in (
            ('R3099039L1083', 'A court may order up to 120 days.', 'permit', 'excludes', '120 days'),
            ('R3102746L2463', 'The authority may give a temporary licence.', 'permit', 'excludes', 'six-month'),
            ('R3102746L475', 'Driving a vehicle that may endanger users is prohibited.',
             'permit', 'forbid', 'blocks'),
            ('R3022225L119', 'A course that may prevent competition is a restrictive arrangement.',
             'permit', 'holds', 'classification'),
            ('R2933946L369', 'A plea that a design was not eligible is a defence.',
             'deny', 'holds', 'defence'),
            ('R2935710L83', 'בעל הרכב הוא החייב בתשלום האגרה בעד הנסיעה.',
             'holds', 'duty', 'payment'),
        ):
            with self.subTest(key=key):
                mode, atom, basis = project(key, claim)
                self.assertEqual(mode, expected)
                self.assertIn(reason, basis)
                self.assertTrue(atom.startswith(key.lower()+'.'))
                self.assertEqual(project('R1L1', claim)[0], cue)

    def test_reviewed_keys_have_their_own_local_issue(self):
        lines = (CATALOG / 'expansion.tsv').read_text(encoding='utf-8').splitlines()[1:]
        rows = {key:(mode, atom) for key,mode,atom in (line.split('\t') for line in lines)}
        self.assertEqual(len(lines), len(rows))
        self.assertEqual(len(REASONS), 151)
        for key, reason in REASONS.items():
            with self.subTest(key=key):
                mode, atom = rows[key]
                self.assertEqual(mode, CORRECTIONS[key])
                self.assertTrue(reason.strip())
                self.assertTrue(atom.startswith(key.lower()+'.'))

    def test_overrides_are_scoped_to_the_source_section(self):
        # Risk in a subordinate clause precedes the actual duty.
        effect = ('A measurement or sample whose results may be classified must '
                  'be performed in a classified lab approved by the Director.')
        mode, _, basis = project('R3085783L1846', effect)
        self.assertEqual(mode, 'duty')
        self.assertIn('override', basis)
        self.assertEqual(project('R1L1', effect)[0], 'permit')


if __name__ == '__main__':
    unittest.main()
