"""Keep the historical proofs intact and test the exact successor predicates."""
import json
import subprocess
import unittest
from zipfile import ZipFile

from contribute import inventory
from rule_drafts import compile_rule
from translation_history import ROOT, REVISIONS, restore


class TranslationHistory(unittest.TestCase):
    def test_reviewed_successors(self):
        changes = json.loads(REVISIONS.read_bytes())
        current = {k:json.loads((ROOT/"contributions/drafts"/(k+".json")).read_bytes()) for k in changes}
        prior = restore(current)
        with ZipFile(ROOT/"site-src/translation-evidence.zip") as archive:
            reference = json.loads(archive.read("drafts.json"))
        self.assertEqual({k:reference[k] for k in changes}, prior)
        self.assertEqual({r["pr"] for r in changes.values()}, {2597,*range(12680,12688)})
        packets = inventory()
        code = ["import Std"]
        for name, drafts in (("Prior",prior),("Current",current)):
            code.append("namespace "+name)
            for key,draft in drafts.items():
                code.append(compile_rule(key,packets[key],draft))
            code.append("end "+name)
        for key in current:
            if key == "R2966242L200":
                self.assertEqual(current[key]["when"], prior[key]["when"].replace("> 30","> 31"))
                self.assertEqual(current[key]["requires"], "daysSinceDeterminingDay > 31")
                self.assertEqual({e["input"]["daysSinceDeterminingDay"] for e in current[key]["examples"]
                                  if e["input"]["deducted"] and not e["input"]["transferred"]
                                  and not e["input"]["otherMethodByEnactment"]
                                  and not e["input"]["lastDayShiftedByRestDay"]} & {31,32}, {31,32})
                code.append("""
example (day : Nat) :
  (Prior.Draft.R2966242L200.supports true day false false false ≠
   Current.Draft.R2966242L200.supports true day false false false) ↔ day = 31 := by
  simp [Prior.Draft.R2966242L200.supports, Current.Draft.R2966242L200.supports]
  omega""")
            elif key == "R3079892L118":
                # Each required delivery now has its own count, with 0 for a delivery that was not made.
                self.assertEqual(set(current[key]["facts"]) - set(prior[key]["facts"]),
                                 {"businessDaysFromUsualDeliveryToAction", "businessDaysFromPersonalDeliveryToAction"})
                self.assertEqual(set(prior[key]["facts"]) - set(current[key]["facts"]),
                                 {"deliveredInUsualManner", "deliveredPersonallyToRegisteredAddress",
                                  "businessDaysFromDeliveryToAction"})
                code.append("""
example (a b c d w r x y z : Bool) (usual personal : Nat) :
  Current.Draft.R3079892L118.supports a b c d w r usual personal x y z =
  Prior.Draft.R3079892L118.supports a b c d w r true true (min usual personal) x y z := by
  simp [Prior.Draft.R3079892L118.supports, Current.Draft.R3079892L118.supports, Nat.le_min]
example (a b c d w r u p x y z : Bool) (n : Nat) :
  Prior.Draft.R3079892L118.supports a b c d w r u p n x y z =
  Current.Draft.R3079892L118.supports a b c d w r (if u then n else 0) (if p then n else 0) x y z := by
  cases u <;> cases p <;> simp [Prior.Draft.R3079892L118.supports, Current.Draft.R3079892L118.supports]""")
            else:
                self.assertLessEqual(set(changes[key]["prior"]), {"effect","examples"})
                code.append(f"example : Prior.Draft.{key}.supports = Current.Draft.{key}.supports := rfl")
        subprocess.run(["lean","-DwarningAsError=true","--stdin"],input="\n".join(code),
                       text=True,cwd=ROOT,timeout=120,check=True)
        with self.assertRaises(ValueError):
            restore({**current,key:dict(current[key],effect="Unreviewed text")})
