import json
from collections import Counter

from label_studio_setup import ASSIGNMENT, PARTS, agreement, cohen_kappa, merge, split_tasks
from owner_dataset import import_annotations, make_bundle


def bundle():

    rows = [
        {
            "poster_key": i,
            "source": "chotot" if i % 2 else "phongtro123",
            "owner_cluster_id": None,
            "n_listings": 1,
            "n_locations": 1,
            "n_property_types": 1,
            "source_active_ads": None,
            "is_company_ad": False,
            "texts": [f"Cho thuê phòng {i}"],
        }
        for i in range(1, 13)
    ]

    return make_bundle(rows, per_source=6, seed=3)


def vote(label):

    return {
        "result": [{
            "from_name": "poster_group",
            "type": "choices",
            "value": {"choices": [label]},
        }]
    }


def test_each_part_has_two_annotators():

    load = Counter(p for parts in ASSIGNMENT.values() for p in parts)

    assert load == {p: 2 for p in range(1, PARTS + 1)}


def test_split_keeps_task_data_and_balances_parts():

    _, tasks, _ = bundle()

    split = split_tasks(tasks)

    assert Counter(t["data"]["phan"] for t in split) == {1: 4, 2: 4, 3: 4}

    for old, new in zip(tasks, split):
        assert {k: v for k, v in new["data"].items() if k != "phan"} == old["data"]


def test_merge_two_annotators_passes_import(tmp_path):

    manifest, tasks, _ = bundle()

    split = split_tasks(tasks)

    files = []

    for member, parts in ASSIGNMENT.items():

        mine = [
            {**t, "annotations": [vote("chinh_chu" if member != 3 or i else "moi_gioi")]}
            for i, t in enumerate(split)
            if t["data"]["phan"] in parts
        ]

        path = tmp_path / f"m{member}.json"

        path.write_text(json.dumps(mine, ensure_ascii=False), encoding="utf-8")

        files.append(path)

    merged = merge(files)

    assert len(merged) == 12

    assert all(len(t["annotations"]) == 2 for t in merged)

    stats = agreement(merged)

    assert stats["pairs"] == 12 and stats["tasks_by_annotation_count"] == {2: 12}

    _, report = import_annotations(manifest, merged)

    assert report["status_counts"]["accepted"] + report["status_counts"]["conflicting"] == 12


def test_kappa():

    assert cohen_kappa([("a", "a"), ("b", "b")]) == 1

    assert cohen_kappa([]) is None
