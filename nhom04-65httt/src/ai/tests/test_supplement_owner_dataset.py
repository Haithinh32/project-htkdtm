"""Tests for Commit 27 targeted owner sampling."""

from supplement_owner_dataset import (
    candidate_priority,
    select_candidates
)


def make_row(poster, group, text):
    return {
        "poster_key": poster,
        "split_group": group,
        "source": "chotot",
        "features": {
            "n_listings": 1,
            "n_locations": 1,
            "n_property_types": 1,
            "source_active_ads": None,
            "is_company_ad": None
        },
        "texts": [text]
    }


# 1. Strong broker evidence

def test_broker_priority():
    row = make_row(
        1,
        "cluster:1",
        "Chuyen moi gioi can ho"
    )

    assert candidate_priority(
        row, set()
    ) == ("moi_gioi", 1)


# 2. Strong operator evidence

def test_operator_priority():
    row = make_row(
        2,
        "cluster:2",
        "He thong can ho dich vu"
    )

    assert candidate_priority(
        row, set()
    ) == ("van_hanh_mini", 1)


# 3. Weak candidate is not a verified label

def test_weak_candidate():
    row = make_row(
        3,
        "cluster:3",
        "Cho thue phong tro"
    )

    assert candidate_priority(
        row, {"cluster:3"}
    ) == ("moi_gioi", 3)


# 4. No evidence

def test_no_evidence():
    row = make_row(
        4,
        "cluster:4",
        "Phong tro 25m2"
    )

    assert candidate_priority(
        row, set()
    ) == (None, None)


# 5. Conflicting signals

def test_conflicting_signals():
    row = make_row(
        5,
        "cluster:5",
        "Chinh chu, chuyen moi gioi"
    )

    assert candidate_priority(
        row, set()
    ) == (None, None)


# 6. Exclude existing manifest groups and posters

def test_exclude_reserved():
    original = make_row(
        1,
        "cluster:1",
        "Chinh chu"
    )

    rows = [
        make_row(
            2,
            "cluster:1",
            "Chuyen moi gioi"
        ),
        make_row(
            1,
            "cluster:9",
            "Chuyen moi gioi"
        ),
        make_row(
            3,
            "cluster:3",
            "Chuyen moi gioi"
        )
    ]

    selected, report = select_candidates(
        rows,
        {"rows": [original]},
        {"rows": []}
    )

    assert len(selected) == 1
    assert selected[0]["poster_key"] == 3
    assert report["excluded_existing_rows"] == 2


# 7. Prevent duplicate clusters

def test_unique_clusters():
    rows = [
        make_row(
            1,
            "cluster:1",
            "Chuyen moi gioi"
        ),
        make_row(
            2,
            "cluster:1",
            "Chuyen moi gioi"
        ),
        make_row(
            3,
            "cluster:2",
            "Chuyen moi gioi"
        )
    ]

    selected, report = select_candidates(
        rows,
        {"rows": []},
        {"rows": []}
    )

    groups = {
        row["split_group"]
        for row in selected
    }

    assert len(selected) == 2
    assert len(groups) == 2


# 8. No automatic gold labels

def test_no_automatic_labels():
    rows = [
        make_row(
            1,
            "cluster:1",
            "Chuyen moi gioi"
        )
    ]

    selected, report = select_candidates(
        rows,
        {"rows": []},
        {"rows": []}
    )

    assert len(selected) == 1
    assert "label" not in selected[0]
    assert report["automatic_labels_created"] == 0


# 9. Sampling quota

def test_sampling_quota():
    rows = [
        make_row(
            i,
            f"cluster:{i}",
            "Chuyen moi gioi"
        )
        for i in range(1, 11)
    ]

    selected, report = select_candidates(
        rows,
        {"rows": []},
        {"rows": []},
        per_class=3
    )

    assert len(selected) == 3
    assert report["selected_candidates"]["moi_gioi"] == 3


# 10. Reproducible sampling

def test_reproducible_sampling():
    rows = [
        make_row(
            i,
            f"cluster:{i}",
            "Chuyen moi gioi"
        )
        for i in range(1, 11)
    ]

    first, _ = select_candidates(
        rows,
        {"rows": []},
        {"rows": []},
        per_class=3,
        seed=42
    )

    second, _ = select_candidates(
        rows,
        {"rows": []},
        {"rows": []},
        per_class=3,
        seed=42
    )

    assert first == second