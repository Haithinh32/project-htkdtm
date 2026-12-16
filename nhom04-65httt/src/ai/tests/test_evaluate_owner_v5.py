import pytest
from evaluate_owner_v5 import checks


def metrics(f1=56, acc=57, precision=89):
    return {"macro_f1_percent": f1, "overall_accuracy_percent": acc,
            "metrics_by_group": {"chinh_chu": {"precision_percent": precision}}}


@pytest.mark.parametrize("cv, new, approved", [
    (54, metrics(64, 59, 80), False),
    (54, metrics(64, 59, None), False),
    (54, metrics(64, 56), False),
    (54, metrics(55), False),
    (47, metrics(64), False),
    (54, metrics(64), True),
])
def test_deployment_gate(cv, new, approved):
    decision = checks({"lr2_mean": 49, "best": {"mean": cv}}, metrics(), new)
    assert all(decision.values()) == approved
