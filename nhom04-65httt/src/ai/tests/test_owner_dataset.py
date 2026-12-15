
import copy
import pytest

from owner_dataset import (
    GROUPS,
    ABSTAIN,
    group_id,
    mask_text,
    make_bundle,
    eligible_rows,
    select_sample,
    import_annotations,
    write_json
)


# ============================================================
# 1. DU LIEU GIA LAP PHUC VU KIEM THU
# ============================================================

def poster(
    key,
    source="chotot",
    cluster=None,
    texts=None
):

    return {

        "poster_key": key,

        "source": source,

        "owner_cluster_id": cluster,

        "n_listings": 2,

        "n_locations": 1,

        "n_property_types": 1,

        "source_active_ads": None,

        "is_company_ad": True,

        "texts": (

            ["Cho thuê phòng trọ"]

            if texts is None

            else texts
        )
    }


def annotated(task, *labels):

    task = copy.deepcopy(task)

    task["annotations"] = [

        {
            "result": [

                {
                    "from_name": "poster_group",

                    "type": "choices",

                    "value": {

                        "choices": [label]
                    }
                }
            ]
        }

        for label in labels
    ]

    return task


def bundle():

    return make_bundle(

        [
            poster(1),

            poster(2, "phongtro123")
        ],

        per_source=1
    )


# ============================================================
# 2. KIEM TRA LOC THONG TIN LIEN HE
# ============================================================

def test_mask_text():

    text = mask_text(
        "LH 090 123 4567, "
        "example@example.invalid "
        "https://example.invalid"
    )

    assert "090" not in text

    assert "example.invalid" not in text

    assert "[SĐT]" in text

    assert "[EMAIL]" in text

    assert "[LINK]" in text


# ============================================================
# 3. KIEM TRA MA CUM
# ============================================================

def test_group_namespace():

    assert group_id(

        poster(1, cluster=7)

    ) == group_id(

        poster(2, cluster=7)
    )

    assert group_id(

        poster(7)

    ) != group_id(

        poster(1, cluster=7)
    )


# ============================================================
# 4. KIEM TRA LAY MAU KHONG TRUNG CUM
# ============================================================

def test_distinct_groups_and_balanced_sources():

    rows = [

        poster(1, cluster=99),

        poster(2, "phongtro123", 99),

        poster(3),

        poster(4, "phongtro123")
    ]

    manifest, tasks, report = make_bundle(

        rows,

        1,

        42
    )

    assert len(tasks) == 2

    assert report["samples_by_source"] == {

        "chotot": 1,

        "phongtro123": 1
    }

    assert len({

        r["split_group"]

        for r in manifest["rows"]

    }) == 2


# ============================================================
# 5. KIEM TRA KHA NANG TAI LAP
# ============================================================

def test_reproducible_selection():

    rows = eligible_rows([

        poster(i)

        for i in range(1, 9)
    ])

    assert select_sample(

        rows, 3, 42

    ) == select_sample(

        list(reversed(rows)), 3, 42
    )


# ============================================================
# 6. KIEM TRA GIOI HAN NAM TIEU DE
# ============================================================

def test_missing_texts_and_max_five():

    rows = eligible_rows([

        poster(1, texts=[]),

        poster(
            2,
            texts=[
                str(i)
                for i in range(8)
            ]
        )
    ])

    assert len(rows) == 1

    assert len(rows[0]["texts"]) == 5


# ============================================================
# 7. KIEM TRA BAO TOAN DAC TRUNG
# ============================================================

def test_feature_preservation_without_label_leakage():

    manifest, tasks, _ = bundle()

    assert (

        manifest["rows"][0]["features"][
            "source_active_ads"
        ]

        is None
    )

    assert (

        manifest["rows"][0]["features"][
            "is_company_ad"
        ]

        is True
    )

    assert "is_company_ad" not in str(tasks)

    assert "poster_key" not in str(tasks)

    assert "label" not in manifest["rows"][0]


# ============================================================
# 8. KIEM TRA BON NHOM NGUOI DANG
# ============================================================

@pytest.mark.parametrize(
    "label",
    GROUPS
)
def test_valid_manual_label(label):

    manifest, tasks, _ = bundle()

    dataset, report = import_annotations(

        manifest,

        [
            annotated(tasks[0], label)
        ]
    )

    assert dataset["rows"][0]["label"] == label

    assert (

        dataset["rows"][0]["label_source"]

        == "manual"
    )

    assert report["accepted_labels"] == 1

    assert report["status_counts"]["unreviewed"] == 1


