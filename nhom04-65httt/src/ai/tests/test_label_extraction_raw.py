import copy
import pytest

from label_extraction_raw import convert, parse_value, sample


def make_tasks():
    records = [dict(source=source, headline="Giá 3tr", description=f"{source} 0912345678")
               for source in ("chotot", "phongtro123")]
    expected = sample(records, 1)
    tasks = copy.deepcopy(expected)
    for task in tasks:
        task["annotations"] = [{"result": [
            {"from_name": field, "value": {"choices" if field == "property_type" else "text": [value]}}
            for field, value in dict(price_vnd="3000000", area_m2="20,5", bedrooms="1",
                                     property_type="phong_tro", owner_name="-", address="SKIP").items()
        ]}]
    return expected, tasks


def test_review_round_trip():
    expected, tasks = make_tasks()
    assert all("0912345678" not in task["data"]["text"] for task in expected)
    gold = convert(tasks, expected)
    assert len(gold["rows"]) == 2
    assert gold["rows"][0]["labels"] == dict(price_vnd=3000000, area_m2=20.5, bedrooms=1,
                                            property_type="phong_tro", owner_name=None, address="SKIP")


@pytest.mark.parametrize("case", ["duplicate", "changed", "predicted", "skipped", "partial", "missing"])
def test_reject_invalid_review(case):
    expected, tasks = make_tasks()
    if case == "duplicate":
        tasks.append(tasks[0])
    elif case == "changed":
        tasks[0]["data"]["text"] = "changed"
    elif case == "predicted":
        tasks[0]["predictions"] = [{}]
    elif case == "skipped":
        tasks[0]["annotations"][0]["was_cancelled"] = True
    elif case == "partial":
        tasks[0]["annotations"][0]["result"].pop()
    else:
        tasks.pop()
    with pytest.raises(ValueError):
        convert(tasks, expected)


@pytest.mark.parametrize("field,value", [("price_vnd","3tr"),("area_m2","nan"), ("area_m2", "inf"),
                                         ("property_type","other"),("bedrooms","-1")])
def test_invalid_values(field, value):
    with pytest.raises(ValueError):
        parse_value(field, value)
