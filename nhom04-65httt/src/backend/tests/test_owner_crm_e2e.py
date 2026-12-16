"""Opt-in LR2 -> isolated PostgreSQL -> disposable EspoCRM integration test."""
import hashlib
import os
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from crm.espo_client import EspoClient
from crm.push_leads import CANDIDATE_SQL, MAX_URLS, PushResult, TeamResolver, process
from etl import ai_e2e
from etl.ai_client import AIClient


@pytest.mark.skipif(not os.getenv("AI_E2E_CRM_PASSWORD"), reason="requires disposable EspoCRM")
def test_owner_lead_lifecycle():
    port = int(os.getenv("AI_E2E_CRM_PORT", "18080"))
    espo = EspoClient(f"http://127.0.0.1:{port}", username="admin",
                      password=os.environ["AI_E2E_CRM_PASSWORD"])
    teams = TeamResolver(espo)
    settings = SimpleNamespace(phone_enc_key=uuid4().hex)
    result = PushResult()
    token = hashlib.sha256(uuid4().bytes).hexdigest()
    client = AIClient(ai_e2e.API_URL)
    conn = ai_e2e.connect_test_database()

    def candidates():
        return conn.execute(CANDIDATE_SQL, {"max_age": 30, "max_urls": MAX_URLS}).fetchall()

    def leads():
        return espo.list("Lead", [{"type": "equals", "attribute": "phoneHash",
                                   "value": token}])["list"]

    try:
        ai_e2e.verify_database_identity(conn)
        ai_e2e.verify_empty_database(ai_e2e.table_counts(conn))
        assert ai_e2e.check_api_health()["model_name"] == "owner_score"
        assert not leads()
        ai_e2e.insert_raw_records(conn)
        assert ai_e2e.execute_etl(conn, client)["scored"] == 2
        assert not candidates()  # no contact
        conn.execute("INSERT INTO ops.contact(phone_hash, phone_enc) VALUES (%s, pgp_sym_encrypt(%s,%s))",
                     (token, "+12025550123", settings.phone_enc_key))
        conn.execute("UPDATE dw.dim_poster SET phone_hash=%s", (token,))
        rows = candidates()
        assert len(rows) == 1
        row = rows[0]
        key = row["poster_key"]
        assert conn.execute("SELECT poster_group FROM dw.dim_poster WHERE poster_key=%s",
                            (key,)).fetchone()["poster_group"] == "chinh_chu"
        conn.execute("UPDATE ops.contact SET delete_requested_at=now()")
        assert not candidates()
        conn.execute("UPDATE ops.contact SET delete_requested_at=NULL")
        conn.execute("UPDATE dw.fact_listing SET is_active=false")
        assert not candidates()
        conn.execute("UPDATE dw.fact_listing SET is_active=true")
        process(conn, espo, teams, settings, candidates()[0], result)
        assert result.created == 1 and not candidates()
        lead, = leads()
        assert lead["ownerScore"] == round(float(row["owner_score"]))
        assert lead["status"] == "moi"
        # Lost mapping must relink the same CRM record, preserving broker status.
        espo.update("Lead", lead["id"], {"status": "dang_lien_he"})
        conn.execute("DELETE FROM ops.crm_lead_map WHERE espo_lead_id=%s", (lead["id"],))
        process(conn, espo, teams, settings, candidates()[0], result)
        assert result.relinked == 1 and len(leads()) == 1
        assert leads()[0]["status"] == "dang_lien_he"
        # A later score refreshes only system fields on the same Lead.
        conn.execute("UPDATE ops.crm_lead_map SET last_pushed_at=now()-interval '1 day'")
        process(conn, espo, teams, settings, candidates()[0], result)
        assert result.updated == 1 and len(leads()) == 1
        assert leads()[0]["status"] == "dang_lien_he"
        # A newer classification supersedes the previous owner prediction.
        conn.execute("""
            INSERT INTO dw.fact_owner_score
                (poster_key, model_key, scored_date_key, scored_at, owner_score, predicted_group)
            SELECT poster_key, model_key, scored_date_key, now()+interval '1 second', 5, 'moi_gioi'
            FROM dw.fact_owner_score WHERE poster_key=%s
        """, (key,))
        conn.execute("UPDATE dw.dim_poster SET poster_group='moi_gioi' WHERE poster_key=%s", (key,))
        assert not conn.execute("SELECT 1 FROM ops.v_lead_candidates").fetchall()
        assert len(leads()) == 1
        # Explicit abstention must not create a new score or lead.
        with httpx.MockTransport(lambda req: httpx.Response(
            200, json={"predicted_group": None, "owner_score": None}
        )) as transport:
            abstain = AIClient("http://ai.test", transport)
            assert abstain.score_posters(conn, [key]) == 0
            abstain._client.close()
        assert conn.execute("SELECT count(*) AS n FROM dw.fact_owner_score").fetchone()["n"] == 3
        assert not candidates()
        # No history: a skipped classification never opens a Lead.
        conn.execute("DELETE FROM dw.fact_owner_score")
        conn.execute("UPDATE dw.dim_poster SET poster_group='chua_xac_dinh'")
        conn.execute("DELETE FROM ops.crm_lead_map")
        with httpx.MockTransport(lambda req: httpx.Response(
            200, json={"predicted_group": None, "owner_score": None}
        )) as transport:
            client2 = AIClient("http://ai.test", transport)
            assert client2.score_posters(conn, [key]) == 0
            client2._client.close()
        assert not candidates()
        assert not conn.execute("SELECT 1 FROM dw.fact_owner_score").fetchall()
    finally:
        conn.rollback()
        conn.close()
        client._client.close()
        for item in leads():
            if item.get("phoneHash") == token:
                espo.remove("Lead", item["id"])
        assert not leads()
