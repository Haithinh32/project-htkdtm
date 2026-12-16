import numpy as np
import pytest
from train_owner_model import make_demo_data as make_demo_data_for_test

from owner_v5_features import feature_pipeline
from train_owner_v5 import classifier, fit, tune, weighted


def test_final_pipeline_matches_cv_transform():
    rows, _ = make_demo_data_for_test()
    params = {"text_weight": 4, "C": 1, "balance": "balanced"}
    model = fit(rows, params)
    raw = feature_pipeline().fit_transform(rows).tocsr()
    x = weighted(raw, 4)
    direct = classifier(1, "balanced").fit(x, [r["label"] for r in rows])
    np.testing.assert_allclose(model.predict_proba(rows), direct.predict_proba(x), atol=1e-6)


def test_leakage_guard():
    rows, _ = make_demo_data_for_test()
    with pytest.raises(ValueError, match="overlap"):
        tune(rows, rows[:1])
