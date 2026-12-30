# Private legal opinions and case law

[Shared review and conflicting interpretations](../case_law/SHARED.md) explains how to submit a confirmed reading and compare alternatives.

[Automatic interpretations and correction replay](../case_law/AUTOMATIC.md) covers the AI review, verified examples and the ten-case local test.

## Open the project workspace

The [lawyer workspace](https://volunteer-production-9d45eae4.up.railway.app/legal) runs on the project's dedicated Railway host. Existing GitHub Pages bookmarks open it directly, carrying over public selections such as language, section and ruling. Type opinions and open drafts only on the Railway host.

Use your original browser profile to see **My opinions** after a refresh or in another tab. The guest session lasts up to 90 days from creation. The optional lock leaves that deadline unchanged.

### Resume unfinished work

Typing an opinion, a judgment link, a passage, a relationship correction or a private court note starts a private autosave on Railway. Wait for **Saved privately** before closing a tab. A refresh or unlock restores the editor in that tab. Choose **Unfinished edits** (טיוטות בעבודה) to resume or discard an edit after closing its tab. Separate tabs can work on the same section independently.

Autosave does not run inference, replace checked examples or send work to reviewers. Review and sharing still require explicit confirmation. Passphrases, staff credentials and permission to share a passage are excluded. Recheck any sharing choice after resuming. Keep personal and confidential information out of drafts.

### Lock drafts on a shared computer

1. Choose **Lock drafts** (נעילת טיוטות) from the legal workspace or court review. The control appears once a workspace session exists.
2. The first time, enter a unique passphrase of 15–128 characters twice. Keep it private and decline any offer to save it on the shared computer.
3. Choose **Lock all tabs**. The workspace waits for pending saves before locking. If saving fails, keep the tabs open, check the connection and retry. Wait for the locked screen before stepping away.
4. Enter the passphrase once in the same browser profile. Refreshes and new tabs share the unlocked session. Lock again before leaving the computer.

There is no passphrase reset. The passphrase alone cannot restore access after clearing cookies, choosing **Forget this browser**, changing profiles or reaching the original expiry. Use a separate profile on a computer you do not trust. The lock covers the private legal workspace. It does not sign out volunteer tasks or retract anything already shared for review.

GitHub Pages projects share an origin. Pages no longer receives a draft credential or serves the editor. Railway rejects cross-origin legal requests, retires previous Pages grants on upgrade and keeps guest sessions and drafts intact. The separate volunteer reply counter has no access to legal drafts.

## Start from a public judgment link

On the [Hebrew review page](https://matanpaul.github.io/lean-israel-law/legal/?lang=he), paste a direct public Bagats judgment URL under **התחילו מקישור לפסק דין** and choose **ניתוח פסק הדין**. No opinion or starting section is needed. [Maccabi](https://bagats.org.il/judgments/העליון/בגץ-2344-98.html) is a worked example. Verify the court, date and selected paragraphs against the full decision, then check each proposed relationship and the examples. Only **אישור ושליחה לבדיקה** sends the version to reviewers.

The [importer](judgment_url.py) accepts HTTPS judgment pages on bagats.org.il. It uses the full judgment block, excludes publisher commentary and resolves explicit law names against encoded provisions. It ranks citation sentences and passages near the disposition. The model selects supporting evidence for an obligation and any linked deadline. A shared word alone cannot anchor an order. This focused selection can miss other holdings, separate opinions, exceptions and later treatment. Review the original before relying on the proposal. For unsupported sites, PDFs or inconclusive matches, choose a provision and paste the relevant text manually.

Downloads are bounded, use a fixed host and do not follow redirects or forward browser credentials. Only the selected text, paragraph references, source digest and attribution are retained with the draft. Changing the source text or citation removes the import attribution. Editing relationships preserves it.

## Opinion on any encoded section

[Choose a section](https://matanpaul.github.io/lean-israel-law/legal/) or use a direct link such as [Contracts §12](https://matanpaul.github.io/lean-israel-law/legal/?section=R2974734L50). Paste one proposed interpretation in Hebrew, without private facts. No ruling or citation is required. The server stores the text in the browser account, compares it with the pinned statute and checks examples in Lean. Correct and rerun as needed. **Confirm and send for review** admits the current version to the staff inbox. Revision clears confirmation. Withdrawal deletes the active opinion. Personal interpretations never create court records or change the statute.

Search groups matches by title. Open the legislation, then choose a provision. The opinion form has an optional **Cite a judgment** action. It keeps the selected provision and text and adds citation fields. With or without a citation, **Generate examples to review** saves a draft visible only in the author’s account. **Correct and check again** keeps the citation and regenerates the examples privately. Only the author’s explicit confirmation sends the current version to the review team. The guided Land Law review is available under that provision only.

The production image includes checksum-pinned Qwen3-4B-Instruct-2507 Q4_K_M weights and a CPU runtime. Only the build downloads weights. A subprocess reads one request with a limited environment, bounded context and timeout. The model proposes a structured operation. Validation checks its evidence against the text, and the typed compiler produces Lean from the validated operation and trusted draft. Ambiguous and unsupported opinions can require clarification. Lean verifies the computation only. Set INTAKE_HEBREW_MODEL to an empty value to disable the hosted AI on restart. The guided forms remain available.

## Other ways to contribute

1. [Review the existing §9 draft](http://127.0.0.1:8796/legal?track=statute&lang=he). Compare the Hebrew text with the draft's scope, assumptions and exclusions. Explain your view. For a missing condition or an overbroad conclusion, optionally select a necessary condition or exception and describe it. The service checks six examples automatically.
2. [Link a ruling to an encoded section](http://127.0.0.1:8796/legal?track=link&lang=he). Paste the relevant Hebrew text or describe your interpretation and review the suggested effect. A manual form remains available for unsupported readings.

[Land Law §9](http://127.0.0.1:8796/legal?track=link&section=R2962156L47&lang=he) also has a [guided Gantz review](http://127.0.0.1:8796/legal?track=judgment&input=manual&lang=he). Change `lang=he` to `lang=en` for English controls. Community draft descriptions retain their original language.

Contributors need no code or GitHub account. Use fictional examples and public citations. Omit personal information, private links and confidential material. The review team can read each submission. The original browser session can see its own linked decisions for a section and all responses in **My opinions**. Anyone using that same session can see them. No email is sent. Revision replaces the opinion and clears prior feedback and confirmation. Withdrawal deletes the active record. Infrastructure backups may persist.

## Start from any encoded section

Open [פסיקה לפי סעיף](http://127.0.0.1:8796/legal?track=link&lang=he). Search by law name, heading or project key and optionally section number. Check the quote, especially when a schedule repeats a section number. The URL includes the selected draft key. In the local AI workspace, **הסקה מהטקסט** is the default. The existing guided Gantz comparison remains available under Land Law §9.

1. Enter the court, case number, judgment date and pinpoint. An optional public HTTPS address is stored as a reference. This manual citation field does not trigger a download. Use the separate link analysis form for automatic retrieval.
2. Paste a short Hebrew passage, an interpretation, or both. The fields stay separate. Omit private details. Focus on one operative proposition and its relationship to the section.
3. Generate examples privately. [Precedent discovery](precedents.py) compares the supplied sentences with earlier decisions. The [local model](local_ai.py) sees the supplied text, earlier case numbers, aliases and short readings. A separate pass proposes a logical effect on the statute or the identified earlier ground. Neither pass retrieves documents from links.
4. [The validator and compiler](ruling_ai.py) check the reference, topical word overlap, Hebrew connectives, selected inputs and source spans. The compiler uses only typed operations and the unchanged community draft. A citation, statement of facts, unsupported classification or insufficient connection may produce a request for clarification. Use **תיקון הקשר לסעיפים** to change the legal relationship while keeping the submitted text.
5. The author receives the selected sentence, whether it came from the judgment or the opinion, the proposed effect and examples. Review the examples and qualifications before confirming. Citation-only notes and links-only reports have a separate explicit send action labeled **Send for review without examples**. A revision invalidates the previous confirmation. Use **הפסיקה שלי על סעיף זה** to revisit private submissions about the same section.

### Reviewing the affected provisions

The selected provision starts the search. [Provision discovery](provisions.py) matches references to numbered provisions and distinctive Hebrew words and phrases in the body of the selected law. It can resolve explicit references to other encoded laws by name. It ranks statutory passages separately from the narrower conclusion in each draft. The local model classifies the candidates as background, a possible direct effect, or a separate outcome. Check whether the evidence comes from the excerpt or from the opinion. The search is limited to six suggestions and the first 100 sentences for subject matching. Missing or ambiguous references may require a manual search.

For a judgment alone, include the operative order and any deadline. [Duty extraction](obligations.py) asks the model to identify supporting sentences for a proposed independent obligation. It checks their wording and provision overlap, retains the text of the duty and confines a case-specific order to its proceeding. The model can identify a separate deadline within the next three sentences. A complete reading goes straight to private Lean examples. Expand **הבסיס לחובה בפסק הדין** to verify the order and timing. The examples vary applicability of the entire duty. They do not calculate dates or prove compliance. Where the evidence is insufficient, supply the relevant passage or correct the proposal. A contributor’s opinion is never used as quotation evidence for a court order.

For each provision choose **אין שינוי בכלל הקיים**, **תנאי נוסף**, **חריג** or **תוצאה נפרדת**. Remove an unrelated suggestion or search for another section. Keep the starting section as unchanged when it only supplies context. The editor sends the relationships and pinned versions. The server retains the original opinion, excerpt, reference and sharing choice. A revision revokes prior confirmation and sharing. **בדיקת הדוגמאות מחדש** checks one independent overlay per provision with Lean. Each corrected condition is one external finding. A separate result varies independently of the original conclusion. Earlier case links remain evidence and these direct statutory examples do not compose an earlier ruling. The reviewer receives the combined version only after **אישור ושליחה לבדיקה**.

### How earlier decisions are found

The service considers strictly earlier decisions in the [court collection](../case_law/README.md), the author's submitted cases (excluding private drafts) and public passages explicitly released for comparison after review. It searches the same provision, other sections of that statute with matching terms, and explicit case references. It ranks cited decisions first and compares up to 16 in groups of four. The model sees up to 900 characters of each earlier reading. Later sentences over 1,200 characters are omitted and a partial search is marked. Missing slash-style citations can be flagged. This is a local collection, with no automatic Net HaMishpat retrieval or guarantee of exhaustive coverage.

The review shows which earlier decision the new text may build on, limit or overturn, the earlier reading, and the supporting Hebrew sentence. Unsupported citations remain uncertain. Possible overruling requires explicit language in a submitted judgment passage, an identified earlier case and matching court labels. A reviewer must still check the actual authority, dates and scope. The classifier can miss connections or misinterpret legal language.

For a single supported requirement or exception to an earlier ruling, Lean varies the assumed applicability of the earlier ground while keeping the statutory inputs fixed. It proves the statutory projection is unchanged. Applicability of the prior judgment is an explicit assumption. Multiple possible parents, uncertain treatment, possible overruling and incomplete matches can yield a links-only review. No legal conclusion is silently removed. When no earlier link is found, the comparison addresses the statute.

**Sharing** is off by default. To make a public source available for future comparisons, paste the public passage and opt in. Confirm the proposal, then a separate reviewer can approve it from the private queue. The public passage, citation and reference become available for matching. The contributor's opinion stays private. Changed or removed evidence makes dependent receipts stale. Use **Revise and check again** to regenerate them.

### How the general translation works

The model can add a prerequisite, exclude a situation, introduce a separate consequence, or classify an existing Boolean fact as true or false under stated circumstances. Classification of an existing input requires a pair of opposite draft examples differing only in that input. The compiler recomputes the rule using the proposed interpretation. The first component of every overlay is proved equal to the original result for all inputs.

The current implementation handles one effect with up to three findings combined by a single AND or OR. Each finding is an external judgment. A complex phrase may be treated as one finding. Two example inputs from the selected rule are tested with each new finding present, absent and unresolved at the boundary. Six to fourteen cases are checked in Lean. An unresolved finding leaves the outcome open when its value could change the result.

These are candidate readings. Language checks can miss negation, disagree about scope or reject valid synonyms. The service does not verify a citation, decide whether a statement is binding, resolve conflicts between authorities, or apply a judgment automatically. The current intake handles excerpts. Split multiple holdings into separate submissions and review their relationship separately.

### Reproduce the general test

After the local model setup below, run `RULING_TEST_LOCAL=1 python3 -B -m unittest discover -s tools -p test_ruling_ai_local.py`. The [test](../tools/test_ruling_ai_local.py) uses fictional Hebrew text with real encoded sections. It checks four supported examples and two cases requiring clarification. It writes self-contained Lean programs under `build/ruling-ai/`. The model is enabled only on the local service. Without weights the manual path remains available.


## Test the effect of a later ruling on an earlier one

Open [מגנז לנעאמנה](http://127.0.0.1:8796/legal?track=link&follow=1405&lang=he). The editable text is a proposed interpretation. Check it against the linked judgments. The timeline distinguishes the following steps.

| Source | Question for the reviewer |
| --- | --- |
| Land Law §9, draft `R2962156L47` | Does the second buyer meet the statutory requirements for priority? A negative result leaves the outcome open. |
| [CA 2643/97, Barak ¶¶26–27](https://www.court.org.il/din/damage/damage24.htm) | Did the first buyer’s omission cause the collision in circumstances justifying denial of enforcement against the second buyer? |
| [CA 7113/11, Amit ¶13](https://psikan.com/rulings/עא-7113-11) | How does the second buyer’s own conduct affect reliance on the omission? The candidate adds a test of objective good faith. |
| [CA 1405/19, Amit ¶¶9, 12–16](https://psikan.com/rulings/עא-1405-19) | The buyer failed to check close to signing and overlooked a conflicting warning note. The earlier estate division agreement prevailed. Would either failure alone change the result? The proposal leaves that open. There is no fixed day limit in this model. |
| [CA 1405/19, decision of 10 February 2021](https://psikan.com/rulings/עא-1405-19/19014050-e11) | Registration on 7 July 2019 emerged at execution. Cancellation by clerical correction was refused. A registered transaction is outside the modeled remedy. Reassess the relief separately. |

Submit the proposed reading or edit it in Hebrew. The local model compares the text with the earlier remedy. [The compiler](rolling.py) maps the inferred requirement or exclusion to [a restriction on the previous Lean result](../tools/Rolling.lean). The checked statutory result is preserved on the same inputs. In these examples the unregistered second transaction cannot establish §9 priority. All other original Gantz findings start in favor of the argument, including possession, recording a note and a causal link. These are controlled examples, not findings about the actual litigants.

The suggested text generates eight comparisons. Both failures together defeat the proposed ground, neither leaves it available on the earlier assumptions, and partial or unresolved combinations need judgment. Two controls test earlier adverse and unresolved good faith findings. A further Lean check keeps the registered transaction outside this comparison. Confirmation records agreement with this version only. A changed parent invalidates the confirmation.

To try a different decision, open [any encoded section](http://127.0.0.1:8796/legal?track=link&lang=he), enter the citation and paste the passage or your opinion. The general form asks for no earlier case selection. The extra Gantz proof is specific to the worked example. Other cases use the general comparison.


## Paste a Hebrew opinion on Gantz

The [local Gantz form](http://127.0.0.1:8796/legal?track=judgment&input=ai&lang=he) asks for one Hebrew opinion. No prior classification is needed. One fictional example follows.

> לדעתי יש לבחון את שאלת האכיפה בנפרד מהעדיפות לפי סעיף 9. תפיסת חזקה על ידי הרוכש השני היא ראיה להסתמכות בלבד ואינה תנאי הכרחי לשלילת האכיפה.

Select **יצירת דוגמאות לבדיקה**. In **חוות הדעת שלי**, compare the highlighted sentence, proposed interpretation and examples. Confirm with **כן, הדוגמאות תואמות** or use **תיקון ובדיקה חוזרת** to edit the text and start again. If the interpretation is unclear, specify which action is required or serves as evidence. The result comes back in this browser session. No email is sent.

### What is translated

The [local model and compiler](gantz_ai.py) cover one narrow question about enforcement. The model proposes which actions by the second buyer are prerequisites, which are optional and where the opinion says so. These actions are possession, a register check and recording a cautionary note. The code validates sentence references and checks for some inconsistent or negated statements. It can still misread Hebrew or miss qualifications. The highlighted text is always taken directly from the submission.

The compiler selects known fields from [the Gantz model](../tools/Gantz.lean). It holds unaddressed actions fixed as present in these examples. It assumes the first buyer could have recorded a note and omitted it, fault-free causation and bad-faith enforcement as prerequisites. The test varies those background assumptions separately. It cannot formalize an opinion changing the statutory priority rule or introducing arbitrary new grounds. Use the guided review or a private interpretive note to record other views.

Each translation has a new proposed Lean definition, a proof preserving the original priority result, and kernel-checked examples. A single classified action produces eight cases. Two more are added per additional action. Lean receives only code built from trusted templates. It checks the modeled implications. The lawyer checks fidelity to the opinion. Approval never modifies the underlying statute.

### Reproducing the local pilot

The loopback launcher detects the optional model on Apple Silicon. The hosted service has it disabled. Set up the ignored local runtime once from the repository root with Python 3.12 and uv. The pinned [MLX Qwen3 4B Instruct model](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit) uses about 2.3 GB for weights. The model and inference dependencies stay outside the release bundle.

```sh
uv venv --python 3.12 .intake-state/gantz-mlx
uv pip install --python .intake-state/gantz-mlx/bin/python mlx-lm==0.32.2
.intake-state/gantz-mlx/bin/python -c 'from huggingface_hub import snapshot_download; from intake.local_ai import REVISION, WEIGHTS; snapshot_download("mlx-community/Qwen3-4B-Instruct-2507-4bit",revision=REVISION,local_dir=WEIGHTS,allow_patterns=["*.json","*.safetensors","*.txt","*.jinja"])'
GANTZ_TEST_LOCAL=1 python3 -B -m unittest discover -s tools -p test_gantz_ai_local.py
python3 -B -m intake.legal_local
```

The opt-in test uses fictional Hebrew input and generates both checked Lean programs under `build/gantz-ai/`. The service launches an isolated model process per submission, sends only the opinion over stdin and disables Hub lookups and telemetry. Model unavailability, malformed output or failed Lean checks leave the opinion unconfirmed. An uncertain reading asks for clarification. The reviewer key and GitHub credentials are excluded from the model environment.


## Automatic examples

**Guided Gantz.** Select **Separate remedy test** and explain your reasoning. Submission immediately returns seven examples under both maintained readings from [Gantz.lean](../tools/Gantz.lean). The service checks them on startup against the pinned §9 draft. A failed check leaves ordinary feedback available. Other positions are saved for discussion.

Both readings preserve the second buyer's priority result and separately test one possible ground against enforcement by the first buyer. Remove possession while holding causation fixed to distinguish them. Leave causation unresolved and both ask for a finding. Neither grants enforcement or decides damages. Confirm possession as a requirement or evidence, or describe a correction. The reply applies to these specific hypotheses. Check [Barak ¶¶26–27 and Strasberg-Cohen ¶8](https://www.court.org.il/din/damage/damage24.htm), later treatment and applicability independently.

**Manually structured opinions.** [The compiler](layers.py) attaches the selected operation to the original draft. The lawyer's sentence labels one finding with three possible values. If it includes several facts, the model treats those facts as a single combined finding. Reasoning stays private and is never interpolated into Lean. A reviewer must check for inconsistent assumptions, unsupported readings and facts that cannot vary independently.

| Operation | What the second result means |
| --- | --- |
| Necessary condition | The existing route succeeds and the new finding holds. |
| Exception | The existing route succeeds and the exception does not hold. |
| Separate consequence | The finding supports the separately named conclusion independently of the statutory result. Include all prerequisites in the finding. |
| Interpretation only | The citation and comment are saved without a formal test. |

Assume the interpretation applies. The compiler picks two existing examples with opposite outcomes and as few differing inputs as possible. It checks each with the finding true, false and unknown. A failed statutory route stays unsupported under either restriction, even with an unknown finding. A negative result leaves other legal grounds open.

One local worker reads the private SQLite queue, regenerates the draft with `compile_rule`, proves preservation of the original result and runs the six examples in Lean. There is no GitHub job. An interrupted check resumes on restart. A late result cannot replace a revised or withdrawn opinion. If checking fails the opinion stays visible and can be revised to retry. The page checks for completed examples. The author's confirmation is bound to the version and candidate digest. Changes to the statutory draft, evidence, interpretation, Lean program or example outcomes require a fresh comparison. No process promotes an opinion into the shared rule or combines conflicting decisions.

### What a confirmation covers

[Comparison receipts](receipts.py) identify the checked content independently of the editor. A layout, translation or autosave change leaves a lawyer’s saved examples and response in place. When a change affects the **meaning** of a displayed result, include that meaning in the comparison data and update the comparison format if needed. Test the Hebrew and English labels against the expected outcomes.

Older receipts included editor text. The server can reproduce those exact receipts using frozen, non-executable [historical inputs](receipt_v1/README.md). It still checks the underlying law, evidence and examples. An edit produces a fresh receipt and requires the lawyer’s confirmation.

## Decision references

The project key, source digest and draft digest identify the section under discussion. Court, docket, decision date and pinpoint identify the cited passage as supplied by the author. They are unverified. Each link records a proposed effect on one draft. Use a new link for a second authority. No court service is contacted and no case file is ingested.

If authorized reference data becomes available, keep official law, clause and decision IDs in a separate mapping with provenance and effective dates. Check renumbering, schedules, decision status and revisions before suggesting matches. A cancellation reference between decisions does not establish a link to a statute. The [Courts Administration response, §§5–9](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/info_269/he/info269.pdf#page=2) describes separate access arrangements for recent published rulings and represented cases.

## Operation and review

Run `python3 -B -m intake.legal_local` from the checkout root. The loopback-only server uses `.intake-state/legal/opinions.sqlite` and a session cookie for each browser profile. Closing the browser may end access. Use the private key in `.intake-state/legal/reviewer.key` only in the [local inbox](http://127.0.0.1:8796/legal/review). Keep the key private and the server on loopback.

Hosted operation is disabled by default. The existing HTTPS service needs `INTAKE_PUBLIC=1` and `INTAKE_LEGAL=1`, a persistent database, and the committed bundle including the draft corpus. Run `python -m intake --db PATH invite-legal-reviewer` and provide the displayed key privately. Rotation and revocation apply. A reviewer cannot assess their own account's submission. Before opening to contributors, designate reviewers and establish retention, expiry and removal procedures. Guest opinions persist after session expiry. Keep private data out of logs and public reports.

Read the original judgment and check dates, court, pinpoint, later treatment, dissent and the distinction between the order and reasons. Confirmations indicate fidelity to an author's view. They do not verify credentials, authority, consensus or legal validity. Record feedback after the author has responded. Repeating triage clears earlier proposals and responses. A new human-reviewed release is required to change a shared rule. Keep private submissions out of public pull requests.

Run `python -m unittest discover -s tools -p test_legal_opinions.py` and `python -m intake.gantz` for the public-session tests and the guided proof and axiom checks.

## Hosted review pilot

Open [Zarik](https://matanpaul.github.io/lean-israel-law/legal/overlay.html?case=3180%2F05) to test a correction. The hosted form accepts a Hebrew correction or an explicit operation and condition. The ten readings come from the versioned pilot. Lean checks the modeled examples. A lawyer must confirm the examples, preview the proposal against the shared version, add a pinpoint and opt in to sharing. The statutory draft stays separate.

For the first reviewer on a host without shell access, create a new high-entropy key locally and place its lowercase SHA-256 digest in `INTAKE_FIRST_LEGAL_REVIEWER_SHA256` for one deployment. Keep the key private and separate from contributor credentials. The app creates a fresh staff account only when none has ever been issued. Clear the variable after provisioning. Existing reviewer rows, including revoked ones, prevent reactivation on restart. Additional reviewers use the CLI above.

Use **Shared overlay → Reviewer access** on [Railway](https://volunteer-production-9d45eae4.up.railway.app/legal/overlay) to review proposals, and [the opinion inbox](https://volunteer-production-9d45eae4.up.railway.app/legal/review) for other submissions.
