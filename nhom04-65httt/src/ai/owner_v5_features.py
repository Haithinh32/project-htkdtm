"""Shared V5 feature extraction. No identity or sampling fields."""
import re
import unicodedata

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from owner_dataset import mask_text
from owner_features import FEATURE_NAMES, build_features, valid_count

VERSION = "2.0"
NAMES = (*FEATURE_NAMES, "listings_per_location", "location_share", "type_share",
         "multi_location", "many_ads", "other_active_ads")


def document(row):
    titles = list(dict.fromkeys(mask_text(t) for t in (row.get("texts") or [])[:5]))
    body = mask_text((row.get("description") or "")[:700])
    text = unicodedata.normalize("NFC", " ".join([*titles, body])).casefold()
    return re.sub(r"\d+", " số ", text)


def behavior(rows):
    vectors = []
    for row in rows:
        f = row.get("features") or {}
        base = build_features(f, row.get("texts"), row.get("description"))
        n, loc, types, ads = (f.get(k) if valid_count(f.get(k)) else 0 for k in
                              ("n_listings", "n_locations", "n_property_types", "source_active_ads"))
        extra = [np.log1p(n / loc) if loc else 0, loc / n if n else 0, types / n if n else 0,
                 loc > 1, n >= 10 or loc >= 4, np.log1p(max(0, ads - n))]
        vectors.append([base[k] for k in FEATURE_NAMES] + extra)
    return np.asarray(vectors, dtype=float)


def documents(rows):
    return [document(row) for row in rows]


def feature_pipeline():
    return FeatureUnion([
        ("numeric", Pipeline([("extract", FunctionTransformer(behavior)),
                              ("scale", StandardScaler())])),
        ("text", Pipeline([("clean", FunctionTransformer(documents)),
                           ("tfidf", FeatureUnion([
                               ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2,
                                                       sublinear_tf=True, max_features=6000)),
                               ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5),
                                                       min_df=3, sublinear_tf=True, max_features=8000))
                           ]))])),
    ])
