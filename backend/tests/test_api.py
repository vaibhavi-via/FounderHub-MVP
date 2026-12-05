import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="Set TEST_DATABASE_URL to an isolated PostgreSQL test database.",
)


@pytest.fixture(scope="module")
def client():
    test_url = os.environ["TEST_DATABASE_URL"]
    database_name = make_url(test_url).database or ""
    if "test" not in database_name.lower():
        raise RuntimeError("TEST_DATABASE_URL must point to a database with 'test' in its name.")

    from app.main import app
    from app.migrate import migrate
    from app.db import engine

    migrate()
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


@pytest.fixture
def accounts(client):
    unique = uuid4().hex
    created_emails = []

    def create_account(label):
        email = f"p3test-{label}-{unique}@example.com"
        response = client.post(
            "/api/auth/register",
            json={
                "name": f"Test {label}",
                "email": email,
                "password": "test-password-long-enough",
            },
        )
        assert response.status_code == 201, response.text
        created_emails.append(email)
        data = response.json()
        return data["user"], {"Authorization": f"Bearer {data['access_token']}"}

    yield create_account

    from app.db import engine

    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM users WHERE email = ANY(:emails)"),
            {"emails": created_emails},
        )


def test_private_workspace_is_owner_scoped(client, accounts):
    owner, owner_headers = accounts("owner")
    stranger, stranger_headers = accounts("stranger")
    login = client.post(
        "/api/auth/login",
        json={"email": owner["email"].upper(), "password": "test-password-long-enough"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == owner["id"]
    assert client.post(
        "/api/auth/login",
        json={"email": owner["email"], "password": "incorrect-password"},
    ).status_code == 401

    assert client.get("/api/startups").status_code == 401
    created = client.post(
        "/api/startups",
        headers=owner_headers,
        json={"name": "Private test startup", "is_public": False},
    )
    assert created.status_code == 200
    startup_id = created.json()["id"]

    assert client.get("/api/startups", headers=owner_headers).json()[0]["id"] == startup_id
    assert client.get("/api/startups", headers=stranger_headers).json() == []
    assert client.get(
        "/api/community/startups",
        headers=stranger_headers,
    ).json() == []
    assert client.put(
        f"/api/startups/{startup_id}",
        headers=stranger_headers,
        json={"name": "Unauthorized edit"},
    ).status_code == 404
    assert client.get(
        f"/api/roadmap/{startup_id}",
        headers=stranger_headers,
    ).status_code == 404
    task = client.get(
        f"/api/roadmap/{startup_id}",
        headers=owner_headers,
    ).json()[0]
    assert client.patch(
        f"/api/roadmap/tasks/{task['id']}",
        headers=stranger_headers,
        json={"completed": True},
    ).status_code == 404
    assert client.get(
        f"/api/documents/uploads?startup_id={startup_id}",
        headers=stranger_headers,
    ).status_code == 404
    experiment = client.post(
        "/api/experiments",
        headers=owner_headers,
        json={"startup_id": startup_id, "hypothesis": "Private test hypothesis"},
    ).json()
    assert client.patch(
        f"/api/experiments/{experiment['id']}",
        headers=stranger_headers,
        json={"status": "Completed"},
    ).status_code == 404
    assert client.post(
        "/api/ai/idea-analysis",
        headers=stranger_headers,
        json={"idea": "A test idea", "startup_id": startup_id},
    ).status_code == 404
    assert owner["account_type"] == "user"
    assert client.get("/api/auth/me", headers=owner_headers).json()["account_type"] == "founder"


def test_community_discovery_posts_votes_feedback_and_connections(client, accounts):
    founder, founder_headers = accounts("founder")
    member, member_headers = accounts("member")
    problem = client.post(
        "/api/community/ideas",
        headers=member_headers,
        json={
            "post_type": "problem",
            "title": "Finding reliable childcare",
            "body": "Parents need a better way to discover trusted local care.",
        },
    )
    assert problem.status_code == 201
    problem_id = problem.json()["id"]
    assert any(
        item["id"] == problem_id
        for item in client.get("/api/community/ideas", headers=founder_headers).json()
    )
    assert client.post(
        f"/api/community/posts/{problem_id}/vote",
        headers=founder_headers,
    ).status_code == 204
    assert client.post(
        f"/api/community/posts/{problem_id}/comments",
        headers=founder_headers,
        json={"body": "This affects families in my neighborhood too."},
    ).status_code == 201

    created = client.post(
        "/api/startups",
        headers=founder_headers,
        json={
            "name": "Public test startup",
            "problem": "A test customer problem",
            "solution": "A test solution",
        },
    )
    assert created.status_code == 200
    startup_id = created.json()["id"]

    discovered = client.get("/api/community/startups", headers=member_headers)
    assert any(item["id"] == startup_id for item in discovered.json())
    public_profile = client.get(
        f"/api/auth/users/{founder['id']}",
        headers=member_headers,
    )
    assert public_profile.status_code == 200
    assert "email" not in public_profile.json()
    assert client.post(
        f"/api/community/startups/{startup_id}/follow",
        headers=member_headers,
    ).status_code == 204

    post = client.post(
        f"/api/community/startups/{startup_id}/posts",
        headers=member_headers,
        json={"post_type": "idea", "title": "Test feature", "body": "Should we build this?"},
    )
    assert post.status_code == 201
    post_id = post.json()["id"]
    assert client.post(
        f"/api/community/posts/{post_id}/vote",
        headers=member_headers,
    ).status_code == 204
    comment = client.post(
        f"/api/community/posts/{post_id}/comments",
        headers=member_headers,
        json={"body": "Useful feedback"},
    )
    assert comment.status_code == 201
    listed_posts = client.get(
        f"/api/community/startups/{startup_id}/posts",
        headers=founder_headers,
    ).json()
    assert listed_posts[0]["vote_count"] == 1
    assert listed_posts[0]["comment_count"] == 1

    experiment = client.post(
        "/api/experiments",
        headers=founder_headers,
        json={"startup_id": startup_id, "hypothesis": "Customers need this"},
    )
    assert experiment.status_code == 200
    experiment_id = experiment.json()["id"]
    public_experiments = client.get(
        f"/api/community/startups/{startup_id}/experiments",
        headers=member_headers,
    )
    assert public_experiments.status_code == 200
    assert public_experiments.json()[0]["id"] == experiment_id
    assert client.post(
        f"/api/community/experiments/{experiment_id}/comments",
        headers=member_headers,
        json={"body": "Try a short survey."},
    ).status_code == 201

    connection = client.post(
        f"/api/community/connections/{founder['id']}",
        headers=member_headers,
    )
    assert connection.status_code == 201
    request_id = connection.json()["id"]
    assert client.patch(
        f"/api/community/connections/{request_id}",
        headers=founder_headers,
        json={"status": "accepted"},
    ).status_code == 200


def test_legacy_founder_owner_foreign_key_is_mapped(client, accounts):
    owner, owner_headers = accounts("legacy")
    startup = client.post(
        "/api/startups",
        headers=owner_headers,
        json={"name": "Legacy ownership test"},
    ).json()

    from app.db import engine

    legacy_founder_id = uuid4()
    migration_sql = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "003_auth_and_community.sql"
    ).read_text(encoding="utf-8")
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.exec_driver_sql(
            """
            CREATE TABLE founders (
                id UUID PRIMARY KEY,
                user_id UUID NOT NULL REFERENCES users(id),
                bio TEXT,
                skills TEXT,
                interests TEXT,
                availability TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            text("INSERT INTO founders (id, user_id) VALUES (:id, :user_id)"),
            {"id": legacy_founder_id, "user_id": owner["id"]},
        )
        connection.exec_driver_sql(
            "ALTER TABLE startups DROP CONSTRAINT startups_owner_id_fkey"
        )
        connection.execute(
            text("UPDATE startups SET owner_id = NULL WHERE id = :id"),
            {"id": startup["id"]},
        )
        connection.exec_driver_sql(
            """
            ALTER TABLE startups
            ADD CONSTRAINT startups_owner_legacy_test_fkey
            FOREIGN KEY (owner_id) REFERENCES founders(id)
            """
        )
        connection.execute(
            text("UPDATE startups SET owner_id = :owner_id WHERE id = :id"),
            {"owner_id": legacy_founder_id, "id": startup["id"]},
        )
        connection.exec_driver_sql(migration_sql)
        migrated_owner = connection.execute(
            text("SELECT owner_id FROM startups WHERE id = :id"),
            {"id": startup["id"]},
        ).scalar_one()
        assert str(migrated_owner) == owner["id"]
        transaction.rollback()


def test_patent_reports_are_saved_and_owner_scoped(client, accounts, monkeypatch):
    from app.ai_service import PatentAnalysisResult
    from app.routers import patent as patent_router

    owner, owner_headers = accounts("patent-owner")
    _, stranger_headers = accounts("patent-stranger")
    startup = client.post(
        "/api/startups",
        headers=owner_headers,
        json={"name": "Patent report startup", "problem": "Crop disease detection"},
    ).json()
    monkeypatch.setattr(
        patent_router,
        "search_patents",
        lambda query, limit: [
            {
                "publication_number": "US1234567A1",
                "title": "Crop disease detection",
                "abstract": "A public patent record.",
                "filing_date": "2020-01-02",
                "publication_date": "2021-05-06",
                "country": "US",
                "source_reference": "https://patents.google.com/patent/US1234567A1/en",
            }
        ],
    )
    monkeypatch.setattr(
        patent_router,
        "analyze_patent_evidence",
        lambda idea, patents: PatentAnalysisResult(
            summary="The retrieved record describes crop disease detection.",
            similar_innovations=[],
            technology_trends=[],
            technical_approaches=[],
            technology_gaps=[],
            differentiation_opportunities=[],
            further_research_questions=[],
            software_mvp_recommendations=[
                "Test a small image-classification workflow."
            ],
            assumptions=[],
        ),
    )

    response = client.post(
        "/api/patents/search",
        headers=owner_headers,
        json={
            "idea": "Crop disease detection",
            "startup_id": startup["id"],
        },
    )
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["idea_id"] == startup["id"]
    assert report["patents"][0]["publication_number"] == "US1234567A1"
    assert report["analysis"]["software_mvp_recommendations"]

    history = client.get(
        f"/api/patents/reports?startup_id={startup['id']}",
        headers=owner_headers,
    )
    assert history.status_code == 200
    assert history.json()[0]["id"] == report["id"]
    assert client.get(
        "/api/patents/reports",
        headers=stranger_headers,
    ).json() == []
    assert client.get(
        f"/api/patents/reports/{report['id']}",
        headers=stranger_headers,
    ).status_code == 404
