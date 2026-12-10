"""A record that is not finished has to be somebody's.

On 2026-12-10 eleven March stories were found at `labeled` with no label
and no rework row. Every sweep had passed over them. "Finished" was
defined in three places that disagreed, and nowhere listed the statuses
that are not finished -- the list a check for abandoned records needs.

These pin the one list, and the third answer for a status nobody listed.
"""

import pytest

from lnic_contracts import pipeline_rework as rework
from lnic_contracts import pipeline_status as status


def test_the_export_is_final():
    for published in rework.PUBLISHED:
        assert status.standing(status.ARTICLE, published) == status.FINAL


def test_every_status_a_stage_selects_is_in_progress():
    """A status a housekeeping stage reads cannot also be finished."""
    for stage in rework.STAGES:
        record_type = rework.record_type_for(stage)
        for selected in rework.selects(stage):
            assert status.standing(record_type, selected) == status.IN_PROGRESS
            assert status.stage_for(record_type, selected) == stage


def test_no_status_is_on_two_lists():
    for final, waiting, working in (
        (
            status.ARTICLE_FINAL,
            status.ARTICLE_FINAL_AFTER_REVIEW,
            set(status.ARTICLE_IN_PROGRESS),
        ),
        (
            status.LINK_FINAL,
            status.LINK_FINAL_AFTER_REVIEW,
            set(status.LINK_IN_PROGRESS),
        ),
    ):
        assert not final & waiting
        assert not final & working
        assert not waiting & working


def test_a_status_nobody_listed_is_unknown_not_final():
    """A new status read as "finished" by the service that did not add it
    is how a record comes to be nobody's."""
    assert status.standing(status.ARTICLE, "reprocessing") == status.UNKNOWN
    assert status.standing(status.CANDIDATE_LINK, "queued") == status.UNKNOWN
    assert status.standing(status.ARTICLE, None) == status.UNKNOWN
    assert status.standing(status.ARTICLE, "") == status.UNKNOWN


def test_no_phase_gives_a_final_status_by_itself():
    """Rule, 2026-12-10: "no phase can provide a terminal status at least
    until the record has been through a human review."."""
    for found in sorted(status.ARTICLE_FINAL_AFTER_REVIEW):
        assert status.standing(status.ARTICLE, found) == status.IN_PROGRESS, found
        assert status.held_by(status.ARTICLE, found) == status.PERSON
        assert status.stage_for(status.ARTICLE, found) is None
    for found in sorted(status.LINK_FINAL_AFTER_REVIEW):
        assert status.standing(status.CANDIDATE_LINK, found) == status.IN_PROGRESS


def test_a_finding_a_person_reviewed_is_final():
    for found in ("not_article", "fetch_failed", "text_unavailable"):
        assert status.standing(status.ARTICLE, found, reviewed=True) == status.FINAL
    assert (
        status.standing(status.CANDIDATE_LINK, "404", reviewed=True) == status.FINAL
    )


def test_a_kind_is_final_without_a_review():
    """Rule, 2026-12-10: "Wire is a terminal status ... we are not EVER
    going to look at every wire story - just those with low confidence.
    Same for obituary, opinion."."""
    for kind in ("wire", "obituary", "opinion", "weather"):
        assert status.standing(status.ARTICLE, kind) == status.FINAL
        assert status.standing(status.CANDIDATE_LINK, kind) == status.FINAL


def test_the_march_curation_is_final_and_nobodys():
    """A one-time removal from before the console existed; never in a
    review queue (2026-12-10)."""
    assert status.standing(status.ARTICLE, "curated_out") == status.FINAL
    assert "curated_out" not in status.in_progress(status.ARTICLE)


def test_what_is_final_outright_is_the_end_the_kinds_and_expiry():
    assert status.ARTICLE_FINAL == {
        "enriched",
        "enrichment_skipped",
        "expired",
        "curated_out",
        *status.KINDS,
    }
    assert status.LINK_FINAL == {"extracted", "expired", *status.KINDS}


def test_a_review_does_not_finish_what_is_still_being_worked():
    """`reviewed` settles only the findings that wait on it."""
    assert (
        status.standing(status.ARTICLE, "labeled", reviewed=True)
        == status.IN_PROGRESS
    )
    assert status.standing(status.ARTICLE, "enriched") == status.FINAL
    assert (
        status.standing(status.CANDIDATE_LINK, "fetch_failed", reviewed=True)
        == status.UNKNOWN
    )


def test_a_held_story_is_in_progress_and_a_persons():
    """`in_review` is not finished: it is waiting on a person."""
    assert status.standing(status.ARTICLE, "in_review") == status.IN_PROGRESS
    assert status.held_by(status.ARTICLE, "in_review") == status.PERSON
    assert status.stage_for(status.ARTICLE, "in_review") is None


def test_a_link_status_is_not_an_article_status():
    """`article` is a link at rest before its fetch; on an article it is a
    mistake, and a mistake is reported rather than read as finished."""
    assert status.standing(status.CANDIDATE_LINK, "article") == status.IN_PROGRESS
    assert status.standing(status.ARTICLE, "article") == status.UNKNOWN
    assert status.standing(status.CANDIDATE_LINK, "extracted") == status.FINAL
    assert status.standing(status.ARTICLE, "extracted") == status.IN_PROGRESS


def test_a_refetch_is_extractions():
    assert status.stage_for(status.CANDIDATE_LINK, "refetch") == rework.EXTRACT


def test_what_a_rework_row_cannot_move_has_no_stage():
    assert status.stage_for(status.ARTICLE, "extracted") is None
    assert status.stage_for(status.ARTICLE, "paused") is None
    assert status.stage_for(status.CANDIDATE_LINK, "discovered") is None
    assert status.held_by(status.CANDIDATE_LINK, "paused") == status.SOURCE


def test_nobody_holds_a_finished_or_unknown_record():
    with pytest.raises(ValueError, match="final"):
        status.held_by(status.ARTICLE, "enriched")
    with pytest.raises(ValueError, match="unknown"):
        status.held_by(status.ARTICLE, "reprocessing")


def test_the_in_progress_list_is_what_a_check_reads():
    """Everything not final outright: what is being worked, and every
    finding still waiting on a person."""
    articles = set(status.in_progress(status.ARTICLE))
    assert articles == set(status.ARTICLE_IN_PROGRESS) | status.ARTICLE_FINAL_AFTER_REVIEW
    assert {"labeled", "in_review", "not_article", "fetch_failed"} <= articles
    assert not articles & status.ARTICLE_FINAL
    links = set(status.in_progress(status.CANDIDATE_LINK))
    assert {"article", "refetch", "404", "sampled_out"} <= links
    assert not links & status.LINK_FINAL


def test_an_unknown_record_type_is_refused():
    with pytest.raises(ValueError, match="record type"):
        status.standing("source", "active")
