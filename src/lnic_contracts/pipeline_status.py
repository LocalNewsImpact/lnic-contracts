"""Which statuses are final, and who holds a record that is not.

WHAT THIS IS FOR
----------------
A record that is not at a final status has to be somebody's: a stage that
will select it, or a person who has it in a queue. One that is nobody's
stays where it is for ever, and nothing reports it. On 2026-12-10 eleven
March stories were found at `labeled` with no label and no rework row;
every sweep had passed over them, because each sweep asked a narrower
question ("did a person rule on it", "is its link at `extracted`") and
none asked the one that matters: is this record finished, and if not,
who has it.

That question needs one list of what "finished" means. There were three,
and they disagreed:

    datadesk  review/reconcile.py     TERMINAL  3 statuses
    crawler   enrichment/repository   TERMINAL_STATUSES  3 others
    datadesk  review/geography.py     TERMINAL_DISPOSITIONS  9

None listed the statuses that are NOT final, which is the list a check
for abandoned records is built from.

THE THIRD ANSWER
----------------
`standing` answers FINAL, IN_PROGRESS or UNKNOWN. A status neither list
names is UNKNOWN and is never treated as final: a new status added by one
service and read as "finished" by the other is exactly how a record comes
to be nobody's. An unknown status is reported, by name.

A FINAL STATUS IS NOT REOPENED
------------------------------
Rule, 2026-12-10: "decisions that have already been made ... are
terminal. I only care about stories that are still not in a terminal
status." No sweep, check or repair built on this module moves a record
out of a final status. A person's decision in the console does, and
nothing else.
"""

from __future__ import annotations

from lnic_contracts import pipeline_rework

CANDIDATE_LINK = pipeline_rework.CANDIDATE_LINK
ARTICLE = pipeline_rework.ARTICLE

FINAL = "final"
IN_PROGRESS = "in_progress"
UNKNOWN = "unknown"

#: Who holds a record that is not finished.
CLEANING = "cleaning"  # runs inside extraction; housekeeping carries it
VERIFICATION = "verification"  # the pipeline's own cron, not housekeeping
PERSON = "person"  # a review queue, or a ruling only a person can make
SOURCE = "source"  # waits on its publisher being resumed, or expires

#: Article statuses that are not final, and who holds each. A housekeeping
#: stage name means that stage selects it (`pipeline_rework.SELECTS`).
ARTICLE_IN_PROGRESS: dict[str, str] = {
    "extracted": CLEANING,
    "cleaned": pipeline_rework.CLASSIFY,
    "local": pipeline_rework.CLASSIFY,
    "labeled": pipeline_rework.ENRICH,
    "in_review": PERSON,
    "paused": PERSON,
}

#: Link statuses that are not final. `refetch` is extraction's too: the
#: work queue claims `article` and `refetch` alike.
LINK_IN_PROGRESS: dict[str, str] = {
    "discovered": VERIFICATION,
    "verification_uncertain": VERIFICATION,
    "article": pipeline_rework.EXTRACT,
    "refetch": pipeline_rework.EXTRACT,
    "paused": SOURCE,
}

#: THE RULE. No phase gives a record a final status by itself.
#:
#: 2026-12-10: "no phase can provide a terminal status at least until the
#: record has been through a human review." The pipeline is a flowchart:
#: each step has checks, a failed check has an outcome, and under every
#: outcome is a review queue. A status a phase writes when a check fails
#: -- wire, not_article, fetch_failed, text_unavailable, any of them -- is
#: that phase's finding, waiting in a queue. It becomes final when a
#: person has reviewed the record or sent it back, and not before.
#:
#: So only two things are final outright:
#:
#:   the end of the flowchart   an article in the export
#:                              (`pipeline_rework.PUBLISHED`); a link
#:                              that was fetched (`extracted`)
#:   the expiry rule            `expired`. That rule is a person's, made
#:                              once for every record it covers
#:                              (2026-12-09), not a phase's finding.
#:
#:   a kind                     `wire`, `obituary`, `opinion`, `weather`.
#:                              2026-12-10: "Wire is a terminal status
#:                              ... we are not EVER going to look at
#:                              every wire story - just those with low
#:                              confidence. Same for obituary, opinion."
#:                              The review queue picks the doubtful ones
#:                              by its own rule; the status is final
#:                              whether or not it picked this one.
#:
#:   the March curation         `curated_out`. A one-time removal made
#:                              from a hand-curated sheet before the
#:                              console existed. It will not be written
#:                              again, and it is in no review queue
#:                              (2026-12-10).
#:
#: Everything else a phase can write is in `*_FINAL_AFTER_REVIEW`.
KINDS: frozenset[str] = frozenset({"wire", "obituary", "opinion", "weather"})

