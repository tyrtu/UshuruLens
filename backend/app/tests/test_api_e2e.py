"""End-to-end API tests: auth → analytics → review workflow → export → audit.

These tests exercise the real FastAPI app (routers, dependencies, RBAC, serialisers and the
CSV export path) against a seeded, committed dataset, so a regression anywhere in the request
path fails the suite.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from app.tests.conftest import auth_header


def test_health_is_public(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200


def test_protected_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code == 401


def test_login_rejects_bad_credentials(client: TestClient, demo_users: None) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "wrong-password"}
    )
    assert response.status_code == 401
    # A non-existent user must be indistinguishable from a wrong password.
    missing = client.post("/api/v1/auth/login", json={"username": "ghost", "password": "whatever"})
    assert missing.status_code == 401
    assert missing.json()["error"]["message"] == response.json()["error"]["message"]


def test_login_and_me(client: TestClient, admin_token: str) -> None:
    response = client.get("/api/v1/auth/me", headers=auth_header(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "admin"
    assert body["role"] == "admin"


def test_dashboard_summary(client: TestClient, admin_token: str, seeded) -> None:
    response = client.get("/api/v1/dashboard/summary", headers=auth_header(admin_token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["dataset"] is not None
    assert body["last_analysis"] is not None
    kpis = body["kpis"]
    assert kpis["total_transactions"] > 0
    assert kpis["total_businesses"] > 0
    assert isinstance(kpis["total_value"], str)  # money serialised as a 2-dp string
    assert {item["key"] for item in body["review_status"]}


def test_dashboard_trends_granularity(client: TestClient, admin_token: str, seeded) -> None:
    ok = client.get(
        "/api/v1/dashboard/trends",
        params={"granularity": "month"},
        headers=auth_header(admin_token),
    )
    assert ok.status_code == 200
    assert ok.json()["granularity"] == "month"

    bad = client.get(
        "/api/v1/dashboard/trends", params={"granularity": "hour"}, headers=auth_header(admin_token)
    )
    assert bad.status_code == 422


def test_transactions_list_and_detail(client: TestClient, admin_token: str, seeded) -> None:
    listing = client.get(
        "/api/v1/transactions",
        params={"page": 1, "page_size": 5},
        headers=auth_header(admin_token),
    )
    assert listing.status_code == 200
    body = listing.json()
    assert len(body["items"]) == 5
    assert body["meta"]["total"] > 5

    detail = client.get(
        f"/api/v1/transactions/{body['items'][0]['id']}", headers=auth_header(admin_token)
    )
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["transaction"]["transaction_ref"]
    assert detail_body["dataset_label"]
    assert "synthetic" in detail_body["provenance"].lower()


def test_flags_list_and_review_queue_defaults(client: TestClient, admin_token: str, seeded) -> None:
    flags = client.get("/api/v1/flags", params={"page_size": 10}, headers=auth_header(admin_token))
    assert flags.status_code == 200
    assert flags.json()["items"], "seeded data should produce at least one flag"

    queue = client.get("/api/v1/review-queue", headers=auth_header(admin_token))
    assert queue.status_code == 200
    for item in queue.json()["items"]:
        assert item["status"] in {"OPEN", "IN_REVIEW"}


def test_flags_span_both_scopes_and_record_business_ownership(
    client: TestClient, admin_token: str, seeded
) -> None:
    """Regression guard for two related defects.

    1. The active-batch filter must not drop business-scope flags (they have no transaction).
    2. Every transaction-scope flag must record its owning business, otherwise sector filters,
       the dashboard aggregations and the CSV exports silently ignore most flags.
    """
    headers = auth_header(admin_token)

    def total(**params: object) -> int:
        response = client.get("/api/v1/flags", params={"page_size": 1, **params}, headers=headers)
        assert response.status_code == 200, response.text
        return int(response.json()["meta"]["total"])

    all_flags = total()
    transaction_flags = total(scope="transaction")
    business_flags = total(scope="business")
    assert all_flags > 0
    assert transaction_flags > 0
    assert all_flags == transaction_flags + business_flags

    listing = client.get(
        "/api/v1/flags",
        params={"page_size": 100, "sort": "id", "order": "asc"},
        headers=headers,
    ).json()
    for item in listing["items"]:
        assert item["business_ref"], item
        assert item["sector"], item

    # The dashboard must aggregate the same population the list endpoint exposes.
    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert sum(row["count"] for row in summary["flags_by_rule"]) == all_flags
    assert sum(row["count"] for row in summary["review_status"]) == all_flags
    assert {item["primary_rule_code"] for item in listing["items"]} <= {
        row["key"] for row in summary["flags_by_rule"]
    }


def test_review_workflow_lifecycle(client: TestClient, admin_token: str, seeded) -> None:
    headers = auth_header(admin_token)
    public_id = client.get("/api/v1/flags", params={"page_size": 1}, headers=headers).json()[
        "items"
    ][0]["public_id"]

    detail = client.get(f"/api/v1/flags/{public_id}", headers=headers).json()
    assert detail["status"] == "OPEN"
    assert "start-review" in detail["available_transitions"]

    started = client.post(
        f"/api/v1/flags/{public_id}/start-review", json={"note": "triage"}, headers=headers
    )
    assert started.status_code == 200
    assert started.json()["status"] == "IN_REVIEW"

    noted = client.post(
        f"/api/v1/flags/{public_id}/notes", json={"note": "checked records"}, headers=headers
    )
    assert noted.status_code == 200

    outcome = client.post(
        f"/api/v1/flags/{public_id}/outcome",
        json={"outcome": "EXPLANATION_RECORDED", "note": "explained"},
        headers=headers,
    )
    assert outcome.status_code == 200
    assert outcome.json()["outcome"] == "EXPLANATION_RECORDED"

    resolved = client.post(
        f"/api/v1/flags/{public_id}/resolve",
        json={"outcome": "EXPLANATION_RECORDED", "note": "resolved after review"},
        headers=headers,
    )
    assert resolved.status_code == 200
    body = resolved.json()
    assert body["status"] == "RESOLVED"
    assert body["resolved_by_username"] == "admin"
    assert body["resolved_at"] is not None
    assert len(body["review_events"]) == 4
    # Resolving twice must be rejected as a conflict.
    assert (
        client.post(
            f"/api/v1/flags/{public_id}/resolve",
            json={"outcome": "NO_ACTION", "note": "again"},
            headers=headers,
        ).status_code
        == 409
    )


def test_reopen_is_admin_only(
    client: TestClient, admin_token: str, analyst_token: str, seeded
) -> None:
    admin_headers = auth_header(admin_token)
    public_id = client.get("/api/v1/flags", params={"page_size": 1}, headers=admin_headers).json()[
        "items"
    ][0]["public_id"]

    client.post(
        f"/api/v1/flags/{public_id}/dismiss", json={"note": "not relevant"}, headers=admin_headers
    )

    denied = client.post(
        f"/api/v1/flags/{public_id}/reopen",
        json={"note": "please look again"},
        headers=auth_header(analyst_token),
    )
    assert denied.status_code == 403

    reopened = client.post(
        f"/api/v1/flags/{public_id}/reopen",
        json={"note": "please look again"},
        headers=admin_headers,
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "IN_REVIEW"


def test_assign_flag(client: TestClient, admin_token: str, seeded) -> None:
    headers = auth_header(admin_token)
    public_id = client.get("/api/v1/flags", params={"page_size": 1}, headers=headers).json()[
        "items"
    ][0]["public_id"]

    assigned = client.post(
        f"/api/v1/flags/{public_id}/assign", json={"username": "analyst"}, headers=headers
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to_username"] == "analyst"

    unknown = client.post(
        f"/api/v1/flags/{public_id}/assign", json={"username": "nobody"}, headers=headers
    )
    assert unknown.status_code == 400


def test_data_quality_summary_and_findings(client: TestClient, admin_token: str, seeded) -> None:
    headers = auth_header(admin_token)
    summary = client.get("/api/v1/data-quality/summary", headers=headers)
    assert summary.status_code == 200
    body = summary.json()
    assert body["records_checked"] > 0
    assert body["checks"]

    findings = client.get("/api/v1/data-quality/findings", headers=headers)
    assert findings.status_code == 200
    assert "items" in findings.json()


def test_dataset_endpoints(client: TestClient, admin_token: str, seeded) -> None:
    headers = auth_header(admin_token)
    assert client.get("/api/v1/dataset", headers=headers).status_code == 200
    assert len(client.get("/api/v1/dataset/batches", headers=headers).json()) >= 1
    assert len(client.get("/api/v1/dataset/analysis-runs", headers=headers).json()) >= 1


def test_admin_endpoints_are_admin_only(client: TestClient, analyst_token: str, seeded) -> None:
    headers = auth_header(analyst_token)
    assert client.get("/api/v1/audit-log", headers=headers).status_code == 403
    seeded_response = client.post("/api/v1/admin/seed", json={"confirm": True}, headers=headers)
    assert seeded_response.status_code == 403


def test_admin_analyze_is_idempotent_and_preserves_review_state(
    client: TestClient, admin_token: str, seeded
) -> None:
    headers = auth_header(admin_token)
    public_id = client.get("/api/v1/flags", params={"page_size": 1}, headers=headers).json()[
        "items"
    ][0]["public_id"]
    client.post(f"/api/v1/flags/{public_id}/start-review", json={}, headers=headers)

    first = client.post("/api/v1/admin/analyze", json={"confirm": True}, headers=headers)
    assert first.status_code == 200, first.text

    after = client.get(f"/api/v1/flags/{public_id}", headers=headers).json()
    assert after["status"] == "IN_REVIEW", "re-running analysis must not reset review state"

    # Re-running again creates no duplicate flags.
    before_count = client.get("/api/v1/flags", headers=headers).json()["meta"]["total"]
    client.post("/api/v1/admin/analyze", json={"confirm": True}, headers=headers)
    after_count = client.get("/api/v1/flags", headers=headers).json()["meta"]["total"]
    assert before_count == after_count


def test_csv_export_headers_and_metadata(client: TestClient, admin_token: str, seeded) -> None:
    response = client.get("/api/v1/reports/transactions.csv", headers=auth_header(admin_token))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert "synthetic" in response.text  # provenance banner
    lines = response.text.splitlines()
    assert lines[0].startswith("#")
    assert "transaction_ref" in response.text


def test_export_then_audit_log_records_download(
    client: TestClient, admin_token: str, seeded
) -> None:
    headers = auth_header(admin_token)
    client.get("/api/v1/reports/flags.csv", headers=headers)

    log = client.get("/api/v1/audit-log", params={"page_size": 50}, headers=headers)
    assert log.status_code == 200
    actions = {entry["action"] for entry in log.json()["items"]}
    assert "export.downloaded" in actions


def test_meta_endpoints(client: TestClient, admin_token: str, seeded) -> None:
    headers = auth_header(admin_token)
    assert len(client.get("/api/v1/meta/rules", headers=headers).json()) == 4
    assert client.get("/api/v1/meta/filters", headers=headers).status_code == 200
    notice = client.get("/api/v1/meta/notice", headers=headers).json()
    assert "disclaimer" in notice and "non_affiliation" in notice
    assert client.get("/api/v1/meta/current-user", headers=headers).status_code == 200


# --------------------------------------------------------------------------- #
# Admin CSV import
# --------------------------------------------------------------------------- #
# Refs are prefixed so they never clash with the seeded demo dataset (SB-…/TXN-…),
# because refs are globally unique.
IMPORT_CSV = (
    "record_type,business_ref,name,sector,county,size_category,registered_on,status,"
    "transaction_ref,occurred_at,amount,declared_amount,external_ref,payment_channel\n"
    "business,IMP-B000001,Demo Retail Ltd,Retail,Nairobi,micro,2023-01-15,active,,,,,,\n"
    "transaction,IMP-B000001,,,,,,,IMP-T0001,2025-04-01T09:30:00Z,1000.00,900.00,EXT-1,Mobile\n"
)


def _post_csv(client: TestClient, token: str, body: str, **data: str):
    return client.post(
        "/api/v1/admin/import-csv",
        files={"file": ("demo.csv", body.encode("utf-8"), "text/csv")},
        data={"confirm": "true", "run_analysis": "true", **data},
        headers=auth_header(token),
    )


def test_admin_csv_import_creates_and_analyses_dataset(
    client: TestClient, admin_token: str
) -> None:
    response = _post_csv(client, admin_token, IMPORT_CSV)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["dataset"]["label"].startswith("import-demo-")
    assert body["dataset"]["is_active"] is True
    assert body["analysis"] is not None
    assert body["analysis"]["status"] == "completed"

    # The import becomes the active dataset, so the dashboard reflects it.
    summary = client.get("/api/v1/dashboard/summary", headers=auth_header(admin_token))
    assert summary.status_code == 200, summary.text
    kpis = summary.json()["kpis"]
    assert kpis["total_businesses"] == 1
    assert kpis["total_transactions"] == 1


def test_admin_csv_import_audit_entry(client: TestClient, admin_token: str) -> None:
    assert _post_csv(client, admin_token, IMPORT_CSV).status_code == 200
    log = client.get(
        "/api/v1/audit-log", params={"page_size": 50}, headers=auth_header(admin_token)
    )
    actions = {entry["action"] for entry in log.json()["items"]}
    assert "dataset.imported" in actions


def test_csv_import_is_admin_only(client: TestClient, analyst_token: str) -> None:
    response = _post_csv(client, analyst_token, IMPORT_CSV)
    assert response.status_code == 403


def test_csv_import_requires_confirmation(client: TestClient, admin_token: str) -> None:
    response = client.post(
        "/api/v1/admin/import-csv",
        files={"file": ("demo.csv", IMPORT_CSV.encode("utf-8"), "text/csv")},
        headers=auth_header(admin_token),
    )
    assert response.status_code == 400


def test_csv_import_reports_row_errors_and_imports_nothing(
    client: TestClient, admin_token: str
) -> None:
    bad = (
        "record_type,business_ref,name,sector,county,size_category,registered_on\n"
        "business,SB-1,Bad Sector,Wrong,Nairobi,micro,2023-01-15\n"
    )
    response = _post_csv(client, admin_token, bad)
    assert response.status_code == 400
    details = response.json()["error"]["details"]
    assert any(detail["field"] == "sector" for detail in details)
    # A rejected import must not activate a dataset.
    assert client.get("/api/v1/dataset", headers=auth_header(admin_token)).json() is None


def test_admin_csv_import_replaces_active_dataset(
    client: TestClient, admin_token: str, seeded
) -> None:
    headers = auth_header(admin_token)
    before = client.get("/api/v1/dataset", headers=headers).json()["label"]
    assert _post_csv(client, admin_token, IMPORT_CSV).status_code == 200
    after = client.get("/api/v1/dataset", headers=headers).json()
    assert after["label"] != before
    assert after["label"].startswith("import-demo-")


def test_csv_import_reports_ref_conflicts_for_confirmation(
    client: TestClient, admin_token: str, seeded
) -> None:
    """Re-importing existing refs is a confirmable conflict, not a silent hard rejection."""
    colliding = IMPORT_CSV.replace("IMP-B000001", "SB-000001")
    response = _post_csv(client, admin_token, colliding)
    assert response.status_code == 409
    body = response.json()["error"]
    assert body["code"] == "IMPORT_CONFLICTS"
    assert any(detail["field"] == "business_ref" for detail in body["details"])


def test_csv_import_replace_confirmed_clears_and_reimports(
    client: TestClient, admin_token: str, seeded
) -> None:
    """Confirming the replace clears the previous dataset and imports the uploaded file."""
    colliding = IMPORT_CSV.replace("IMP-B000001", "SB-000001")
    response = _post_csv(client, admin_token, colliding, replace="true")
    assert response.status_code == 200, response.text
    assert response.json()["dataset"]["is_active"] is True

    summary = client.get("/api/v1/dashboard/summary", headers=auth_header(admin_token))
    assert summary.status_code == 200, summary.text
    kpis = summary.json()["kpis"]
    assert kpis["total_businesses"] == 1
    assert kpis["total_transactions"] == 1


# --------------------------------------------------------------------------- #
# Business directory
# --------------------------------------------------------------------------- #
def test_businesses_list_paginates_and_returns_aggregates(
    client: TestClient, admin_token: str, seeded
) -> None:
    response = client.get(
        "/api/v1/businesses",
        params={"page": 1, "page_size": 5},
        headers=auth_header(admin_token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["items"]) == 5
    assert body["meta"]["total"] == 40

    row = body["items"][0]
    assert row["business_ref"].startswith("SB-")
    assert row["simulated_identifier"].startswith("SIM-KE-")
    assert isinstance(row["total_value"], str)  # money serialised as a 2-dp string
    assert row["transaction_count"] > 0


def test_businesses_search_filter_and_sort(client: TestClient, admin_token: str, seeded) -> None:
    headers = auth_header(admin_token)

    first = client.get("/api/v1/businesses", params={"page_size": 1}, headers=headers).json()[
        "items"
    ][0]

    # Search by name returns at least that business.
    found = client.get(
        "/api/v1/businesses",
        params={"search": first["name"]},
        headers=headers,
    ).json()
    assert any(item["id"] == first["id"] for item in found["items"])

    # County filter is honoured on every returned row.
    by_county = client.get(
        "/api/v1/businesses",
        params={"county": first["county"], "page_size": 100},
        headers=headers,
    ).json()
    assert by_county["items"]
    assert all(item["county"] == first["county"] for item in by_county["items"])

    # Sort by name ascending is stable and ordered.
    names = [
        item["name"]
        for item in client.get(
            "/api/v1/businesses",
            params={"sort": "name", "order": "asc", "page_size": 100},
            headers=headers,
        ).json()["items"]
    ]
    assert names == sorted(names)


def test_business_profile_includes_history_and_indicators(
    client: TestClient, admin_token: str, seeded
) -> None:
    headers = auth_header(admin_token)
    listing = client.get("/api/v1/businesses", params={"page_size": 100}, headers=headers).json()

    # Choose a business that actually produced indicators.
    target = next(item for item in listing["items"] if item["indicator_count"] > 0)

    detail = client.get(f"/api/v1/businesses/{target['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    body = detail.json()

    assert body["business"]["id"] == target["id"]
    assert body["stats"]["transaction_count"] == target["transaction_count"]
    assert body["stats"]["indicator_count"] == target["indicator_count"]
    assert body["activity"], "a business with transactions must have an activity series"
    assert body["recent_transactions"]
    assert all(item["business"]["id"] == target["id"] for item in body["recent_transactions"])
    assert all(flag["business_ref"] == target["business_ref"] for flag in body["indicators"])
    assert "synthetic" in body["provenance"].lower()


def test_business_detail_not_found(client: TestClient, admin_token: str, seeded) -> None:
    response = client.get("/api/v1/businesses/999999", headers=auth_header(admin_token))
    assert response.status_code == 404


def test_businesses_require_authentication(client: TestClient, seeded) -> None:
    assert client.get("/api/v1/businesses").status_code == 401


# --------------------------------------------------------------------------- #
# User management (admin)
# --------------------------------------------------------------------------- #
def test_users_list_is_admin_only(client: TestClient, admin_token: str, analyst_token: str) -> None:
    ok = client.get("/api/v1/users", headers=auth_header(admin_token))
    assert ok.status_code == 200, ok.text
    usernames = {user["username"] for user in ok.json()["items"]}
    assert {"admin", "analyst"} <= usernames

    denied = client.get("/api/v1/users", headers=auth_header(analyst_token))
    assert denied.status_code == 403
    assert client.get("/api/v1/users").status_code == 401


def test_users_search_and_role_filter(client: TestClient, admin_token: str) -> None:
    headers = auth_header(admin_token)

    found = client.get("/api/v1/users", params={"search": "analyst"}, headers=headers).json()
    assert any(user["username"] == "analyst" for user in found["items"])

    admins = client.get("/api/v1/users", params={"role": "admin"}, headers=headers).json()
    assert admins["items"]
    assert all(user["role"] == "admin" for user in admins["items"])


def test_user_deactivate_activate_and_role_change(
    client: TestClient, admin_token: str, demo_users: None
) -> None:
    headers = auth_header(admin_token)
    users = client.get("/api/v1/users", headers=headers).json()["items"]
    analyst = next(user for user in users if user["username"] == "analyst")

    deactivated = client.post(f"/api/v1/users/{analyst['id']}/deactivate", headers=headers)
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False

    # A deactivated account can no longer sign in.
    blocked = client.post(
        "/api/v1/auth/login",
        json={"username": "analyst", "password": settings.demo_analyst_password},
    )
    assert blocked.status_code == 401

    reactivated = client.post(f"/api/v1/users/{analyst['id']}/activate", headers=headers)
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True

    promoted = client.patch(
        f"/api/v1/users/{analyst['id']}/role", json={"role": "admin"}, headers=headers
    )
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["role"] == "admin"


def test_admin_cannot_deactivate_own_account(client: TestClient, admin_token: str) -> None:
    headers = auth_header(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    response = client.post(f"/api/v1/users/{me['id']}/deactivate", headers=headers)
    assert response.status_code == 409


def test_last_active_admin_cannot_be_demoted(client: TestClient, admin_token: str) -> None:
    headers = auth_header(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    response = client.patch(
        f"/api/v1/users/{me['id']}/role", json={"role": "analyst"}, headers=headers
    )
    assert response.status_code == 409


def test_user_management_not_found(client: TestClient, admin_token: str) -> None:
    headers = auth_header(admin_token)
    assert client.post("/api/v1/users/999999/activate", headers=headers).status_code == 404
    assert client.post("/api/v1/users/999999/deactivate", headers=headers).status_code == 404


def test_create_user_is_admin_only(
    client: TestClient, admin_token: str, analyst_token: str
) -> None:
    payload = {
        "username": "reviewer1",
        "full_name": "Reviewer One",
        "email": "reviewer1@example.invalid",
        "role": "analyst",
        "password": "ReviewerDemo123!",
    }
    assert client.post("/api/v1/users", json=payload).status_code == 401
    denied = client.post("/api/v1/users", json=payload, headers=auth_header(analyst_token))
    assert denied.status_code == 403

    created = client.post("/api/v1/users", json=payload, headers=auth_header(admin_token))
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["username"] == "reviewer1"
    assert body["role"] == "analyst"
    assert body["is_active"] is True
    assert "password" not in body and "password_hash" not in body

    # The provisioned account can sign in with the chosen password.
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "reviewer1", "password": "ReviewerDemo123!"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["user"]["role"] == "analyst"


def test_create_user_rejects_duplicates(client: TestClient, admin_token: str) -> None:
    headers = auth_header(admin_token)
    payload = {
        "username": "dupuser",
        "full_name": "Dup User",
        "email": "dup@example.invalid",
        "role": "analyst",
        "password": "DupUserDemo123!",
    }
    assert client.post("/api/v1/users", json=payload, headers=headers).status_code == 201

    same_username = {**payload, "email": "other@example.invalid"}
    assert client.post("/api/v1/users", json=same_username, headers=headers).status_code == 409

    same_email = {**payload, "username": "dupuser2"}
    assert client.post("/api/v1/users", json=same_email, headers=headers).status_code == 409

    # A name already used by a seeded demo account is also rejected.
    taken = {**payload, "username": "admin", "email": "admin2@example.invalid"}
    assert client.post("/api/v1/users", json=taken, headers=headers).status_code == 409


def test_create_user_validates_password_and_audits(client: TestClient, admin_token: str) -> None:
    headers = auth_header(admin_token)
    base = {"username": "shortpass", "full_name": "Short Pass", "role": "analyst"}

    too_short = client.post("/api/v1/users", json={**base, "password": "short"}, headers=headers)
    assert too_short.status_code == 422

    bad_email = client.post(
        "/api/v1/users",
        json={**base, "password": "LongEnough123!", "email": "not-an-email"},
        headers=headers,
    )
    assert bad_email.status_code == 422

    created = client.post(
        "/api/v1/users", json={**base, "password": "LongEnough123!"}, headers=headers
    )
    assert created.status_code == 201, created.text

    audit = client.get(
        "/api/v1/audit-log", params={"action": "user.created"}, headers=headers
    ).json()
    assert any(
        entry["target_id"] == "shortpass" and entry["action"] == "user.created"
        for entry in audit["items"]
    )
