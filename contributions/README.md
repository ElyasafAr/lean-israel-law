# Contribute one section or a batch

[Open the workspace](https://volunteer-production-9d45eae4.up.railway.app/?lang=en) to reserve a task, submit drafts
and follow feedback in the same browser. Anyone can start. See the
[workspace guide](../intake/README.md) for session and API details.
The instructions below cover the existing local workflow.

[Copy a task for your assistant](https://matanpaul.github.io/lean-israel-law/#contribute)
or use the [message in the README](../README.md#help-with-related-sections).
[AGENTS.md](../AGENTS.md) is the common entry point for coding assistants.

## Choose an assignment

Run one command in a fresh checkout of the latest main branch.

```sh
python3 tools/contribute.py start           # Five related sections (also --size 5)
python3 tools/contribute.py start --size 1
python3 tools/contribute.py start --size 10
```

Each batch covers consecutive numbered entries in the same source revision,
body or schedule, and heading path. Existing files, active reservations and
skipped notices interrupt a run. If no complete group fits, choose a smaller
size. The picker never fills gaps with another law. Add `--offline` to skip
GitHub or `--claim` to open or resume one public reservation with consent.
Repeating `start --claim` with the same size resumes your active reservation,
preserves edits and recreates any missing templates. Both `start --claim` and
`claim` check upstream main first. If even one section has already landed or
the check cannot finish, the command stops without opening an issue.

Read the passages together. Check shared definitions and exceptions, then
write a separate JSON file for each section. Keep unresolved interpretations
visible. Run the printed `check` command with every key in order. You can
also check an individual file by passing just its key.

### Publish one pull request

After the contributor approves publication, refresh main and confirm that
none of the drafts have landed. In these commands replace `KEYS` with the
space-separated keys printed by `start`, in source order.

1. Run `python3 tools/contribute.py claim KEYS` to open or confirm one public
   reservation covering all keys. Stop on a conflict.
2. Commit just the draft files on `codex/rule-FIRSTKEY`, substituting the first
   key. Push this branch to your own GitHub fork (or the project as owner).
3. For completed work run `python3 tools/contribute.py submit KEYS`. This
   reruns Lean, checks ownership and compares the pushed branch to current main.
   The branch must be up to date and add exactly the checked files. The command
   opens one public PR, with a section-by-section summary and one closing link.
   It never commits, pushes or merges. For a requested draft PR, use GitHub's
   draft option instead. Update an existing PR on the same branch.

Reviewers can comment on each file separately. GitHub merges the entire PR
together. Resolve outstanding feedback or move unfinished files out of the PR
before merging. A merged draft still needs human interpretation review.

[Local MCP tools](../mcp/README.md#local-contribution-tools) follow the same workflow.

Use `python3 tools/contribute.py status --pr NUMBER` to read the discussion,
the current head's `ruleReview` checks and annotations, review summaries and
inline threads, including their location and resolution
state. For threads longer than 100 comments, `moreRepliesAt` links to the
files view for the remaining replies.

## Draft format

[This majority example](drafts/R2934042L109.json) covers one sufficient condition.
The number at the end of the filename is the starting line in
[the pinned Hebrew source](sources/2934042.txt#L109), not the section label.
The revision and line distinguish numbered items even when numbering restarts.

- Leave `source` unchanged. It binds the line and the hash of the normalized source.
- Copy `quote` exactly from the selected passage. Explain the narrow conclusion in
  `effect` and state external judgments, assumptions, omitted rules and unresolved
  readings in `limits`. Use fictional examples only.
- `facts` maps short descriptive identifiers to `Bool` or `Nat` (whole numbers
  starting at zero). All inputs must be supplied. Leave unanswered questions open.
- `when` describes when this passage supports the effect. False means that
  this rule alone does not establish it. Another rule may still apply.
- `requires` names a separate necessary condition that Lean must prove whenever
  the rule supports the effect. Choose a useful restriction, such as a deadline.
- Use `and`, `or`, `not`, parentheses and natural-number comparisons
  (`== != < > <= >=`). Addition and multiplication by a constant on the right
  are supported. No function calls, user Lean or arbitrary Python are executed.
- Supply 2–24 examples covering both outcomes. Each `examples` entry contains
  a complete `input` object and a boolean `supports`. Try equality, just over the boundary,
  an exception and a plausible competing reading.

Run `python3 tools/contribute.py check R2934042L109` or omit the key for all drafts.
The command emits inspectable Lean under `build/`. Lean checks the implication and
replays the examples. It cannot establish correspondence with the Hebrew, the
completeness of a section or whether a law applies today. Every draft is provisional.
The separate [human review process](../CONTRIBUTING.md) remains unchanged.

## Rule review

See [draft CI](../tools/DRAFT_CI.md) for the fast checks and the changes that require a full run.

On pull requests, **CI / Rule review** tests added and edited draft JSON against
the base branch's sources, checker and [reviewer cases](review-cases.json).
See [how the cases were chosen and how to replay them](REVIEW_CASES.md).
Run it locally in a virtual environment with the same keys as the Lean check.

```sh
python3 -m venv build/review-env
build/review-env/bin/python -m pip install -r tools/requirements-discovery.txt
build/review-env/bin/python tools/review_drafts.py --json R2934042L109
```

Omit `--json` for text. To review a branch from a trusted checkout, use
`--diff BASE HEAD` with two commits in the same repository. Use the merge base
for BASE or compare the PR merge commit with its first parent. The checker reads
committed blobs. It exits with status 1 for errors. Warnings invite human review.

- **Assertion or reviewer case.** Replay the reported input. Compare `expected`
  with `actual` and reread the cited passage and the draft's limits. Correct
  the rule or explain the disputed assumption to the reviewer.
- **Coverage.** A changed rule still passes every submitted example. For
  example, tests at ages 17 and 19 cannot distinguish `age >= 18` from
  `age > 18`. The check also tries ignoring each Boolean fact or comparison,
  reversing Boolean facts and changing logical operators. The two outputs describe how the formulas
  behave. Decide the expected result from the source before adding a test.
- **Inactive fact or vacuous requirement.** Explain why an input can never
  affect the answer, or fix the condition. A requirement that is always true
  needs a meaningful replacement.

Rerun both checks and update the existing PR. The command above and
`contribute.py status --pr NUMBER` expose failures to agents without posting
a comment. An empty `ruleReview` list means no matching check was found.
Use the job summary for the full report. Passing still leaves interpretation,
omitted exceptions and assumptions to human reviewers.

Reviewers can add a case in a separate change using the pinned `source`, a
`given` object, a Boolean `supports` and a short `reason`. An omitted input
means the expectation must hold for **every** value of that fact. Use complete
inputs when only a single example is justified. Missing or retyped inputs
require a reviewer to check the mapping. A scope change may require changing
the case. Never change a case just to make a submission pass.

## Discover missing examples

The optional [Z3 discovery scan](DISCOVERY.md) searches for boundary changes
that existing examples miss. Lean replays the proposed cases. The scan also
checks for inputs that never affect support and explores the linked scenarios
below. It leaves all drafts unchanged.

## Testing how sections interact

The same check command also runs [the interaction tests](../tools/RuleInteractions.lean)
when checking a linked draft or the whole queue. CI runs them through the existing
test suite. Read the combined Lean input in `build/RuleInteractions.lean`.

- Sick Pay §§2, 3 and 10 can support the day-four condition and an exclusion
  at the same time. The test gives the modeled exclusions priority. It checks
  paid work during the same illness and a qualifying alternative-work offer,
  with controls for an unrelated illness and missing consultation.
- Hours of Work and Rest §§9ג and 9ו test how the hotel-hospitality exception
  changes a refusal-to-hire case. Other exemptions and a void notice are separate.
- Annual Leave §§13 and 17 keep the redemption obligation separate from
  whether payment has actually been made and how it is classified.

These are explicit test scenarios using the submitted predicates. They do not
resolve every interaction, determine legal entitlement or change the calculators.
For another interaction, register the draft keys and fact names in
[rule_interactions.py](../tools/rule_interactions.py), then add the shared facts,
a positive example, an exception and a control to the Lean tests. The binder
looks up arguments by name. A changed interface must be reconciled explicitly.

## Coordinating contributions

Python 3.9+ handles the queue. GitHub CLI reads open reservations by default.
Use `start --offline` without GitHub. No AI service, API key or account is
needed for local drafting or checking. Lean uses the repository’s pinned toolchain.

A public `[Lean] KEY` issue reserves a task for seven days from creation.
A batch uses one issue with all five or ten keys separated by single spaces
after `[Lean] `. Update older checkouts before selecting work so they recognize
these titles. The earliest live issue wins. A later overlapping batch reserves
none of its keys while the earlier reservation is active. Close an abandoned reservation to
release it early. Recheck your reservation before publishing. Local drafts are
never overwritten. Drafts merged at the same path leave the queue automatically.
These reservations are advisory. Multiple offline volunteers can pick the same
task. Review overlapping approaches together rather than counting both.

## Maintaining the queue

`python3 tools/contribute.py status` counts staged numbered sections and local
drafts. The first six laws cover 172 numbered sections. The second wave adds
557 across 16 employment laws. The [third wave](#third-wave--december-2026) adds
880 across 17 laws. The [fourth wave](#fourth-wave--december-2026) adds 819 across
eight instruments. The [fifth wave](#fifth-wave--december-2026) adds 2,286 across
four instruments. The [sixth wave](#sixth-wave--december-2026) adds 2,180 across
17 instruments. The [seventh wave](#seventh-wave--december-2026) adds 2,260 across
31 instruments. The [eighth wave](#eighth-wave--december-2026) adds 3,151 across
43 instruments. The [ninth wave](#ninth-wave--december-2026) adds 6,607 across
47 instruments, bringing the total to 18,912 numbered entries in 189 sources.
Only staged sources enter automatic selection. All other legislation remains
searchable. No separate download is needed.

### Second wave · December 2026

The queue offers 530 new tasks after skipping 27 notices. These numbers describe
selection at staging, before reservations and contributions. A selectable section
still needs a reader to check its scope, applicable dates and related provisions.

| Law | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק דמי מחלה (היעדרות בשל מחלת בן זוג)](sources/2933982.txt) | 313080 | [2933982](https://he.wikisource.org/w/index.php?oldid=2933982) | 8 | 8 |
| [חוק הזכות לעבודה בישיבה ובתנאים הולמים](sources/2934197.txt) | 9330 | [2934197](https://he.wikisource.org/w/index.php?oldid=2934197) | 14 | 13 |
| [חוק דמי מחלה (היעדרות עקב הריון ולידה של בת זוג)](sources/2934232.txt) | 313086 | [2934232](https://he.wikisource.org/w/index.php?oldid=2934232) | 5 | 5 |
| [חוק דמי מחלה (היעדרות בשל מחלת הורה)](sources/2935448.txt) | 313085 | [2935448](https://he.wikisource.org/w/index.php?oldid=2935448) | 7 | 7 |
| [חוק עבודת הנוער](sources/2963236.txt) | 282955 | [2963236](https://he.wikisource.org/w/index.php?oldid=2963236) | 74 | 69 |
| [חוק הגנת השכר](sources/2966242.txt) | 161930 | [2966242](https://he.wikisource.org/w/index.php?oldid=2966242) | 60 | 54 |
| [חוק דמי מחלה (היעדרות בשל מחלת ילד)](sources/2967511.txt) | 313099 | [2967511](https://he.wikisource.org/w/index.php?oldid=2967511) | 9 | 9 |
| [חוק שכר שווה לעובדת ולעובד](sources/2967518.txt) | 279360 | [2967518](https://he.wikisource.org/w/index.php?oldid=2967518) | 24 | 23 |
| [חוק הגנה על עובדים (חשיפת עבירות ופגיעה בטוהר המידות או במנהל התקין)](sources/2973093.txt) | 317626 | [2973093](https://he.wikisource.org/w/index.php?oldid=2973093) | 11 | 11 |
| [חוק הסכמים קיבוציים](sources/3001693.txt) | 294860 | [3001693](https://he.wikisource.org/w/index.php?oldid=3001693) | 56 | 56 |
| [חוק פיצויי פיטורים](sources/3008074.txt) | 6713 | [3008074](https://he.wikisource.org/w/index.php?oldid=3008074) | 39 | 38 |
| [חוק להגברת האכיפה של דיני העבודה](sources/3011349.txt) | 312237 | [3011349](https://he.wikisource.org/w/index.php?oldid=3011349) | 58 | 55 |
| [חוק שוויון ההזדמנויות בעבודה](sources/3023928.txt) | 6714 | [3023928](https://he.wikisource.org/w/index.php?oldid=3023928) | 57 | 52 |
| [חוק שכר מינימום](sources/3079166.txt) | 279655 | [3079166](https://he.wikisource.org/w/index.php?oldid=3079166) | 32 | 31 |
| [חוק עבודת נשים](sources/3084928.txt) | 294914 | [3084928](https://he.wikisource.org/w/index.php?oldid=3084928) | 44 | 40 |
| [חוק יישוב סכסוכי עבודה](sources/3099032.txt) | 286205 | [3099032](https://he.wikisource.org/w/index.php?oldid=3099032) | 59 | 59 |

### Third wave · December 2026

These 17 laws add 821 tasks before drafts and reservations. The picker skips
59 repeal, deletion and consolidation notices. The counts include 38 numbered
items in schedules. Use the packet’s `context`, `path` and source line to
distinguish repeated numbers. For example, [§2](sources/3099043.txt#L44),
[part A, item 2](sources/3099043.txt#L1430) and
[part B, item 2](sources/3099043.txt#L1441) have different scopes.

Try reviewing a question from one of these groups.

- **Purchases, contracts and flights · 365 tasks.** Which facts matter when a
  [flight departs late](sources/2983589.txt#L99)? Compare the section with
  [cancellations](sources/2983589.txt#L76).
- **Housing · 172 tasks.** For [a defect in a rented apartment](sources/3085755.txt#L174),
  what changes if the tenant caused it through unreasonable use?
- **Payments, credit and insurance · 284 tasks.** For a [disputed charge](sources/2934136.txt#L278),
  which dates and exceptions affect the proposed rule?

| Law | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק הגנת הצרכן](sources/3099043.txt) | 273350 | [3099043](https://he.wikisource.org/w/index.php?oldid=3099043) | 193 | 176 |
| [חוק המכר](sources/2935355.txt) | 6145 | [2935355](https://he.wikisource.org/w/index.php?oldid=2935355) | 39 | 38 |
| [חוק החוזים האחידים](sources/2934206.txt) | 275151 | [2934206](https://he.wikisource.org/w/index.php?oldid=2934206) | 28 | 24 |
| [חוק החוזים (חלק כללי)](sources/2974734.txt) | 286207 | [2974734](https://he.wikisource.org/w/index.php?oldid=2974734) | 64 | 64 |
| [חוק החוזים (תרופות בשל הפרת חוזה)](sources/2935473.txt) | 286208 | [2935473](https://he.wikisource.org/w/index.php?oldid=2935473) | 25 | 25 |
| [חוק איסור הפליה במוצרים, בשירותים ובכניסה למקומות בידור ולמקומות ציבוריים](sources/2934209.txt) | 279171 | [2934209](https://he.wikisource.org/w/index.php?oldid=2934209) | 14 | 13 |
| [חוק שירותי תעופה (פיצוי וסיוע בשל ביטול טיסה או שינוי בתנאיה)](sources/2983589.txt) | 323212 | [2983589](https://he.wikisource.org/w/index.php?oldid=2983589) | 26 | 25 |
| [חוק השכירות והשאילה](sources/3085755.txt) | 320130 | [3085755](https://he.wikisource.org/w/index.php?oldid=3085755) | 52 | 51 |
| [חוק המכר (דירות)](sources/2970213.txt) | 6144 | [2970213](https://he.wikisource.org/w/index.php?oldid=2970213) | 22 | 22 |
| [חוק המכר (דירות) (הבטחת השקעות של רוכשי דירות)](sources/3085776.txt) | 277226 | [3085776](https://he.wikisource.org/w/index.php?oldid=3085776) | 36 | 36 |
| [חוק המתווכים במקרקעין](sources/2971162.txt) | 295938 | [2971162](https://he.wikisource.org/w/index.php?oldid=2971162) | 53 | 52 |
| [חוק זכויות הדייר בדיור הציבורי](sources/2933984.txt) | 6162 | [2933984](https://he.wikisource.org/w/index.php?oldid=2933984) | 11 | 11 |
| [חוק שירותי תשלום](sources/2934136.txt) | 359980 | [2934136](https://he.wikisource.org/w/index.php?oldid=2934136) | 93 | 71 |
| [חוק אשראי הוגן](sources/3080133.txt) | 312591 | [3080133](https://he.wikisource.org/w/index.php?oldid=3080133) | 28 | 28 |
| [חוק הבנקאות (שירות ללקוח)](sources/3079892.txt) | 295183 | [3079892](https://he.wikisource.org/w/index.php?oldid=3079892) | 83 | 72 |
| [חוק הערבות](sources/2935261.txt) | 283102 | [2935261](https://he.wikisource.org/w/index.php?oldid=2935261) | 34 | 34 |
| [חוק חוזה הביטוח](sources/3081331.txt) | 321111 | [3081331](https://he.wikisource.org/w/index.php?oldid=3081331) | 79 | 79 |
| **Total** | | | **880** | **821** |

### Fourth wave · December 2026

The Insolvency and Economic Rehabilitation Law and its five named implementing
texts contribute 720 tasks. Two related texts add 79. The court fee regulations
cite §356(3) of the law in their preamble. The employee insurance regulations
are issued under the National Insurance Law and deal with insolvency claims.
Each file is complete, including the court fee rules for other proceedings.

The picker offers 799 tasks before drafts and reservations. It skips 14
consolidation notes in [§§359–372](sources/3099035.txt#L2512) and six repealed,
expired or deleted entries. The court fee schedule contributes 49 tasks.
Tables and other material without a recognized section label remain in the
source for context. Check the path and line when labels repeat.

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק חדלות פירעון ושיקום כלכלי](sources/3099035.txt) | 348321 | [3099035](https://he.wikisource.org/w/index.php?oldid=3099035) | 412 | 398 |
| [תקנות חדלות פירעון ושיקום כלכלי](sources/3084725.txt) | 367590 | [3084725](https://he.wikisource.org/w/index.php?oldid=3084725) | 265 | 265 |
| [תקנות חדלות פירעון ושיקום כלכלי (אגרות)](sources/2981485.txt) | 367312 | [2981485](https://he.wikisource.org/w/index.php?oldid=2981485) | 10 | 9 |
| [תקנות חדלות פירעון ושיקום כלכלי (כללים לעניין גיבוש רשימת נאמנים)](sources/2930855.txt) | 385126 | [2930855](https://he.wikisource.org/w/index.php?oldid=2930855) | 34 | 34 |
| [תקנות חדלות פירעון ושיקום כלכלי (הכשרה להתנהלות כלכלית נכונה)](sources/2930773.txt) | 1706583 | [2930773](https://he.wikisource.org/w/index.php?oldid=2930773) | 6 | 6 |
| [כללי חדלות פירעון ושיקום כלכלי (נהלים לעניין ישיבות גיבוש הסדרי תשלומים שמנהל נציג רשם בהליכי חדלות פירעון)](sources/2934562.txt) | 1714202 | [2934562](https://he.wikisource.org/w/index.php?oldid=2934562) | 8 | 8 |
| [תקנות בתי המשפט (אגרות)](sources/2996634.txt) | 296166 | [2996634](https://he.wikisource.org/w/index.php?oldid=2996634) | 79 | 74 |
| [תקנות הביטוח הלאומי (ביטוח זכויות עובדים בהליכי חדלות פירעון)](sources/3085068.txt) | 1755716 | [3085068](https://he.wikisource.org/w/index.php?oldid=3085068) | 5 | 5 |
| **Total** | | | **819** | **799** |

### Fifth wave · December 2026

Four complete texts on planning, building permits and land add 1,966 tasks
before drafts and reservations. The picker skips 320 repeal, deletion,
expiry and consolidation notices. To stage the same texts from the matching
snapshot, run `python3 tools/contribute.py stage 6199 286483 324242 6231`.

The permit regulations use dotted numbers such as
[3.2.1.17](sources/3098661.txt#L1058). The packet keeps the full number.
Check the heading path and source line as well. Item 2.01 appears in both
the [second schedule](sources/3098661.txt#L376) and the
[fifth schedule](sources/3098661.txt#L8065). The picker keeps the parts of
the second schedule together under `sch2` even where their headings are at
the same level as the schedule heading. HTML comments may contain earlier wording.

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק התכנון והבניה](sources/3099041.txt) | 6199 | [3099041](https://he.wikisource.org/w/index.php?oldid=3099041) | 651 | 606 |
| [תקנות התכנון והבניה (בקשה להיתר, תנאיו ואגרות)](sources/3098661.txt) | 286483 | [3098661](https://he.wikisource.org/w/index.php?oldid=3098661) | 1,205 | 936 |
| [תקנות התכנון והבנייה (רישוי בנייה)](sources/3024042.txt) | 324242 | [3024042](https://he.wikisource.org/w/index.php?oldid=3024042) | 187 | 185 |
| [חוק המקרקעין](sources/2962156.txt) | 6231 | [2962156](https://he.wikisource.org/w/index.php?oldid=2962156) | 243 | 239 |
| **Total** | | | **2,286** | **1,966** |

### Sixth wave · December 2026

The 17 texts below add 2,001 selectable tasks on road use, accessible travel,
public transport, vehicle services, insurance and compensation. This includes
203 schedule entries and excludes 179 notices. Before drafts or reservations,
there are 992 possible groups of five and 428 groups of ten. These groups
overlap, so taking a section can remove several choices.

- For a short assignment, compare [the parking conditions](sources/2961370.txt#L22)
  with [the exceptions](sources/2961370.txt#L30).
- The Traffic Ordinance contains [two versions](sources/3099039.txt#L1386)
  of §69א. Read the [commencement note](sources/3099039.txt#L1394) before
  choosing the facts for a rule. Keep the line number in the citation.
- For schedule items, use the Hebrew heading in `path`. The `context` field
  counts schedules in source order. In the Traffic Regulations, a separate
  [schedule 14A](sources/3102746.txt#L7925) means that
  [schedule 15](sources/3102746.txt#L8017) has the internal key `sch16`.

To reproduce the wave from the matching snapshot, run

```sh
python3 tools/contribute.py stage 286439 286539 1720285 326163 316974 358272 318924 294834 457634 \
  317727 322721 266599 322502 325008 317233 286274 294933
```

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [פקודת התעבורה](sources/3099039.txt) | 286439 | [3099039](https://he.wikisource.org/w/index.php?oldid=3099039) | 272 | 257 |
| [תקנות התעבורה](sources/3102746.txt) | 286539 | [3102746](https://he.wikisource.org/w/index.php?oldid=3102746) | 1,038 | 918 |
| [חוק הפרות תעבורה מינהליות](sources/3079192.txt) | 1720285 | [3079192](https://he.wikisource.org/w/index.php?oldid=3079192) | 64 | 55 |
| [חוק לייעול הפיקוח והאכיפה העירוניים ברשויות המקומיות (תעבורה)](sources/2984883.txt) | 326163 | [2984883](https://he.wikisource.org/w/index.php?oldid=2984883) | 27 | 25 |
| [חוק חניה לנכים](sources/2961370.txt) | 316974 | [2961370](https://he.wikisource.org/w/index.php?oldid=2961370) | 13 | 12 |
| [חוק הסעה בטיחותית לילדים ולפעוטות עם מוגבלות](sources/2934226.txt) | 358272 | [2934226](https://he.wikisource.org/w/index.php?oldid=2934226) | 10 | 10 |
| [חוק תעריפי התחבורה הציבורית](sources/2934456.txt) | 318924 | [2934456](https://he.wikisource.org/w/index.php?oldid=2934456) | 4 | 4 |
| [פקודת מסילות הברזל](sources/3082725.txt) | 294834 | [3082725](https://he.wikisource.org/w/index.php?oldid=3082725) | 150 | 141 |
| [חוק רכבת תחתית (מטרו)](sources/3099001.txt) | 457634 | [3099001](https://he.wikisource.org/w/index.php?oldid=3099001) | 125 | 125 |
| [פקודת ביטוח רכב מנועי](sources/2968540.txt) | 317727 | [2968540](https://he.wikisource.org/w/index.php?oldid=2968540) | 61 | 53 |
| [חוק פיצויים לנפגעי תאונות דרכים](sources/2968536.txt) | 322721 | [2968536](https://he.wikisource.org/w/index.php?oldid=2968536) | 46 | 40 |
| [חוק נפגעי תאונות דרכים (סיוע לבני משפחה)](sources/2934248.txt) | 266599 | [2934248](https://he.wikisource.org/w/index.php?oldid=2934248) | 9 | 9 |
| [חוק מכירת רכב משומש (זכאות למידע וגילוי נאות)](sources/2934418.txt) | 322502 | [2934418](https://he.wikisource.org/w/index.php?oldid=2934418) | 9 | 9 |
| [חוק רישוי שירותים ומקצועות בענף הרכב](sources/3085783.txt) | 325008 | [3085783](https://he.wikisource.org/w/index.php?oldid=3085783) | 256 | 253 |
| [חוק הרשות הלאומית לבטיחות בדרכים](sources/2953051.txt) | 317233 | [2953051](https://he.wikisource.org/w/index.php?oldid=2953051) | 46 | 42 |
| [חוק כביש אגרה (כביש ארצי לישראל)](sources/2978932.txt) | 286274 | [2978932](https://he.wikisource.org/w/index.php?oldid=2978932) | 24 | 23 |
| [חוק כבישי אגרה (מנהרות הכרמל)](sources/2935710.txt) | 294933 | [2935710](https://he.wikisource.org/w/index.php?oldid=2935710) | 26 | 25 |
| **Total** | | | **2,180** | **2,001** |

### Seventh wave · December 2026

The [volunteer workspace](https://volunteer-production-9d45eae4.up.railway.app/?lang=en)
can offer 2,101 new sections from 31 complete texts. This includes 196 schedule
items and 17 numbered table entries. The picker skips 159 notices. Before
reservations or drafts, the same sections form 1,016 overlapping groups of five
and 438 overlapping groups of ten. Each group stays under one heading.

- **One section.** In [pupil rights §11](sources/2967323.txt#L69), identify
  whose conduct the rule concerns. Keep it distinct from §10 on discipline.
- **Related provisions.** Compare [income support eligibility](sources/3073764.txt#L56)
  with [its exceptions](sources/3073764.txt#L83). State which route the draft covers.
- **Source details.** Keep the table heading when reading
  [National Insurance table XIV](sources/3103918.txt#L4676) or
  [table XVIII](sources/3103918.txt#L4925). Both have an item 1.
  Preserve the line number for repeated provisions such as
  [§20 at line 88](sources/3024225.txt#L88) and
  [§20 at line 96](sources/3024225.txt#L96). Check the applicable version
  before modeling a case.

To reproduce this wave from the matching snapshot, run

```sh
python3 tools/contribute.py stage 283836 461251 457127 459388 383946 405639 313885 464037 461158 318065 317567 \
  248 6192 286206 337632 345027 468992 321122 317612 471589 \
  5174 320187 284631 358636 359876 246944 281426 364305 328496 5535 286332
```

#### Benefits and income

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק הביטוח הלאומי](sources/3103918.txt) | 283836 | [3103918](https://he.wikisource.org/w/index.php?oldid=3103918) | 579 | 522 |
| [תקנות הביטוח הלאומי (ביטוח מפני פגיעה בעבודה)](sources/2932409.txt) | 461251 | [2932409](https://he.wikisource.org/w/index.php?oldid=2932409) | 56 | 45 |
| [תקנות הביטוח הלאומי (אמהות)](sources/2980497.txt) | 457127 | [2980497](https://he.wikisource.org/w/index.php?oldid=2980497) | 13 | 8 |
| [תקנות הביטוח הלאומי (מענק למובטל שעובד בעבודה מועדפת)](sources/2980509.txt) | 459388 | [2980509](https://he.wikisource.org/w/index.php?oldid=2980509) | 14 | 12 |
| [תקנות הביטוח הלאומי (ילד נכה)](sources/2931572.txt) | 383946 | [2931572](https://he.wikisource.org/w/index.php?oldid=2931572) | 14 | 13 |
| [תקנות הביטוח הלאומי (שיקום מקצועי)](sources/2935001.txt) | 405639 | [2935001](https://he.wikisource.org/w/index.php?oldid=2935001) | 11 | 10 |
| [חוק הבטחת הכנסה](sources/3073764.txt) | 313885 | [3073764](https://he.wikisource.org/w/index.php?oldid=3073764) | 54 | 51 |
| [תקנות הבטחת הכנסה](sources/3073765.txt) | 464037 | [3073765](https://he.wikisource.org/w/index.php?oldid=3073765) | 27 | 27 |
| [תקנות הבטחת הכנסה (כללי הזכאות והוראות ביצוע)](sources/2932354.txt) | 461158 | [2932354](https://he.wikisource.org/w/index.php?oldid=2932354) | 25 | 25 |
| [חוק המזונות (הבטחת תשלום)](sources/2935512.txt) | 318065 | [2935512](https://he.wikisource.org/w/index.php?oldid=2935512) | 35 | 34 |
| [חוק סיוע למשפחות שבראשן הורה עצמאי](sources/2969253.txt) | 317567 | [2969253](https://he.wikisource.org/w/index.php?oldid=2969253) | 8 | 6 |
| **Total** | | | **836** | **753** |

#### Health and access

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק ביטוח בריאות ממלכתי](sources/3081404.txt) | 248 | [3081404](https://he.wikisource.org/w/index.php?oldid=3081404) | 170 | 162 |
| [חוק זכויות החולה](sources/2970208.txt) | 6192 | [2970208](https://he.wikisource.org/w/index.php?oldid=2970208) | 49 | 46 |
| [חוק שוויון זכויות לאנשים עם מוגבלות](sources/3098664.txt) | 286206 | [3098664](https://he.wikisource.org/w/index.php?oldid=3098664) | 163 | 149 |
| [תקנות שוויון זכויות לאנשים עם מוגבלות (התאמות נגישות לשירות)](sources/3084941.txt) | 337632 | [3084941](https://he.wikisource.org/w/index.php?oldid=3084941) | 117 | 117 |
| [תקנות שוויון זכויות לאנשים עם מוגבלות (התאמות נגישות לשירותי בריאות ולמקומות נתינתם)](sources/3102686.txt) | 345027 | [3102686](https://he.wikisource.org/w/index.php?oldid=3102686) | 86 | 86 |
| [חוק שירותי רווחה לאנשים עם מוגבלות](sources/2931004.txt) | 468992 | [2931004](https://he.wikisource.org/w/index.php?oldid=2931004) | 45 | 43 |
| [חוק שירותי הסעד](sources/2935537.txt) | 321122 | [2935537](https://he.wikisource.org/w/index.php?oldid=2935537) | 15 | 15 |
| [חוק מעונות יום שיקומיים](sources/2934194.txt) | 317612 | [2934194](https://he.wikisource.org/w/index.php?oldid=2934194) | 19 | 19 |
| [תקנות מעונות יום שיקומיים (רישוי, סל שירותים לפעוטות עם מוגבלות ותנאי טיפול בהם)](sources/2932109.txt) | 471589 | [2932109](https://he.wikisource.org/w/index.php?oldid=2932109) | 47 | 47 |
| **Total** | | | **711** | **684** |

#### Children and education

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק הכשרות המשפטית והאפוטרופסות](sources/3024225.txt) | 5174 | [3024225](https://he.wikisource.org/w/index.php?oldid=3024225) | 151 | 146 |
| [חוק אומנה לילדים](sources/3079780.txt) | 320187 | [3079780](https://he.wikisource.org/w/index.php?oldid=3079780) | 111 | 94 |
| [חוק אימוץ ילדים](sources/2996600.txt) | 284631 | [2996600](https://he.wikisource.org/w/index.php?oldid=2996600) | 88 | 87 |
| [חוק הפיקוח על מעונות יום לפעוטות](sources/2933962.txt) | 358636 | [2933962](https://he.wikisource.org/w/index.php?oldid=2933962) | 79 | 71 |
| [חוק התקנת מצלמות לשם הגנה על פעוטות במעונות יום לפעוטות](sources/2934082.txt) | 359876 | [2934082](https://he.wikisource.org/w/index.php?oldid=2934082) | 42 | 40 |
| [חוק לימוד חובה](sources/3020664.txt) | 246944 | [3020664](https://he.wikisource.org/w/index.php?oldid=3020664) | 34 | 26 |
| [חוק חינוך ממלכתי](sources/2992506.txt) | 281426 | [2992506](https://he.wikisource.org/w/index.php?oldid=2992506) | 43 | 42 |
| [תקנות לימוד חובה וחינוך ממלכתי (רישום)](sources/2965464.txt) | 364305 | [2965464](https://he.wikisource.org/w/index.php?oldid=2965464) | 67 | 66 |
| [חוק חינוך מיוחד](sources/2967452.txt) | 328496 | [2967452](https://he.wikisource.org/w/index.php?oldid=2967452) | 34 | 33 |
| [חוק זכויות התלמיד](sources/2967323.txt) | 5535 | [2967323](https://he.wikisource.org/w/index.php?oldid=2967323) | 21 | 18 |
| [חוק זכויות הסטודנט](sources/3037792.txt) | 286332 | [3037792](https://he.wikisource.org/w/index.php?oldid=3037792) | 43 | 41 |
| **Total** | | | **713** | **664** |

### Eighth wave · December 2026

The [volunteer workspace](https://volunteer-production-9d45eae4.up.railway.app/?lang=en)
can offer 2,977 new sections, including 243 schedule items. The picker skips
174 notices. Before drafts and reservations, all 43 texts offer a group of five
and 34 offer a group of ten. The 1,373 five-section groups and 509 ten-section
groups overlap. Each group stays under one heading.

- **One section.** In the [Gift Law §3](sources/2935487.txt#L15), compare a
  timely notice of rejection with no notice. Keep the judgment of what counts
  as a reasonable time explicit.
- **Five sections.** [Succession Law §§1–5](sources/2971126.txt#L14) cover who
  can inherit. Check the conditions and exceptions for each person separately.
- **Ten sections.** [Warranty regulations 2–11](sources/2932474.txt#L24)
  include the manufacturer's repair duty. Compare it with the
  [conditions for charging](sources/2932474.txt#L52) before drafting a rule.
- **Repeated numbers.** The Credit Data Law has two versions of §1. Use the
  assigned line and check the date printed in the source. The text at
  [line 20](sources/3039498.txt#L20) is marked for 26 January 2027 and differs
  from [line 12](sources/3039498.txt#L12).

To reproduce this wave from the matching snapshot, run

```sh
python3 tools/contribute.py stage 273365 320865 320867 1704305 273362 273363 273364 277184 273371 285569 275072 275209 \
  256501 313069 337040 279257 316506 328986 \
  6710 295545 275336 333400 \
  321197 457703 1705702 296467 320342 \
  6612 6204 1714768 6205 285369 283613 376115 285568 318880 5519 \
  275619 290450 290451 331585 275164 360354
```

#### Privacy and public information

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק הגנת הפרטיות](sources/3088207.txt) | 273365 | [3088207](https://he.wikisource.org/w/index.php?oldid=3088207) | 132 | 121 |
| [תקנות הגנת הפרטיות (תנאי החזקת מידע ושמירתו וסדרי העברת מידע בין גופים ציבוריים)](sources/2998978.txt) | 320865 | [2998978](https://he.wikisource.org/w/index.php?oldid=2998978) | 17 | 9 |
| [תקנות הגנת הפרטיות (תנאים לעיון במידע וסדרי הדין בערעור על סירוב לבקשת עיון)](sources/2998976.txt) | 320867 | [2998976](https://he.wikisource.org/w/index.php?oldid=2998976) | 11 | 11 |
| [תקנות הגנת הפרטיות (הוראות לעניין מידע שהועבר לישראל מהאזור הכלכלי האירופי)](sources/2934547.txt) | 1704305 | [2934547](https://he.wikisource.org/w/index.php?oldid=2934547) | 9 | 9 |
| [חוק חופש המידע](sources/2971156.txt) | 273362 | [2971156](https://he.wikisource.org/w/index.php?oldid=2971156) | 22 | 22 |
| [תקנות חופש המידע](sources/2932393.txt) | 273363 | [2932393](https://he.wikisource.org/w/index.php?oldid=2932393) | 10 | 10 |
| [תקנות חופש המידע (אגרות)](sources/3087122.txt) | 273364 | [3087122](https://he.wikisource.org/w/index.php?oldid=3087122) | 14 | 14 |
| [תקנות חופש המידע (העמדת מידע על איכות הסביבה לעיון הציבור)](sources/2935152.txt) | 277184 | [2935152](https://he.wikisource.org/w/index.php?oldid=2935152) | 8 | 8 |
| [חוק מבקר המדינה](sources/2966913.txt) | 273371 | [2966913](https://he.wikisource.org/w/index.php?oldid=2966913) | 64 | 60 |
| [חוק חתימה אלקטרונית](sources/3085773.txt) | 285569 | [3085773](https://he.wikisource.org/w/index.php?oldid=3085773) | 42 | 40 |
| [חוק המחשבים](sources/2934553.txt) | 275072 | [2934553](https://he.wikisource.org/w/index.php?oldid=2934553) | 13 | 11 |
| [חוק איסור לשון הרע](sources/2969097.txt) | 275209 | [2969097](https://he.wikisource.org/w/index.php?oldid=2969097) | 29 | 29 |
| **Total** | | | **371** | **344** |

#### Creators and commercial rights

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק זכות יוצרים](sources/3099044.txt) | 256501 | [3099044](https://he.wikisource.org/w/index.php?oldid=3099044) | 98 | 90 |
| [חוק זכויות מבצעים ומשדרים](sources/3099016.txt) | 313069 | [3099016](https://he.wikisource.org/w/index.php?oldid=3099016) | 37 | 37 |
| [חוק העיצובים](sources/2933946.txt) | 337040 | [2933946](https://he.wikisource.org/w/index.php?oldid=2933946) | 131 | 116 |
| [חוק הפטנטים](sources/3087543.txt) | 279257 | [3087543](https://he.wikisource.org/w/index.php?oldid=3087543) | 247 | 242 |
| [פקודת סימני מסחר](sources/2993521.txt) | 316506 | [2993521](https://he.wikisource.org/w/index.php?oldid=2993521) | 99 | 98 |
| [חוק עוולות מסחריות](sources/3085768.txt) | 328986 | [3085768](https://he.wikisource.org/w/index.php?oldid=3085768) | 29 | 26 |
| **Total** | | | **641** | **609** |

#### Companies and competition

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק החברות](sources/3088227.txt) | 6710 | [3088227](https://he.wikisource.org/w/index.php?oldid=3088227) | 572 | 522 |
| [פקודת השותפויות](sources/3086841.txt) | 295545 | [3086841](https://he.wikisource.org/w/index.php?oldid=3086841) | 145 | 145 |
| [חוק התחרות הכלכלית](sources/3022225.txt) | 275336 | [3022225](https://he.wikisource.org/w/index.php?oldid=3022225) | 113 | 101 |
| [חוק מוסר תשלומים לספקים](sources/2934318.txt) | 333400 | [2934318](https://he.wikisource.org/w/index.php?oldid=2934318) | 14 | 14 |
| **Total** | | | **844** | **782** |

#### Credit and payments

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [חוק נתוני אשראי](sources/3039498.txt) | 321197 | [3039498](https://he.wikisource.org/w/index.php?oldid=3039498) | 149 | 145 |
| [חוק שירות מידע פיננסי](sources/3038378.txt) | 457703 | [3038378](https://he.wikisource.org/w/index.php?oldid=3038378) | 165 | 159 |
| [חוק הסדרת העיסוק בשירותי תשלום וייזום תשלום](sources/3085745.txt) | 1705702 | [3085745](https://he.wikisource.org/w/index.php?oldid=3085745) | 137 | 119 |
| [חוק שיקים ללא כיסוי](sources/3080293.txt) | 296467 | [3080293](https://he.wikisource.org/w/index.php?oldid=3080293) | 35 | 35 |
| [חוק המחאת חיובים](sources/2935179.txt) | 320342 | [2935179](https://he.wikisource.org/w/index.php?oldid=2935179) | 13 | 13 |
| **Total** | | | **499** | **471** |

#### Civil remedies and succession

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [פקודת הנזיקין](sources/2966272.txt) | 6612 | [2966272](https://he.wikisource.org/w/index.php?oldid=2966272) | 115 | 109 |
| [חוק הבוררות](sources/2935492.txt) | 6204 | [2935492](https://he.wikisource.org/w/index.php?oldid=2935492) | 73 | 73 |
| [חוק הבוררות המסחרית הבין-לאומית](sources/2934490.txt) | 1714768 | [2934490](https://he.wikisource.org/w/index.php?oldid=2934490) | 48 | 47 |
| [חוק תובענות ייצוגיות](sources/3099010.txt) | 6205 | [3099010](https://he.wikisource.org/w/index.php?oldid=3099010) | 71 | 59 |
| [תקנות תובענות ייצוגיות](sources/2961827.txt) | 285369 | [2961827](https://he.wikisource.org/w/index.php?oldid=2961827) | 22 | 21 |
| [חוק הירושה](sources/2971126.txt) | 283613 | [2971126](https://he.wikisource.org/w/index.php?oldid=2971126) | 185 | 184 |
| [תקנות הירושה](sources/2996768.txt) | 376115 | [2996768](https://he.wikisource.org/w/index.php?oldid=2996768) | 74 | 72 |
| [חוק השליחות](sources/2935406.txt) | 285568 | [2935406](https://he.wikisource.org/w/index.php?oldid=2935406) | 21 | 21 |
| [חוק השומרים](sources/2935403.txt) | 318880 | [2935403](https://he.wikisource.org/w/index.php?oldid=2935403) | 16 | 16 |
| [חוק המתנה](sources/2935487.txt) | 5519 | [2935487](https://he.wikisource.org/w/index.php?oldid=2935487) | 8 | 8 |
| **Total** | | | **633** | **610** |

#### Consumer transactions

| Instrument | Page ID | Revision | Numbered | Selectable |
| --- | ---: | ---: | ---: | ---: |
| [תקנות הגנת הצרכן (אחריות ושירות לאחר מכירה)](sources/2932474.txt) | 275619 | [2932474](https://he.wikisource.org/w/index.php?oldid=2932474) | 24 | 24 |
| [תקנות הגנת הצרכן (חישוב שיעור ריבית שנתי)](sources/2932879.txt) | 290450 | [2932879](https://he.wikisource.org/w/index.php?oldid=2932879) | 14 | 14 |
| [תקנות הגנת הצרכן (פרסומת ודרכי שיווק המכוונים לקטינים)](sources/3001762.txt) | 290451 | [3001762](https://he.wikisource.org/w/index.php?oldid=3001762) | 9 | 9 |
| [תקנות הגנת הצרכן (מכירות באשראי, מכירה מיוחדת ועסקה ברוכלות)](sources/2995204.txt) | 331585 | [2995204](https://he.wikisource.org/w/index.php?oldid=2995204) | 11 | 9 |
| [תקנות הגנת הצרכן (ביטול עסקה)](sources/2980485.txt) | 275164 | [2980485](https://he.wikisource.org/w/index.php?oldid=2980485) | 9 | 9 |
| [חוק המכר (מכר טובין בין-לאומי)](sources/2934229.txt) | 360354 | [2934229](https://he.wikisource.org/w/index.php?oldid=2934229) | 96 | 96 |
| **Total** | | | **163** | **161** |

### Ninth wave · December 2026

The [volunteer workspace](https://volunteer-production-9d45eae4.up.railway.app/?lang=en)
can offer 5,880 new tasks, including 700 schedule items. The picker skips 727
notices. Every new text has at least one run of five sections under one heading,
and 46 have a run of ten.

Before drafts and reservations, there are 3,058 possible starting points for
five sections and 1,367 for ten. Many starts overlap. Taking consecutive groups
from the beginning of each run gives **837 disjoint groups of five** or,
alternatively, **256 disjoint groups of ten**. The tables count disjoint groups
of five. Live availability depends on which sections volunteers claim first.

- **One section.** In [noise prevention regulation 4](sources/3088271.txt#L40),
  test the same noisy renovation at 18:00 on a weekday and on the eve of a
  rest day. Keep the building's residential use explicit.
- **Five sections.** [Real estate broker ethics regulations 2–6](sources/2907268.txt#L24)
  cover professional conduct, undue influence, deception, disclosure and
  explanations. In regulation 5, compare the broker's disclosure duty with
  the duty to present a licence on request.
- **Ten sections.** In [local government ombudsman §§3–12](sources/2933936.txt#L22),
  distinguish a complaint excluded from investigation under §7 from an
  investigation stopped under §10.
- **Repeated numbers.** Small claims procedure has two versions of regulation 5.
  Check the assigned line. Compare the [first text](sources/2996606.txt#L59)
  with the [version for proceedings opened from 11 April 2025](sources/2996606.txt#L65).
  Preserve the date condition in the latter draft.

To reproduce this wave from the matching snapshot, run

```sh
python3 tools/contribute.py stage 358077 369819 276185 286080 322744 284160 284622 319025 295142 \
  279635 293719 320006 328846 328858 227280 1732637 1721852 346371 1704106 \
  314266 325137 358606 314915 314948 295164 316044 325260 318879 282646 283848 \
  285201 284798 346526 295681 294412 5521 321613 372359 279263 \
  287232 318608 316546 350831 280548 359228 311984 312549
```

#### Courts, civil procedure and enforcement

| Instrument | Page ID | Revision | Numbered | Selectable | Groups of five |
| --- | ---: | ---: | ---: | ---: | ---: |
| [תקנות סדר הדין האזרחי](sources/3087778.txt) | 358077 | [3087778](https://he.wikisource.org/w/index.php?oldid=3087778) | 188 | 184 | 26 |
| [תקנות שיפוט בתביעות קטנות (סדרי דין)](sources/2996606.txt) | 369819 | [2996606](https://he.wikisource.org/w/index.php?oldid=2996606) | 20 | 20 | 4 |
| [חוק ההתיישנות](sources/3037791.txt) | 276185 | [3037791](https://he.wikisource.org/w/index.php?oldid=3037791) | 33 | 29 | 4 |
| [חוק ההוצאה לפועל](sources/3099013.txt) | 286080 | [3099013](https://he.wikisource.org/w/index.php?oldid=3099013) | 285 | 271 | 41 |
| [תקנות ההוצאה לפועל](sources/3098761.txt) | 322744 | [3098761](https://he.wikisource.org/w/index.php?oldid=3098761) | 288 | 269 | 39 |
| [חוק בית הדין לעבודה](sources/3103626.txt) | 284160 | [3103626](https://he.wikisource.org/w/index.php?oldid=3103626) | 103 | 90 | 16 |
| [חוק בתי משפט לענינים מינהליים](sources/3099015.txt) | 284622 | [3099015](https://he.wikisource.org/w/index.php?oldid=3099015) | 141 | 118 | 18 |
| [תקנות בתי משפט לענינים מינהליים (סדרי דין)](sources/2972154.txt) | 319025 | [2972154](https://he.wikisource.org/w/index.php?oldid=2972154) | 64 | 64 | 9 |
| [חוק לשכת עורכי הדין](sources/3079007.txt) | 295142 | [3079007](https://he.wikisource.org/w/index.php?oldid=3079007) | 212 | 192 | 26 |
| **Total** | | | **1,334** | **1,237** | **183** |

#### Local government and housing

| Instrument | Page ID | Revision | Numbered | Selectable | Groups of five |
| --- | ---: | ---: | ---: | ---: | ---: |
| [פקודת העיריות](sources/3099011.txt) | 279635 | [3099011](https://he.wikisource.org/w/index.php?oldid=3099011) | 577 | 418 | 58 |
| [צו המועצות המקומיות (מועצות אזוריות)](sources/3085521.txt) | 293719 | [3085521](https://he.wikisource.org/w/index.php?oldid=3085521) | 383 | 325 | 44 |
| [חוק הרשויות המקומיות (בחירות)](sources/2992745.txt) | 320006 | [2992745](https://he.wikisource.org/w/index.php?oldid=2992745) | 174 | 164 | 24 |
| [חוק הרשויות המקומיות (בחירת ראש הרשות וסגניו וכהונתם)](sources/2992743.txt) | 328846 | [2992743](https://he.wikisource.org/w/index.php?oldid=2992743) | 51 | 44 | 7 |
| [חוק הרשויות המקומיות (ממונה על תלונות הציבור)](sources/2933936.txt) | 328858 | [2933936](https://he.wikisource.org/w/index.php?oldid=2933936) | 20 | 20 | 4 |
| [חוק הגנת הדייר](sources/2970724.txt) | 227280 | [2970724](https://he.wikisource.org/w/index.php?oldid=2970724) | 163 | 161 | 26 |
| [תקנות הגנת הדייר (סדרי הדין בבתי הדין לשכירות)](sources/3001764.txt) | 1732637 | [3001764](https://he.wikisource.org/w/index.php?oldid=3001764) | 25 | 25 | 5 |
| [תקנות המתווכים במקרקעין (אתיקה וחובות מקצועיות)](sources/2907268.txt) | 1721852 | [2907268](https://he.wikisource.org/w/index.php?oldid=2907268) | 28 | 28 | 4 |
| [חוק רישום קבלנים לעבודות הנדסה בנאיות](sources/2971173.txt) | 346371 | [2971173](https://he.wikisource.org/w/index.php?oldid=2971173) | 23 | 23 | 4 |
| [תקנות רישום קבלנים לעבודות הנדסה בנאיות (סדרי דין בועדת ערר)](sources/2935027.txt) | 1704106 | [2935027](https://he.wikisource.org/w/index.php?oldid=2935027) | 20 | 20 | 4 |
| **Total** | | | **1,464** | **1,228** | **180** |

#### Finance, securities and organizations

| Instrument | Page ID | Revision | Numbered | Selectable | Groups of five |
| --- | ---: | ---: | ---: | ---: | ---: |
| [חוק ניירות ערך](sources/3088554.txt) | 314266 | [3088554](https://he.wikisource.org/w/index.php?oldid=3088554) | 410 | 394 | 60 |
| [תקנות ניירות ערך (דו"חות תקופתיים ומיידיים)](sources/2991092.txt) | 325137 | [2991092](https://he.wikisource.org/w/index.php?oldid=2991092) | 193 | 179 | 25 |
| [תקנות ניירות ערך (פרטי התשקיף וטיוטת תשקיף – מבנה וצורה)](sources/2977131.txt) | 358606 | [2977131](https://he.wikisource.org/w/index.php?oldid=2977131) | 187 | 178 | 24 |
| [חוק השקעות משותפות בנאמנות](sources/3085744.txt) | 314915 | [3085744](https://he.wikisource.org/w/index.php?oldid=3085744) | 196 | 175 | 24 |
| [חוק הסדרת העיסוק בייעוץ השקעות, בשיווק השקעות ובניהול תיקי השקעות](sources/3085782.txt) | 314948 | [3085782](https://he.wikisource.org/w/index.php?oldid=3085782) | 120 | 104 | 14 |
| [חוק הבנקאות (רישוי)](sources/3104361.txt) | 295164 | [3104361](https://he.wikisource.org/w/index.php?oldid=3104361) | 129 | 117 | 17 |
| [חוק הפיקוח על שירותים פיננסיים (ביטוח)](sources/3079189.txt) | 316044 | [3079189](https://he.wikisource.org/w/index.php?oldid=3079189) | 246 | 217 | 32 |
| [חוק הפיקוח על שירותים פיננסיים (שירותים פיננסיים מוסדרים)](sources/3085738.txt) | 325260 | [3085738](https://he.wikisource.org/w/index.php?oldid=3085738) | 198 | 161 | 20 |
| [חוק הנאמנות](sources/2977122.txt) | 318879 | [2977122](https://he.wikisource.org/w/index.php?oldid=2977122) | 46 | 42 | 7 |
| [חוק העמותות](sources/2997772.txt) | 282646 | [2997772](https://he.wikisource.org/w/index.php?oldid=2997772) | 129 | 125 | 15 |
| [חוק החברות הממשלתיות](sources/3099036.txt) | 283848 | [3099036](https://he.wikisource.org/w/index.php?oldid=3099036) | 167 | 162 | 21 |
| **Total** | | | **2,021** | **1,854** | **259** |

#### Water, energy and environmental protection

| Instrument | Page ID | Revision | Numbered | Selectable | Groups of five |
| --- | ---: | ---: | ---: | ---: | ---: |
| [חוק המים](sources/3017649.txt) | 285201 | [3017649](https://he.wikisource.org/w/index.php?oldid=3017649) | 289 | 262 | 39 |
| [חוק תאגידי מים וביוב](sources/3038007.txt) | 284798 | [3038007](https://he.wikisource.org/w/index.php?oldid=3038007) | 195 | 172 | 21 |
| [חוק משק החשמל](sources/3024580.txt) | 346526 | [3024580](https://he.wikisource.org/w/index.php?oldid=3024580) | 82 | 79 | 12 |
| [חוק אוויר נקי](sources/3088468.txt) | 295681 | [3088468](https://he.wikisource.org/w/index.php?oldid=3088468) | 136 | 124 | 14 |
| [חוק הגנת הסביבה (סמכויות פיקוח ואכיפה)](sources/3059001.txt) | 294412 | [3059001](https://he.wikisource.org/w/index.php?oldid=3059001) | 76 | 58 | 8 |
| [חוק למניעת מפגעים](sources/3017734.txt) | 5521 | [3017734](https://he.wikisource.org/w/index.php?oldid=3017734) | 29 | 25 | 4 |
| [תקנות למניעת מפגעים (מניעת רעש)](sources/3088271.txt) | 321613 | [3088271](https://he.wikisource.org/w/index.php?oldid=3088271) | 21 | 20 | 3 |
| [תקנות למניעת מפגעים (רעש בלתי סביר מציוד בניה)](sources/2931367.txt) | 372359 | [2931367](https://he.wikisource.org/w/index.php?oldid=2931367) | 19 | 19 | 3 |
| [חוק שמירת הסביבה החופית](sources/2975194.txt) | 279263 | [2975194](https://he.wikisource.org/w/index.php?oldid=2975194) | 25 | 21 | 3 |
| **Total** | | | **872** | **780** | **107** |

#### Public and consumer services

| Instrument | Page ID | Revision | Numbered | Selectable | Groups of five |
| --- | ---: | ---: | ---: | ---: | ---: |
| [חוק התקשורת (בזק ושידורים)](sources/3099028.txt) | 287232 | [3099028](https://he.wikisource.org/w/index.php?oldid=3099028) | 265 | 204 | 24 |
| [חוק הדואר](sources/3099017.txt) | 318608 | [3099017](https://he.wikisource.org/w/index.php?oldid=3099017) | 229 | 166 | 19 |
| [חוק התקנים](sources/3104289.txt) | 316546 | [3104289](https://he.wikisource.org/w/index.php?oldid=3104289) | 166 | 165 | 20 |
| [חוק הבטיחות במקומות ציבוריים](sources/2935256.txt) | 350831 | [2935256](https://he.wikisource.org/w/index.php?oldid=2935256) | 27 | 21 | 4 |
| [חוק המועצה להשכלה גבוהה](sources/2966973.txt) | 280548 | [2966973](https://he.wikisource.org/w/index.php?oldid=2966973) | 68 | 68 | 13 |
| [חוק הגנה על עובדים בשעת חירום](sources/3022348.txt) | 359228 | [3022348](https://he.wikisource.org/w/index.php?oldid=3022348) | 29 | 28 | 4 |
| [חוק למניעת אלימות במשפחה](sources/2934375.txt) | 311984 | [2934375](https://he.wikisource.org/w/index.php?oldid=2934375) | 38 | 36 | 7 |
| [חוק שירות המדינה (משמעת)](sources/2966307.txt) | 312549 | [2966307](https://he.wikisource.org/w/index.php?oldid=2966307) | 94 | 93 | 17 |
| **Total** | | | **916** | **781** | **108** |

### Adding another wave

For another wave use the [matching corpus snapshot](../CONTRIBUTING.md#refresh-the-corpus)
and run `python3 tools/contribute.py stage 313885` with one or more Wikisource page IDs.
Review and commit the new source files separately from volunteer drafts. Staging
checks the revision, page title, size, parsed title, registry ID and section count.
Whitespace at line ends is normalized. File names use Wikisource revision IDs.
Inspect provenance independently when accepting a new source. If the site snapshot
advances, reconcile the replaced revision and its drafts before publishing.
Do not copy old approvals or blindly update source hashes.

## Sources and rights

The Hebrew texts in `sources/` come from contributors to the
[Open Law Book on Hebrew Wikisource](https://he.wikisource.org/wiki/ספר_החוקים_הפתוח).
Open a specific version using `https://he.wikisource.org/w/index.php?oldid=REVISION`
with the filename’s number. Texts and derived draft data are shared under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
See the project [notices](../NOTICE.md). The tools are MIT licensed.
