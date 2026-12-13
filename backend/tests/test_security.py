from uuid import uuid4

import jwt
import pytest

from app.core.config import Settings, settings
from app.routers.data import ExperimentUpdate, StartupUpdate
from app.routers.evidence import EvidenceIn
from app.domain_registry import INNOVATION_DOMAINS, VALIDATION_TRACKS
from app.security import create_access_token, hash_password, verify_password
from app.auth import LoginPayload, RegisterPayload
from pydantic import ValidationError


def test_password_hash_verifies_only_matching_password():
    encoded = hash_password("a-long-password-for-tests")

    assert encoded != "a-long-password-for-tests"
    assert verify_password("a-long-password-for-tests", encoded)
    assert not verify_password("a-different-password", encoded)
    assert not verify_password("anything", None)


def test_access_token_has_issuer_subject_and_expiration():
    user_id = uuid4()

    token = create_access_token(user_id)
    claims = jwt.decode(token, settings.secret_key, algorithms=["HS256"], issuer="founderhub")

    assert claims["sub"] == str(user_id)
    assert claims["exp"] > claims["iat"]


def test_registration_normalizes_email_and_rejects_short_password():
    payload = RegisterPayload(
        name="  Test Founder  ",
        email="TEST@example.com",
        password="a-very-long-test-password",
    )

    assert payload.name == "Test Founder"
    assert str(payload.email) == "test@example.com"

    try:
        RegisterPayload(name="Test", email="test@example.com", password="short")
    except ValidationError:
        pass
    else:
        raise AssertionError("Registration must reject passwords shorter than 12 characters.")


def test_login_rejects_extra_fields():
    try:
        LoginPayload(email="test@example.com", password="password", is_admin=True)
    except ValidationError:
        pass
    else:
        raise AssertionError("Login payload must reject unexpected fields.")


def test_security_settings_reject_wildcard_cors():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg2://test:test@localhost/founderhub_test",
            secret_key="a-valid-test-signing-key-with-at-least-32-characters",
            cors_origins="*",
        )


def test_update_payloads_reject_null_visibility():
    with pytest.raises(ValidationError):
        StartupUpdate(is_public=None)
    with pytest.raises(ValidationError):
        ExperimentUpdate(is_public=None)


def test_official_domain_registry_and_tracks_are_configured():
    assert len(INNOVATION_DOMAINS) == 11
    assert set(INNOVATION_DOMAINS) == {
        "agricultural-technology",
        "computational-intelligence",
        "defence-cyber-security",
        "energy",
        "healthcare-medical-technology",
        "industrial-automation",
        "mobility",
        "safety",
        "sustainable-civil-infrastructure",
        "waste-management",
        "open-innovations",
    }
    assert set(VALIDATION_TRACKS) == {"innovation-track", "startup-track"}


def test_evidence_payload_rejects_invalid_source_url():
    with pytest.raises(ValidationError):
        EvidenceIn(
            evidence_type="manual",
            source_name="User interview",
            source_url="javascript:alert(1)",
            description="Five interviews with local farmers.",
        )


def test_evidence_payload_accepts_explicit_evidence_types():
    evidence = EvidenceIn(
        evidence_type="experiment",
        stance="supporting",
        source_name="Prototype test",
        description="The prototype worked in two test runs.",
        verification_status="experiment_result",
    )
    assert evidence.evidence_type == "experiment"
    assert evidence.verification_status == "experiment_result"
