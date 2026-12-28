"""Local mode proposals remain distinct from explicitly shared legal issues."""
import unittest

from expansion_catalog import project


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
