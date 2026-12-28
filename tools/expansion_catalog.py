"""Build reviewable, section-local consequences from the contributed effect text.

Only an authored shared issue in another TSV can relate two decisions. An
unclassified effect asserts its exact proposition, including negations, limits
and violation reports. It does not imply a duty or a prohibition. The mnemonic
after the dot is for navigation; read the full effect in the report.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'contributions'
CATALOG = ROOT / 'consequences'
BASE = ('access', 'early', 'egress', 'late', 'middle', 'planning')

# First explicit cue in the lead claim, longest / negative forms first.
CUES = {
    'deny': (
        r'(?:not|no longer) (?:entitled|eligible)|(?:has|have) no right|no entitlement',
        r'(?:אינ(?:ו|ה|ם|ן)|לא|איננו|איננה) זכאי(?:ת|ם|ות)?|אין (?:לו|לה|להם|להן) זכות',
    ),
    'exempt': (
        r'(?:not|no longer) (?:be )?(?:required|obliged|obligated|mandatory|liable to pay)',
        r'(?:is|are|be|remains) exempt(?:ed)?|(?:does|do) not have to|need not|has no duty',
        r'(?:אינ(?:ו|ה|ם|ן)|לא) (?:חייב|נדרש|צרי[ךכ])(?:ים|ת|ות)?|פטור(?:ים|ה|ות)? (?:מ|ל)[א-ת]+',
    ),
    'forbid': (
        r'(?:may|must|shall|can) not|(?:is|are) (?:not (?:permitted|allowed)|prohibited|forbidden|barred)\b',
        r'prohibits|forbids|bars|is unlawful',
        r'(?:אינ(?:ו|ה|ם|ן)|לא) (?:רשאי(?:ת|ם|ות)?|מותר(?:ת|ים|ות)?)|אסור(?:ה|ים|ות)?|אין ל[א-ת]+',
    ),
    'excludes': (
        r'(?:does|do|shall) not apply|(?:is|are) (?:inapplicable|excluded from|outside the scope)',
        r'(?:אינ(?:ו|ה|ם|ן)|לא) (?:חל|יחול)(?:ה|ים|ות|ו)?',
    ),
    'right': (
        r'(?:is|are|be|remains) (?:entitled|eligible)|(?:has|have) (?:a|the) right to|entitles',
        r'זכאי(?:ת|ם|ות)?',
    ),
    'permit': (
        r'(?!May [0-9])may|(?:is|are) (?:permitted|allowed|authori[sz]ed|empowered|competent) to',
        r'(?:has|have) (?:the )?(?:power|authority) to|empowers|authori[sz]es|permits (?:a|an|the)',
        r'(?:is|are) (?:permitted|allowed)',
        r'רשאי(?:ת|ם|ות)?|מוסמ[ךכ](?:ים|ת|ות)?|מותר(?:ת|ים|ות)?',
    ),
    'duty': (
        r'must|shall|(?:is|are) (?:required|obliged|obligated|bound) to|(?:has|have) (?:a|the) duty to',
        r'requires (?:a|an|the) [^.,:;]{1,70}? to',
        r'חייב(?:ת|ים|ות)?|צריך|צריכ(?:ה|ים|ות)|יש ל[א-ת]+|^על (?:[א-ת]+ ){1,4}ל[א-ת]+',
    ),
}
MATCH = re.compile('|'.join(rf'(?P<{m}>\b(?:{"|".join(forms)})\b)' for m, forms in CUES.items()), re.I)

# Corrections cover subordinate conditions, retrospective findings, and
# readings of the effect not captured by the English and Hebrew cues.
OVERRIDES = {
    'holds': '''
        R3098661L6318
        R2931004L93 R2934082L183 R2934562L26 R2961370L7 R2967452L171 R2967452L212
        R2968540L249 R2970208L58 R2978932L129 R2978932L8 R2996600L318 R3024042L1009
        R3024225L841 R3079192L1107 R3081404L307 R3081404L328 R3082725L557 R3084725L1261
        R3085783L1721 R3098661L1864 R3098661L3697 R3098661L3893 R3098661L4438 R3098661L8286
        R3099035L1818 R3099035L1874 R3099035L2002 R3099039L15 R3099041L2631 R3099041L3327
        R3099041L3520 R3099041L3587 R3099041L3606 R3099041L446 R3099041L4729 R3102746L2646
        R3102746L2703 R3103918L756
    '''.split(),
    'permit': '''
        R2962156L143 R2962156L149 R3024042L695 R3024042L789 R3024042L993 R3099041L948
        R2931004L169 R2931004L249 R2932354L116 R2932409L208 R2933962L308 R2933962L327
        R2933962L429 R2933962L472 R2933962L519 R2934194L70 R2953051L174 R2962156L510
        R2962156L527 R2962156L565 R2962156L675 R2962156L749 R2962156L866 R2962156L922
        R2967323L59 R2967452L105 R2967452L141 R2968536L115 R2968540L310 R2970208L309
        R2970208L312 R2971162L297 R2978932L32 R2984883L88 R2992506L131 R2996600L147
        R2996600L174 R2996600L180 R2996600L194 R2996600L466 R3020664L181 R3024042L1170
        R3024042L477 R3024042L771 R3024042L94 R3024042L941 R3024042L97 R3024225L121
        R3024225L22 R3024225L608 R3024225L619 R3024225L622 R3024225L630 R3024225L687
        R3037792L232 R3037792L88 R3073764L289 R3073764L347 R3073764L374 R3079780L508
        R3079780L593 R3081404L3308 R3081404L3309 R3081404L541 R3081404L615 R3081404L748
        R3081404L807 R3081404L902 R3082725L1045 R3082725L1170 R3082725L363 R3082725L422
        R3082725L494 R3082725L627 R3082725L652 R3082725L684 R3082725L789 R3084725L1086
        R3084725L1108 R3084725L1203 R3084725L187 R3084725L586 R3084725L632 R3084725L781
        R3084725L897 R3084725L921 R3085783L631 R3098661L1302 R3098661L1322 R3098661L2166
        R3098661L3071 R3098661L3340 R3098661L3547 R3098661L3733 R3098661L3804 R3098661L3819
        R3098661L4161 R3098661L4211 R3098661L4455 R3098661L4711 R3098661L4763 R3098661L6202
        R3098661L6559 R3098661L6923 R3098661L6968 R3098661L7805 R3098661L8197 R3098661L855
        R3098664L1011 R3099001L241 R3099035L1018 R3099035L1319 R3099035L1651 R3099035L2377
        R3099035L2504 R3099035L772 R3099035L937 R3099039L1118 R3099039L1735 R3099039L301
        R3099041L1497 R3099041L1520 R3099041L1648 R3099041L1651 R3099041L1654 R3099041L2087
        R3099041L2118 R3099041L2742 R3099041L2971 R3099041L3058 R3099041L3188 R3099041L3286
        R3099041L3294 R3099041L3437 R3099041L3458 R3099041L3644 R3099041L3679 R3099041L378
        R3099041L3928 R3099041L3941 R3099041L3944 R3099041L4135 R3099041L4152 R3099041L4182
        R3099041L4312 R3099041L4318 R3099041L4655 R3099041L494 R3099041L517 R3099041L766
        R3099041L769 R3102746L1716 R3102746L297 R3102746L3486 R3102746L3666 R3102746L5417
        R3103918L1660 R3103918L2067 R3103918L2186 R3103918L829
    '''.split(),
    'duty': '''
        R3098661L3254 R3099035L2261
        R2930855L190 R2931004L166 R2931004L213 R2932354L48 R2932354L88 R2932409L64
        R2932409L69 R2934082L136 R2934418L47 R2934562L31 R2935512L79 R2962156L118
        R2962156L182 R2962156L201 R2962156L241 R2962156L363 R2962156L733 R2962156L801
        R2962156L831 R2962156L855 R2962156L873 R2962156L881 R2962156L906 R2962156L916
        R2965464L224 R2967323L25 R2968536L30 R2968540L252 R2968540L86 R2970208L190
        R2970208L202 R2970208L269 R2970208L301 R2970208L77 R2996600L223 R2996600L374
        R2996634L58 R3020664L142 R3024042L110 R3024042L1286 R3024042L236 R3024042L265
        R3024042L462 R3024042L531 R3024042L686 R3024042L907 R3024225L654 R3024225L661
        R3024225L768 R3079192L193 R3079192L198 R3079192L304 R3081404L199 R3081404L394
        R3081404L466 R3081404L743 R3082725L1130 R3082725L264 R3082725L307 R3082725L327
        R3082725L453 R3082725L473 R3082725L806 R3084725L1097 R3084725L195 R3084725L297
        R3084725L905 R3084941L114 R3084941L1301 R3085783L1846 R3085783L991 R3098661L1517
        R3098661L183 R3098661L2119 R3098661L2354 R3098661L2622 R3098661L2636 R3098661L2672
        R3098661L2713 R3098661L3170 R3098661L3988 R3098661L4199 R3098661L4235 R3098661L4801
        R3098661L4832 R3098661L5425 R3098661L5694 R3098661L5698 R3098661L5975 R3098661L6021
        R3098661L604 R3098661L6063 R3098661L6334 R3098661L6465 R3098661L6484 R3098661L6695
        R3098661L6799 R3098661L6821 R3098664L284 R3098664L48 R3098664L606 R3098664L639
        R3098664L679 R3098664L795 R3099001L466 R3099001L492 R3099001L497 R3099001L505
        R3099035L1101 R3099035L1108 R3099035L1181 R3099035L1446 R3099035L1632 R3099035L195
        R3099035L234 R3099035L302 R3099035L417 R3099035L621 R3099035L670 R3099041L2043
        R3099041L2065 R3099041L2515 R3099041L2596 R3099041L3442 R3099041L3448 R3099041L3721
        R3099041L3741 R3099041L3760 R3099041L4047 R3099041L4055 R3099041L4126 R3099041L4176
        R3099041L4235 R3099041L4315 R3099041L718 R3099041L978 R3102686L82 R3102746L3168
        R3102746L3724 R3102746L4488 R3102746L5309 R3102746L5922 R3102746L6232 R3102746L6267
        R3102746L8026 R3102746L857 R3103918L2092 R3103918L2813 R3103918L2937
    '''.split(),
    'right': '''
        R2962156L50 R2962156L913
        R2933962L350 R2962156L23 R2962156L662 R2962156L679 R3037792L42 R3073764L277
        R3079192L325 R3079780L85 R3081404L3094 R3099041L2520 R3099041L2537 R3103918L1736
        R3103918L621
    '''.split(),
    'forbid': '''
        R2930855L143 R2932354L62 R2935512L129 R2935710L102 R2962156L682 R2962156L808
        R2962156L893 R2981485L19 R2984883L26 R3024042L765 R3024225L763 R3073764L251
        R3079192L259 R3079780L345 R3098661L3745 R3098661L7396
        R3099035L791 R3099039L1178 R3099039L1980 R3099041L5098 R3102746L3611 R3103918L1003
        R3103918L1316 R3103918L1489 R3103918L1986 R3103918L2705 R3103918L979 R3103918L983
    '''.split(),
    'exempt': '''
        R2962156L310
        R2932409L72 R2935537L73 R2962156L297 R2981485L22 R3024042L171 R3084941L778
        R3084941L96 R3098661L6548 R3098661L709 R3099041L4116 R3099041L5116 R3102746L2596
    '''.split(),
    'deny': '''
        R2932409L197 R2932409L211 R2935512L58 R3073764L103 R3082725L369 R3099041L3517
        R3102746L5460 R3103918L1576 R3103918L3292
    '''.split(),
    'excludes': '''
        R3098661L3625 R3099041L449
        R2931004L246 R2962156L718 R2968540L156 R2992506L142 R2996600L424 R3024042L819
        R3024225L33 R3024225L36 R3024225L594 R3073765L208 R3073765L231 R3079780L327
        R3079780L620 R3085783L205 R3085783L955 R3098661L3276 R3098661L3604 R3098661L7939
        R3098664L98 R3099035L2244 R3103918L144 R3103918L2830 R3103918L3598 R3103918L3981
        R3103918L904 R3103918L916
    '''.split(),
}
CORRECTIONS = {key: mode for mode, keys in OVERRIDES.items() for key in keys}
if len(CORRECTIONS) != sum(map(len, OVERRIDES.values())):
    raise ValueError('Duplicate mode override')

# Secondary modal verbs can refer to another actor, a conditional permission
# or a failed prerequisite. These overrides describe the actual positive
# branch of each submitted predicate. The report includes the reason.
REVIEWED = (
    ('holds', 'Ineligibility describes the plea. The result concerns availability of a defence.',
     ('R2933946L369').split()),
    ('holds', 'Registration makes the ordinance applicable even where registration was optional.',
     ('R3086841L50').split()),
    ('holds', 'A potential restraint of competition triggers classification as a party to the arrangement.',
     ('R3022225L119').split()),
    ('holds', 'The result confirms compliance with the specified publication channels.',
     ('R3022225L626').split()),
    ('holds', 'The trigger identifies an administrative violation.',
     ('R3038378L941').split()),
    ('deny', 'The claimant loses the specified remedy or cannot recover on the stated ground.',
     ('R2934229L218 R2934229L236 R2934229L437 R2966272L201 R2966272L378 R2966272L403 '
      'R2971126L304 R3088227L2519').split()),
    ('deny', 'The modeled actor lacks the exclusive professional right.',
     ('R3087543L1018').split()),
    ('right', 'The modeled effect is a scoped right or entitlement.',
     ('R2933946L225 R2993521L296 R2993521L300 R3081404L49 R3088227L867 R3098664L1056 '
      'R3099016L35 R3099016L46').split()),
    ('exempt', 'The stated requirement is waived or is not yet binding.',
     ('R2934229L311 R3024042L625 R3087543L774 R3102746L2349').split()),
    ('excludes', 'The stated ground or requirement is inapplicable under these conditions.',
     ('R2933946L197 R3085773L318 R3088227L565 R3098664L534').split()),
    ('excludes', 'The disqualifying bar does not apply. Other conditions remain open.',
     ('R3085773L214 R3087543L1187 R3087543L436').split()),
    ('permit', 'The provision expressly authorizes the action subject to the conditions tested.',
     ('R2966272L79 R2971126L736 R2971156L170 R2993521L106 R2993521L193 R2993521L552 '
      'R2996768L322 R3038378L178 R3039498L125 R3080293L210 R3085768L124 R3085768L133 '
      'R3085773L271 R3087543L690 R3088227L1818 R3088227L2351 R3098661L4673 R3098661L5185 '
      'R3099001L105 R3099041L3816 R3099041L3902 R3099041L4995 R3099044L399 R3099044L435 '
      'R3102746L2092 R3103918L2849 R3103918L4023').split()),
    ('duty', 'The rule assigns the payment or expense to a specified party.',
     ('R2935492L184 R2935492L255 R2935710L83 R2966272L253 R2993521L572 R2998976L35 '
      'R3087543L795 R3088227L1629 R3099001L320 R3099039L215 R3099041L4944').split()),
    ('duty', 'The rule assigns the obligation to the specified actor.',
     ('R2932474L115 R2984883L97 R2996768L240 R2998978L67 R3081404L674 R3084725L1154 '
      'R3085783L566 R3086841L405 R3086841L582 R3087543L273 R3088227L1202 R3088227L1211 '
      'R3088227L1807 R3088227L2347 R3088227L3282 R3088227L466 R3088227L665 R3099039L1107 '
      'R3099041L2880 R3099041L756 R3102746L4128').split()),
    ('duty', 'The procedure requires the specified approval or safeguard.',
     ('R2966913L206 R3086841L615 R3088227L1671 R3088227L1689 R3088227L1741 R3088227L2460 '
      'R3088227L2484 R3088227L2488 R3098661L3934').split()),
    ('forbid', 'The provision blocks the specified action under the modeled conditions.',
     ('R2934229L428 R2934490L138 R2966272L314 R2966272L95 R2966913L249 R2971156L161 '
      'R2996768L360 R3038378L392 R3039498L166 R3039498L180 R3039498L853 R3039498L902 '
      'R3085773L53 R3087543L949 R3088207L970 R3088227L1426 R3088227L1845 R3088227L2416 '
      'R3088227L681 R3088227L722 R3088227L731 R3088227L742 R3088227L762 R3099010L159 '
      'R3099016L78 R3102746L2114 R3102746L2333 R3102746L475 R3102746L4843 R3102746L5095 '
      'R3102746L956').split()),
    ('forbid', 'The trigger captures a prohibited act performed without a required prerequisite.',
     ('R3099039L1044 R3099039L1058 R3099039L1639 R3099039L509 R3099039L559 R3099039L567 '
      'R3102746L1569 R3102746L2354 R3102746L2499 R3102746L2511 R3102746L5054 R3102746L5066 '
      'R3102746L5106 R3102746L5112').split()),
    ('excludes', 'The trigger captures an order exceeding 120 days, outside the stated power.',
     ('R3099039L1083').split()),
    ('excludes', 'The trigger captures a temporary licence exceeding the stated six-month power.',
     ('R3102746L2463').split()),
    ('excludes', 'The decision lacks reasons or a hearing. The stated basis for authority does not cover it.',
     ('R3099039L1050').split()),
    ('excludes', 'The modeled employee is acting outside the places specified by regulation.',
     ('R3099039L1629').split()),
    ('holds', 'The minister has already imposed the condition. The trigger reports missing proof.',
     ('R3099039L1615').split()),
)
REASONS = {}
for mode, reason, keys in REVIEWED:
    for key in keys:
        if key in CORRECTIONS:
            raise ValueError(f'Duplicate mode override for {key}')
        CORRECTIONS[key] = mode
        REASONS[key] = reason

# Hebrew letters, with final forms, in Unicode order. Only the mnemonic
# uses transliteration. The original Unicode statement is always retained.
LETTERS = str.maketrans(dict(zip('אבגדהוזחטיךכלםמןנסעףפץצקרשת',
                                'a b g d h v z kh t y kh k l m m n n s e f p ts ts q r sh t'.split())))
OMIT = set('the a an this that for of and on in to by from with under within is are whether tests '
           'section item paragraph regulation at or has have when if as be its it shall must may '
           'נבדק אם את של לפי או סעיף תקנה על יש רשאי רשאית אסור חייב חייבת זכאי זכאית'.split())


def project(key, effect):
    # Ignore explanatory sentences that often contain unrelated modal verbs.
    claim = re.split(r'(?<!\b[§A-Z])\.\s+|\n|;', ' '.join(effect.split()), maxsplit=1)[0]
    match = MATCH.search(claim)
    mode, basis = (match.lastgroup, match[0]) if match else ('holds', 'whole proposition')
    if key in CORRECTIONS:
        mode, basis = CORRECTIONS[key], REASONS.get(key, f'reviewed override of {mode} ({basis})')
    words = [w.translate(LETTERS) for w in re.findall('[a-z0-9א-ת]+', claim.lower()) if w not in OMIT]
    while len(words) > 1 and len('_'.join(words[:10])) > 80:
        words = words[:min(10, len(words)) - 1]
    mnemonic = '_'.join(words[:10])[:80]
    if not mnemonic or mnemonic[0].isdigit():
        mnemonic = ('claim_' + mnemonic).rstrip('_')
    return mode, key.lower() + '.' + mnemonic, basis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true', help='Rewrite TSV for all non-baseline drafts')
    action.add_argument('--explain', metavar='KEY', help='Show the text and choice of mode for one draft')
    args = parser.parse_args()
    out = CATALOG / 'expansion.tsv'
    baseline = {line.split('\t')[0] for name in BASE
                for line in (CATALOG / f'{name}.tsv').read_text(encoding='utf-8').splitlines()[1:]}
    if args.write:
        keys = {p.stem for p in (ROOT / 'drafts').glob('*.json')} - baseline
    else:
        keys = {line.split('\t')[0] for line in out.read_text(encoding='utf-8').splitlines()[1:]}
    if args.explain and args.explain not in keys:
        parser.error('Not an expansion draft')
    if baseline & keys or CORRECTIONS.keys() - keys:
        parser.error('Overlapping baseline or stale override')
    lines = ['key\tmode\tatom']
    modes = Counter()
    for key in sorted(keys):
        effect = json.loads((ROOT / 'drafts' / f'{key}.json').read_text(encoding='utf-8'))['effect']
        mode, atom, basis = project(key, effect)
        if key == args.explain:
            print(key, mode, atom, basis, effect, sep='\n')
            return
        modes[mode] += 1
        lines.append(f'{key}\t{mode}\t{atom}')
    contents = '\n'.join(lines) + '\n'
    if args.write:
        out.write_text(contents, encoding='utf-8')
    elif contents != out.read_text(encoding='utf-8'):
        parser.error('Expansion mapping differs from effect projections')
    print(len(keys), dict(modes))


if __name__ == '__main__':
    main()
