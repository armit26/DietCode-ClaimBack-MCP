"""Insurer Rejection Decoder & Auto-Rebuttal (deterministic, zero LLM calls).

Parses a pasted insurer rejection letter with regex/keyword rules and
cross-checks it against the IRDAI 2024 rules in ``rules/irdai_2024_rules.json``.

Citations are only ever taken from that rules file, so every clause quoted in a
rebuttal is one the team has already verified. Where a denial pattern has no
verified clause in the rules file (e.g. room-rent), the rebuttal argues from the
policy-wording / reasoned-communication requirement instead of inventing a
clause number.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "irdai_2024_rules.json"

MORATORIUM_MONTHS_DEFAULT = 60
MAX_LETTER_CHARS = 20000


# ---------------------------------------------------------------------------
# Demo presets (one-click on stage)
# ---------------------------------------------------------------------------
PRESETS: List[Dict[str, str]] = [
    {
        "id": "moratorium_ped",
        "label": "Moratorium / PED",
        "text": (
            "Dear Policyholder,\n"
            "We regret to inform you that your claim has been repudiated. "
            "Our investigation found that you failed to disclose a pre-existing condition "
            "(hypertension) at the time of proposal. "
            "This amounts to non-disclosure of material facts and misrepresentation under "
            "the policy terms. "
            "Hence the claim stands rejected and no payment is admissible.\n"
            "Grievance Redressal Officer, Sample Health Insurance Co."
        ),
    },
    {
        "id": "room_rent_cut",
        "label": "Room-Rent Cut",
        "text": (
            "Dear Policyholder,\n"
            "Your claim has been partially settled. You occupied a room above your eligible "
            "room-rent limit. Accordingly, a proportionate deduction has been applied to the "
            "entire hospital bill, including pharmacy, medicines, consumables, diagnostics "
            "and surgeon fees. "
            "The balance amount has been disallowed as per the room rent eligibility clause.\n"
            "Claims Department, Sample Health Insurance Co."
        ),
    },
    {
        "id": "stall_45_day",
        "label": "45-Day Stall",
        "text": (
            "Dear Policyholder,\n"
            "Your reimbursement claim is under investigation and will be decided within 45 days "
            "from today. "
            "Consumables and other charges on the bill are being reviewed for duplicate entries "
            "and are pending verification. "
            "No payment can be released until the investigation is complete.\n"
            "Claims Department, Sample Health Insurance Co."
        ),
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _load_rules_by_id() -> Dict[str, dict]:
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {r["rule_id"]: r for r in data.get("rules", [])}


def _format_inr(amount: float) -> str:
    """Indian digit grouping, e.g. 173140 -> 1,73,140."""
    n = int(round(amount))
    sign = "-" if n < 0 else ""
    s = str(abs(n))
    if len(s) <= 3:
        return f"{sign}{s}"
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return f"{sign}{','.join(parts)},{tail}"


def _split_sentences(text: str) -> List[str]:
    chunks = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [c.strip() for c in chunks if c.strip()]


def _find_hits(text: str, patterns: List[str]) -> List[Dict[str, str]]:
    """Return one hit per sentence: the first pattern match in that sentence."""
    hits: List[Dict[str, str]] = []
    for sentence in _split_sentences(text):
        for pat in patterns:
            m = re.search(pat, sentence, flags=re.IGNORECASE)
            if m:
                hits.append({"phrase": m.group(0), "sentence": sentence})
                break
    return hits


# ---------------------------------------------------------------------------
# Detection rules
# ---------------------------------------------------------------------------
_MORATORIUM_PATTERNS = [
    r"non[- ]?disclosure",
    r"fail(?:ed|ure)? to disclose",
    r"not disclosed",
    r"suppress(?:ed|ion)? of (?:material )?facts?",
    r"misrepresent(?:ed|ation)",
    r"concealment|concealed",
    r"pre[- ]?existing (?:disease|condition|illness)",
    r"\bPED\b",
]

_ROOM_RENT_PATTERNS = [
    r"proportionate(?:ly)? (?:deduction|reduction|basis)",
    r"pro[- ]?rata (?:deduction|reduction|basis)",
    r"room[- ]?rent (?:limit|eligibility|cap|capping)",
    r"above (?:your )?eligible room",
    r"room (?:category|rent) (?:upgrade|exceed)",
]

_STALL_PATTERNS = [
    r"\b(?:45|forty[- ]?five)[- ]?(?:calendar )?days?\b",
    r"\b(?:30|60|90)[- ]?(?:calendar )?days? (?:from|to) (?:investigate|decide|settle)",
    r"under (?:detailed )?investigation",
    r"pending (?:investigation|verification)",
]

_DUPLICATE_PATTERNS = [
    r"duplicate (?:entries|charges|items)",
    r"consumables?",
]

_FRAUD_ALLEGED = re.compile(r"\bfraud(?:ulent|ulently)?\b", re.IGNORECASE)


def decode_rejection(
    rejection_text: str,
    continuous_coverage_months: Optional[int] = None,
    duplicate_overcharge_inr: Optional[float] = None,
) -> dict:
    """Decode an insurer rejection letter.

    Returns a dict with ``detected_excuses``, ``irdai_citations``,
    ``rebuttal_paragraph`` and ``violation_count``.
    """
    text = (rejection_text or "").strip()
    if not text:
        raise ValueError("rejection_text must not be empty")
    if len(text) > MAX_LETTER_CHARS:
        raise ValueError(f"rejection_text exceeds {MAX_LETTER_CHARS} characters")

    months = int(continuous_coverage_months) if continuous_coverage_months else 0
    overcharge = float(duplicate_overcharge_inr) if duplicate_overcharge_inr else 0.0
    rules = _load_rules_by_id()

    excuses: List[dict] = []
    citation_ids: List[str] = []
    rebuttal_parts: List[str] = []

    def add_citation(rule_id: str) -> None:
        if rule_id not in citation_ids:
            citation_ids.append(rule_id)

    # 1. Moratorium / PED non-disclosure ------------------------------------
    mor_hits = _find_hits(text, _MORATORIUM_PATTERNS)
    if mor_hits:
        rule = rules["IRDAI_MORATORIUM_60M"]
        threshold = int(rule.get("threshold_months", MORATORIUM_MONTHS_DEFAULT))
        fraud_alleged = bool(_FRAUD_ALLEGED.search(text))
        protected = months >= threshold
        violation = protected and not fraud_alleged
        if protected:
            add_citation("IRDAI_MORATORIUM_60M")
            add_citation("IRDAI_PMC_CRC_REPUDIATION")
            if fraud_alleged:
                note = (
                    f"Letter alleges fraud. The moratorium still applies after {months} months; "
                    "the insurer must show established fraud, not merely non-disclosure."
                )
                rebuttal_parts.append(
                    f"The policy has run for {months} continuous months, beyond the "
                    f"{threshold}-month moratorium. {rule['citation']} permits a challenge on "
                    "grounds of non-disclosure or misrepresentation only where fraud is "
                    "established. The letter asserts fraud without evidence of it being "
                    "established, and we request the supporting evidence and the PMC/CRC "
                    "approval for this repudiation."
                )
            else:
                note = (
                    f"Non-disclosure cannot be used to contest a claim after {months} "
                    f"continuous months (threshold {threshold})."
                )
                rebuttal_parts.append(
                    f"This repudiation rests on alleged non-disclosure of a pre-existing "
                    f"condition. The policy has been in continuous force for {months} months, "
                    f"which exceeds the {threshold}-month moratorium. Under {rule['citation']}, "
                    "no claim is contestable on grounds of non-disclosure or misrepresentation "
                    "after that period except for established fraud, and none has been "
                    "alleged or established. We request that the repudiation be withdrawn and "
                    "the claim settled, and ask for confirmation of PMC/CRC approval of this "
                    "repudiation as required by the Master Circular."
                )
        else:
            if months:
                note = (
                    f"Only {months} continuous months of coverage supplied; below the "
                    f"{threshold}-month moratorium, so non-disclosure may still be contestable."
                )
            else:
                note = (
                    "Continuous coverage months not supplied; moratorium cannot be assessed."
                )
        for h in mor_hits:
            excuses.append(
                {
                    "rule_id": "IRDAI_MORATORIUM_60M",
                    "category": "Moratorium / PED non-disclosure",
                    "matched_phrase": h["phrase"],
                    "sentence": h["sentence"],
                    "violation": violation,
                    "note": note,
                }
            )

    # 2. Proportionate room-rent deduction ----------------------------------
    room_hits = _find_hits(text, _ROOM_RENT_PATTERNS)
    if room_hits:
        add_citation("IRDAI_PMC_CRC_REPUDIATION")
        linked_scope = re.search(
            r"pharmacy|medicines?|consumables?|diagnostics?|surgeon|implant|ot charges|"
            r"entire (?:hospital )?bill|all charges",
            text,
            flags=re.IGNORECASE,
        )
        violation = bool(linked_scope)
        note = (
            "Proportionate deduction applied to charges that are not linked to room category "
            "(pharmacy, medicines, consumables, diagnostics, professional fees)."
            if violation
            else "Room-rent limit cited, but the letter does not show the deduction was applied "
            "beyond room-linked charges."
        )
        for h in room_hits:
            excuses.append(
                {
                    "rule_id": "IRDAI_PMC_CRC_REPUDIATION",
                    "category": "Proportionate room-rent deduction",
                    "matched_phrase": h["phrase"],
                    "sentence": h["sentence"],
                    "violation": violation,
                    "note": note,
                }
            )
        if violation:
            rebuttal_parts.append(
                "The partial settlement applies a proportionate room-rent deduction to the "
                "entire bill. A room-rent limit can only be applied to charges that vary with "
                "the room category; pharmacy, medicines, consumables, diagnostics and "
                "professional fees do not, and deducting from them is an improper blanket "
                "disallowance. Under the Master Circular, a partially disallowed claim must be "
                "communicated in writing with full details citing the specific policy terms "
                f"({rules['IRDAI_PMC_CRC_REPUDIATION']['citation']}). We request a line-by-line "
                "recomputation limited to room-linked charges, citing the exact policy clause "
                "relied upon."
            )

    # 3. 45-day investigation stall (+ duplicate/consumables padding) -------
    stall_hits = _find_hits(text, _STALL_PATTERNS)
    if stall_hits:
        rule = rules["IRDAI_REIMBURSEMENT_15D"]
        days = int(rule.get("threshold_days", 15))
        add_citation("IRDAI_REIMBURSEMENT_15D")
        note = (
            f"Non-cashless claims must be settled within {days} days of submission; a 45-day "
            "investigation window exceeds that statutory limit, and penal interest at "
            f"{rule['penal_interest']['rate']} is payable if the timeline is missed."
        )
        for h in stall_hits:
            excuses.append(
                {
                    "rule_id": "IRDAI_REIMBURSEMENT_15D",
                    "category": "45-day investigation stall",
                    "matched_phrase": h["phrase"],
                    "sentence": h["sentence"],
                    "violation": True,
                    "note": note,
                }
            )
        rebuttal = (
            f"The letter defers a decision for up to 45 days under an 'investigation'. "
            f"{rule['citation']} requires settlement of non-cashless claims within {days} days "
            f"of submission, and if the claim is not settled in time the insurer must "
            f"automatically pay interest at {rule['penal_interest']['rate']} from the date of "
            "receipt of claim intimation until payment. We request settlement within the "
            "statutory period and note that penal interest accrues in the meantime."
        )
        if overcharge > 0:
            rebuttal += (
                f" Our independent RapidFuzz audit of the itemised bill found duplicate "
                f"charges totalling Rs. {_format_inr(overcharge)}; these are documented in "
                "the attached Evidence Pack, so any verification the insurer genuinely needs "
                "can be completed well within the statutory window and is not a ground for "
                "withholding the undisputed balance."
            )
        rebuttal_parts.append(rebuttal)

    dup_hits = _find_hits(text, _DUPLICATE_PATTERNS) if stall_hits else []
    for h in dup_hits:
        excuses.append(
            {
                "rule_id": "IRDAI_REIMBURSEMENT_15D",
                "category": "Consumables / duplicate-entry review used as delay",
                "matched_phrase": h["phrase"],
                "sentence": h["sentence"],
                "violation": True,
                "note": (
                    "Bill review cited as the reason for delay; it does not extend the "
                    f"{rules['IRDAI_REIMBURSEMENT_15D'].get('threshold_days', 15)}-day limit."
                    + (
                        f" RapidFuzz audit found Rs. {_format_inr(overcharge)} in duplicates."
                        if overcharge > 0
                        else ""
                    )
                ),
            }
        )

    citations = [
        {
            "rule_id": rid,
            "name": rules[rid]["name"],
            "citation": rules[rid]["citation"],
            "summary": rules[rid]["summary"],
        }
        for rid in citation_ids
    ]

    violation_count = len({e["category"] for e in excuses if e["violation"]})

    return {
        "detected_excuses": excuses,
        "irdai_citations": citations,
        "rebuttal_paragraph": "\n\n".join(rebuttal_parts),
        "violation_count": violation_count,
    }