ARTICLE_FINAL: frozenset[str] = frozenset(
    {*pipeline_rework.PUBLISHED, "expired", "curated_out", *KINDS}
)

LINK_FINAL: frozenset[str] = frozenset({"extracted", "expired", *KINDS})

#: Statuses that are final ONLY once a person has reviewed the record or
#: sent it back; until then the record is in progress and a person's.
#: The status alone cannot say which, so the caller has to
#: (`standing(..., reviewed=...)`): reviewed means the record carries a
#: review decision or has ever had a rework row.
ARTICLE_FINAL_AFTER_REVIEW: frozenset[str] = frozenset(
    {
        "non_english",
        "not_article",
        "section_front",
        "out_of_scope",
        "paywall",
        "duplicate",
        "no_story_text",
        "text_unavailable",
        "not_found",
        "fetch_failed",
    }
)

LINK_FINAL_AFTER_REVIEW: frozenset[str] = frozenset(
    {
        "non_english",
        "not_article",
        "paywall",
        "duplicate",
        "sampled_out",
        "filtered",
        "skipped",
        "no_story_text",
        "pdf_document",
        "not_found",
        "404",
        "410",
        "proxy_blocked",
    }
)

_IN_PROGRESS = {ARTICLE: ARTICLE_IN_PROGRESS, CANDIDATE_LINK: LINK_IN_PROGRESS}
_FINAL = {ARTICLE: ARTICLE_FINAL, CANDIDATE_LINK: LINK_FINAL}
_AFTER_REVIEW = {
    ARTICLE: ARTICLE_FINAL_AFTER_REVIEW,
    CANDIDATE_LINK: LINK_FINAL_AFTER_REVIEW,
}


def standing(record_type: str, status: str | None, *, reviewed: bool = False) -> str:
    """FINAL, IN_PROGRESS or UNKNOWN for a record of this type and status.

    A missing status is UNKNOWN, not final: a record with no status is
    selected by nothing and has been decided by nobody.

    `reviewed`: the record carries a review decision or has ever had a
    rework row. It decides every status a phase writes when a check
    fails (`*_FINAL_AFTER_REVIEW`), and it defaults to False so that a caller who does not know is told the
    record is still in progress, never that it is finished.
    """
    _known(record_type)
    if status in _FINAL[record_type]:
        return FINAL
    if status in _AFTER_REVIEW[record_type]:
        return FINAL if reviewed else IN_PROGRESS
    if status in _IN_PROGRESS[record_type]:
        return IN_PROGRESS
    return UNKNOWN


def in_progress(record_type: str) -> tuple[str, ...]:
    """The statuses of this record type that are not final, sorted."""
    _known(record_type)
    return tuple(sorted(_holders(record_type)))


def held_by(record_type: str, status: str) -> str:
    """Who holds a record at this in-progress status.

    A housekeeping stage name, or CLEANING, VERIFICATION, PERSON, SOURCE.
    Raises for a status that is final or unknown: nobody holds a finished
    record, and an unknown one has to be reported rather than assigned.
    """
    _known(record_type)
    try:
        return _holders(record_type)[status]
    except KeyError:
        raise ValueError(
            f"{status!r} is not an in-progress {record_type} status "
            f"({standing(record_type, status)}): one of "
            f"{in_progress(record_type)}"
        ) from None


def stage_for(record_type: str, status: str) -> str | None:
    """The housekeeping stage that takes a record at this status, or None.

    None where the record is held by something a rework row cannot move:
    a person, verification, cleaning, or a paused publisher.
    """
    holder = held_by(record_type, status)
    return holder if holder in pipeline_rework.STAGES else None


def _holders(record_type: str) -> dict[str, str]:
    """Every status that can be in progress, with who holds it: the ones
    a stage or queue is working, and the findings waiting on a person."""
    waiting = dict.fromkeys(_AFTER_REVIEW[record_type], PERSON)
    return {**waiting, **_IN_PROGRESS[record_type]}


def _known(record_type: str) -> None:
    if record_type not in pipeline_rework.RECORD_TYPES:
        raise ValueError(
            f"{record_type!r} is not a record type. "
            f"One of {pipeline_rework.RECORD_TYPES}."
        )
