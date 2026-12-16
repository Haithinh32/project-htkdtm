import numpy as np
from owner_v5_features import NAMES, behavior, document, feature_pipeline


def test_no_label_or_identity_features():
    row = dict(features={"n_listings": 12, "n_locations": 4}, texts=["Chính chủ"],
               description="Cho thuê 0912345678")
    changed = dict(row, label="moi_gioi", poster_key=23, split_group="id", sampling_stratum="x")
    assert document(row) == document(changed)
    assert "0912345678" not in document(row)
    assert "chính chủ" in document(row)
    np.testing.assert_equal(behavior([row]), behavior([changed]))
    assert behavior([row])[0, NAMES.index("many_ads")] == 1
    assert np.isfinite(behavior([{}, {"features": {"n_listings": 0}}])).all()


def test_vocabulary_is_train_only():
    pipeline = feature_pipeline()
    pipeline.fit_transform([{"texts": ["cho thuê phòng trọ"]}] * 4)
    test = pipeline.transform([{"description": "độcquyền"}])
    assert test[:, len(NAMES):len(NAMES)+5].nnz == 0
    assert pipeline.transform([{}]).shape == test.shape