# ============================================================
# 9. KIEM TRA NHAN MAU THUAN
# ============================================================

def test_abstain_and_conflict():

    manifest, tasks, _ = bundle()

    dataset, report = import_annotations(

        manifest,

        [

            annotated(
                tasks[0],
                ABSTAIN
            ),

            annotated(
                tasks[1],
                GROUPS[0],
                GROUPS[1]
            )
        ]
    )

    assert not dataset["rows"]

    assert report["status_counts"]["abstained"] == 1

    assert report["status_counts"]["conflicting"] == 1


# ============================================================
# 10. KIEM TRA NHAN BI HUY VA KHONG HOP LE
# ============================================================

def test_cancelled_and_invalid():

    manifest, tasks, _ = bundle()

    a = annotated(

        tasks[0],

        GROUPS[0]
    )

    a["annotations"][0]["was_cancelled"] = True

    _, report = import_annotations(

        manifest,

        [

            a,

            annotated(
                tasks[1],
                "unknown"
            )
        ]
    )

    assert report["status_counts"]["unreviewed"] == 1

    assert report["status_counts"]["invalid_annotation"] == 1


# ============================================================
# 11. KHONG DUNG DU DOAN LAM NHAN CHUAN
# ============================================================

def test_prediction_is_not_manual_annotation():

    manifest, tasks, _ = bundle()

    tasks[0]["predictions"] = annotated(

        tasks[0],

        GROUPS[0]

    )["annotations"]

    _, report = import_annotations(

        manifest,

        tasks
    )

    assert report["accepted_labels"] == 0


# ============================================================
# 12. KIEM TRA MA MAU SAI HOAC TRUNG LAP
# ============================================================

def test_unknown_or_duplicate_sample_rejected():

    manifest, tasks, _ = bundle()

    with pytest.raises(ValueError):

        import_annotations(

            manifest,

            [tasks[0], tasks[0]]
        )

    tasks[0]["data"]["sample_id"] = "wrong-batch"

    with pytest.raises(ValueError):

        import_annotations(

            manifest,

            tasks
        )


# ============================================================
# 13. KIEM TRA NOI DUNG BI THAY DOI
# ============================================================

def test_changed_text_rejected():

    manifest, tasks, _ = bundle()

    tasks[0]["data"]["text"] = "changed"

    with pytest.raises(ValueError):

        import_annotations(

            manifest,

            tasks
        )


# ============================================================
# 14. KHONG GHI DE DU LIEU DA TON TAI
# ============================================================

def test_output_no_overwrite(tmp_path):

    path = tmp_path / "dataset.json"

    write_json(

        path,

        {
            "original": True
        }
    )

    with pytest.raises(FileExistsError):

        write_json(

            path,

            {}
        )


# ============================================================
# LAY MAU THEO NHOM DU DOAN (--by-group)
# ============================================================

def test_parse_quotas():

    from owner_dataset import parse_quotas

    assert parse_quotas("moi_gioi=60, chinh_chu=40") == {
        "moi_gioi": 60,
        "chinh_chu": 40
    }

    for bad in ("", "moi_gioi=0", "moi_gioi=x"):

        with pytest.raises(ValueError):
            parse_quotas(bad)


def test_stratified_quota_and_no_group_leak():

    rows = []

    for i in range(30):

        row = poster(
            i + 1,
            source="chotot" if i % 2 else "phongtro123"
        )

        row["sampling_stratum"] = (
            "moi_gioi" if i < 10 else "chinh_chu"
        )

        row["description"] = "Liên hệ 0912345678 chính chủ"

        rows.append(row)

    manifest, tasks, report = make_bundle(
        rows,
        seed=1,
        quotas={"moi_gioi": 4, "chinh_chu": 6, "pass_phong": 3}
    )

    assert report["target_samples"] == 13

    assert report["samples_by_group"] == {
        "moi_gioi": 4,
        "chinh_chu": 6,
        "pass_phong": 0
    }

    assert len(tasks) == 10

    assert set(report["samples_by_source"]) == {
        "chotot",
        "phongtro123"
    }

    for task in tasks:

        text = str(task["data"])

        assert "moi_gioi" not in text and "chinh_chu" not in text

        assert "0912345678" not in text

        assert "Mô tả tin gần nhất" in task["data"]["text"]

    again, _, _ = make_bundle(
        rows,
        seed=1,
        quotas={"moi_gioi": 4, "chinh_chu": 6, "pass_phong": 3}
    )

    assert (
        [r["poster_key"] for r in manifest["rows"]]
        == [r["poster_key"] for r in again["rows"]]
    )
