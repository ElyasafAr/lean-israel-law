"""Reference provenance, ambiguity and concrete checks on the bridge semantics."""
from importlib.util import find_spec
import json
import unittest

from validation import ROOT

if find_spec("z3"):
    from reference_screen import bridges, check_bridge, endpoint_controls, graph, terms


@unittest.skipUnless(find_spec("z3"), "Optional discovery solver")
class ReferenceScreen(unittest.TestCase):
    def test_resolution_and_quote_ranges(self):
        packets = {
            "R1L1":dict(label="1", context="body", line=1, text="other [[2]]\nquoted [[2]]\n[[3]]"),
            "R1L8":dict(label="2", context="body", line=8, text="target"),
            "R1L9":dict(label="2", context="sch1", line=9, text="different"),
            "R1L10":dict(label="3", context="body", line=10, text="undrafted"),
            "R2L1":dict(label="2", context="body", line=1, text="unrelated"),
        }
        drafts = {k:dict(quote=p["text"], limits="") for k,p in packets.items() if k!="R1L10"}
        drafts["R1L1"].update(quote="quoted [[2]]",limits="See §2 and §3.")
        hits = {(1,n):[("body",label,"[["+label+"]]")] for n,label in enumerate(("2","2","3"),1)}
        edges,coverage = graph(drafts,packets,hits)
        self.assertEqual(set(edges),{("R1L1","R1L8")})
        self.assertEqual([row["origin"] for row in edges["R1L1","R1L8"]],["section","quote","limits"])
        self.assertEqual(coverage["R1L1"]["unmodeled"],1)
        self.assertEqual(coverage["R1L9"]["incoming"],[])
        self.assertEqual(coverage["R2L1"]["incoming"],[])
        # No fallback to a unique drafted item when the source has duplicate labels.
        packets["R1L12"] = dict(label="2",context="body",line=12,text="duplicate")
        edges,coverage = graph(drafts,packets,hits)
        self.assertFalse(edges)
        self.assertEqual(coverage["R1L1"]["unresolved"],2)

    def prepare(self, keys):
        drafts = {k:json.loads((ROOT/"contributions/drafts"/(k+".json")).read_text()) for k in keys}
        return drafts,{k:terms(k,d) for k,d in drafts.items()}

    def test_elapsed_and_completed_days(self):
        keys = ("R3099043L1005","R3099043L1009")
        d,f = self.prepare(keys)
        bridge = bridges()[keys]
        lines = []
        _,models = check_bridge(keys,bridge,d,f,lines,"examplePair")
        left = models["both"][keys[0]]
        self.assertEqual(left["daysSinceNoticeDelivered"],45+left["extensionDaysGranted"])
        checks = endpoint_controls(keys,bridge,d,f,lines)
        self.assertEqual([r["outcomes"]["both"] for r in checks],["unsat","unsat"])
        self.assertIn("theorem duringDay_both","\n".join(lines))

    def test_engineer_elapsed_time_and_nonvacuity(self):
        keys = ("R3024042L351","R3024042L860")
        d,f = self.prepare(keys)
        bridge = bridges()[keys]
        _,models = check_bridge(keys,bridge,d,f,[],"examplePair")
        self.assertEqual(set(models),{"both","neither"})
        with self.assertRaisesRegex(ValueError,"Vacuous"):
            check_bridge(keys,dict(bridge,conditions=["not a_applicationAccepted"]),d,f,[],"bad")

    def test_bridges_never_apply_unless_selected(self):
        keys = ("R3102746L2025","R3102746L2028")
        d,f = self.prepare(keys)
        bridge = bridges()[keys]
        _,models = check_bridge(keys,bridge,d,f,[],"examplePair")
        self.assertNotIn("both",models)
        _,models = check_bridge(keys,dict(bridge,equal=[]),d,f,[],"unrelated")
        self.assertIn("both",models)


if __name__ == "__main__":
    unittest.main()
