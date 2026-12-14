"""Tests for Commit 28 Owner Score evidence audit."""

from audit_owner_evidence import (
    group_id,
    summarize_coverage
)


def make_row(poster, cluster=None, source="chotot"):

    return {
        "poster_key": poster,
        "owner_cluster_id": cluster,
        "source": source
    }


def make_reserved(poster, group):

    return {
        "poster_key": poster,
        "split_group": group
    }


# ============================================================
# 1. GROUP ID
# ============================================================

def test_cluster_group_id():

    row = make_row(1, 10)

    assert group_id(row) == "cluster:10"


def test_poster_group_fallback():

    row = make_row(1)

    assert group_id(row) == "poster:1"


# ============================================================
# 2. EMPTY EVIDENCE
# ============================================================

def test_empty_evidence():

    result = summarize_coverage(
        [],
        {"rows": []},
        {"rows": []},
        {"rows": []}
    )

    assert result["matched_posters"] == 0

    assert result["matched_split_groups"] == 0

    assert result["new_groups_with_description"] == 0


# ============================================================
# 3. EXISTING MANUAL GROUPS
# ============================================================

def test_reserved_group_coverage():

    manifest = {
        "rows": [
            make_reserved(1, "cluster:10"),
            make_reserved(2, "cluster:20")
        ]
    }

    result = summarize_coverage(
        [
            make_row(1, 10),
            make_row(2, 20),
            make_row(3, 30)
        ],
        manifest,
        {"rows": []},
        {"rows": []}
    )

    assert result["reserved_manual_groups"] == 2

    assert result["reserved_groups_with_description"] == 2

    assert result["new_groups_with_description"] == 1


# ============================================================
# 4. GOLD COVERAGE
# ============================================================

def test_gold_group_coverage():

    manifest = {
        "rows": [
            make_reserved(1, "cluster:10"),
            make_reserved(2, "cluster:20")
        ]
    }

    gold = {
        "rows": [
            make_reserved(1, "cluster:10")
        ]
    }

    result = summarize_coverage(
        [
            make_row(1, 10),
            make_row(2, 20)
        ],
        manifest,
        gold,
        {"rows": []}
    )

    assert result["gold_groups_with_description"] == 1

    assert (
        result[
            "reserved_without_gold_with_description"
        ] == 1
    )


# ============================================================
# 5. WEAK CANDIDATE COVERAGE
# ============================================================

def test_weak_group_coverage():

    weak = {
        "rows": [
            make_reserved(3, "cluster:30"),
            make_reserved(4, "cluster:40")
        ]
    }

    result = summarize_coverage(
        [make_row(3, 30)],
        {"rows": []},
        {"rows": []},
        weak
    )

    assert result["weak_candidates"] == 2

    assert result["weak_groups_with_description"] == 1

    assert result["weak_posters_with_description"] == 1


# ============================================================
# 6. DEDUPLICATE CLUSTERS
# ============================================================

def test_unique_split_groups():

    result = summarize_coverage(
        [
            make_row(1, 10),
            make_row(2, 10),
            make_row(3, 20)
        ],
        {"rows": []},
        {"rows": []},
        {"rows": []}
    )

    assert result["matched_posters"] == 3

    assert result["matched_split_groups"] == 2


# ============================================================
# 7. SOURCE STATISTICS
# ============================================================

def test_source_statistics():

    result = summarize_coverage(
        [
            make_row(1, 10, "chotot"),
            make_row(2, 20, "chotot"),
            make_row(3, 30, "phongtro123")
        ],
        {"rows": []},
        {"rows": []},
        {"rows": []}
    )

    assert result["matched_posters_by_source"] == {
        "chotot": 2,
        "phongtro123": 1
    }


# ============================================================
# 8. CROSS-SOURCE CLUSTER
# ============================================================

def test_cross_source_cluster():

    manifest = {
        "rows": [
            make_reserved(1, "cluster:10")
        ]
    }

    result = summarize_coverage(
        [
            make_row(2, 10, "phongtro123")
        ],
        manifest,
        {"rows": []},
        {"rows": []}
    )

    assert result["reserved_groups_with_description"] == 1

    assert result["reserved_posters_with_description"] == 0

    assert result["new_groups_with_description"] == 0