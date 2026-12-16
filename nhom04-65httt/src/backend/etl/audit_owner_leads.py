"""Read-only integrity checks for the latest owner scores and CRM candidates."""
import json

import db
from crm.push_leads import CANDIDATE_SQL, MAX_URLS
from crm.settings import load_settings


def audit(conn):
    sql = """
        WITH ranked AS (
            SELECT s.*, m.version,
                   row_number() OVER (PARTITION BY s.poster_key ORDER BY s.scored_at DESC, s.score_id DESC) AS rn
            FROM dw.fact_owner_score s JOIN dw.dim_model m USING (model_key)
            WHERE m.name='owner_score'
        ), current_posters AS (
            SELECT DISTINCT poster_key FROM dw.fact_listing WHERE poster_key IS NOT NULL
        )
        SELECT count(*) AS posters, count(r.poster_key) AS scored,
               count(*) FILTER (WHERE r.poster_key IS NOT NULL AND r.predicted_group <> p.poster_group)
                   AS group_mismatches,
               (SELECT count(*) FROM ops.v_lead_candidates) AS candidates,
               (SELECT count(*) FROM ops.v_lead_candidates c WHERE NOT EXISTS
                   (SELECT 1 FROM current_posters f WHERE f.poster_key=c.poster_key)) AS stale_candidates
        FROM current_posters f JOIN dw.dim_poster p USING (poster_key)
        LEFT JOIN ranked r ON r.poster_key=f.poster_key AND r.rn=1
    """
    stats = conn.execute(sql).fetchone()
    jobs = conn.execute(
        "SELECT count(*) AS queued, count(*) - count(DISTINCT owner_key) AS duplicate_owners FROM ("
        + CANDIDATE_SQL + ") AS jobs",
        {"max_age": load_settings().new_lead_max_age_days, "max_urls": MAX_URLS},
    ).fetchone()
    return {**stats, **jobs}


if __name__ == "__main__":
    with db.connect() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        result = audit(conn)
    print(json.dumps(result))
    if (not result["posters"] or result["scored"] != result["posters"]
            or any(result[k] for k in ("group_mismatches", "stale_candidates", "duplicate_owners"))):
        raise SystemExit(1)
