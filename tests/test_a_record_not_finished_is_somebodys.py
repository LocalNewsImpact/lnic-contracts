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


def test_no_status_is_both_final_and_in_progress():
    assert not status.ARTICLE_FINAL & set(status.ARTICLE_IN_PROGRESS)
    assert not status.ARTICLE_FINAL & set(status.ARTICLE_FINAL_AFTER_REVIEW)
    assert not set(status.ARTICLE_IN_PROGRESS) & set(
        status.ARTICLE_FINAL_AFTER_REVIEW
    )
    assert not status.LINK_FINAL & set(status.LINK_IN_PROGRESS)


def test_a_status_nobody_listed_is_unknown_not_final():
    """A new status read as "finished" by the service that did not add it
    is how a record comes to be nobody's."""
    assert status.standing(status.ARTICLE, "reprocessing") == status.UNKNOWN
    assert status.standing(status.CANDIDATE_LINK, "queued") == status.UNKNOWN
    assert status.standing(status.ARTICLE, None) == status.UNKNOWN
    assert status.standing(status.ARTICLE, "") == status.UNKNOWN


def test_a_decided_kind_is_final():
    """Rule, 2026-12-10: a decision already made is terminal."""
    for decided in ("wire", "curated_out", "not_article"):
        assert status.standing(status.ARTICLE, decided) == status.FINAL


def test_a_failed_fetch_nobody_reviewed_is_not_final():
    """Rule, 2026-12-10: "fetch_failed is not an automatic final ruling
    unless it has been through a manual review or rewind first."."""
    assert status.standing(status.ARTICLE, "fetch_failed") == status.IN_PROGRESS
    assert (
        status.standing(status.ARTICLE, "fetch_failed", reviewed=False)
        == status.IN_PROGRESS
    )
    assert status.held_by(status.ARTICLE, "fetch_failed") == status.PERSON
    assert status.stage_for(status.ARTICLE, "fetch_failed") is None


def test_a_failed_fetch_after_a_review_or_rewind_is_final():
    assert (
        status.standing(status.ARTICLE, "fetch_failed", reviewed=True)
        == status.FINAL
    )


def test_a_review_does_not_finish_what_is_still_being_worked():
    """`reviewed` settles only the statuses that wait on it."""
    assert (
        status.standing(status.ARTICLE, "labeled", reviewed=True)
        == status.IN_PROGRESS
    )
    assert status.standing(status.ARTICLE, "wire", reviewed=False) == status.FINAL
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
        status.held_by(status.ARTICLE, "wire")
    with pytest.raises(ValueError, match="unknown"):
        status.held_by(status.ARTICLE, "reprocessing")


def test_the_in_progress_list_is_what_a_check_reads():
    assert status.in_progress(status.ARTICLE) == (
        "cleaned",
        "extracted",
        "fetch_failed",
        "in_review",
        "labeled",
        "local",
        "paused",
    )
    assert status.in_progress(status.CANDIDATE_LINK) == (
        "article",
        "discovered",
        "paused",
        "refetch",
        "verification_uncertain",
    )


def test_an_unknown_record_type_is_refused():
    with pytest.raises(ValueError, match="record type"):
        status.standing("source", "active")
