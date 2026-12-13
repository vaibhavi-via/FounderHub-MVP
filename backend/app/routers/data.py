from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from ..auth import require_current_user
from ..db import engine
from ..domain_registry import get_domain, get_track

router = APIRouter()

DEFAULT_ROADMAP = [
    ("Idea", "Describe the customer problem", "Write down who has the problem and how they solve it today."),
    ("Problem validation", "Interview target customers", "Talk to potential customers and record evidence of the problem."),
    ("Customer research", "Define your target customer", "Identify the initial customer segment and their needs."),
    ("Competition", "Research alternatives", "Compare direct competitors and existing workarounds."),
    ("Validation experiment", "Run a small validation test", "Test demand with a landing page, prototype, or pilot."),
    ("MVP", "Define the minimum viable product", "Build only what is required to test the riskiest assumption."),
    ("First users", "Gather feedback from early users", "Observe usage and collect structured feedback."),
    ("Growth", "Choose a repeatable acquisition channel", "Measure one channel before increasing investment."),
]


def require_startup(connection, startup_id: UUID, owner_id: UUID) -> None:
    if connection.execute(
        text("SELECT 1 FROM startups WHERE id = :id AND owner_id = :owner_id"),
        {"id": startup_id, "owner_id": owner_id},
    ).first() is None:
        raise HTTPException(status_code=404, detail="Startup not found.")


@router.get("/experiences")
def experiences():
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text("SELECT * FROM founder_experiences ORDER BY created_at DESC")
            ).mappings().all()
        ]


@router.get("/documents")
def documents():
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text("SELECT * FROM document_guides ORDER BY title")
            ).mappings().all()
        ]


@router.get("/documents/uploads")
def uploaded_documents(
    startup_id: UUID | None = None,
    user: dict = Depends(require_current_user),
):
    query = """
        SELECT d.*
        FROM startup_documents d
        JOIN startups s ON s.id = d.startup_id
        WHERE s.owner_id = :owner_id
    """
    parameters: dict[str, object] = {"owner_id": user["id"]}
    if startup_id is not None:
        query += " AND d.startup_id = :startup_id"
        parameters["startup_id"] = startup_id
    query += " ORDER BY d.created_at DESC"
    with engine.connect() as connection:
        if startup_id is not None:
            require_startup(connection, startup_id, user["id"])
        return [
            dict(row)
            for row in connection.execute(text(query), parameters).mappings().all()
        ]


@router.get("/startups")
def startups(user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT * FROM startups WHERE owner_id = :owner_id "
                    "ORDER BY created_at DESC"
                ),
                {"owner_id": user["id"]},
            ).mappings().all()
        ]


class StartupIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=160)
    tagline: str | None = Field(default=None, max_length=500)
    industry: str | None = Field(default=None, max_length=100)
    stage: str = Field(default="Idea", min_length=1, max_length=80)
    problem: str | None = Field(default=None, max_length=10000)
    solution: str | None = Field(default=None, max_length=10000)
    target_customer: str | None = Field(default=None, max_length=5000)
    business_model: str | None = Field(default=None, max_length=5000)
    usp: str | None = Field(default=None, max_length=5000)
    website: str | None = Field(default=None, max_length=500)
    is_public: bool = False
    domain_id: str | None = None
    validation_track_id: str | None = None

    @field_validator("name", "stage")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator(
        "tagline", "industry", "problem", "solution", "target_customer",
        "business_model", "usp", "website", mode="before"
    )
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("This field must be text.")
        return value.strip() or None

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Website must be a valid HTTP or HTTPS URL.")
        return value

    @field_validator("domain_id")
    @classmethod
    def validate_domain(cls, value: str | None) -> str | None:
        if value is None:
            return None
        get_domain(value)
        return value

    @field_validator("validation_track_id")
    @classmethod
    def validate_track(cls, value: str | None) -> str | None:
        if value is None:
            return None
        get_track(value)
        return value


class StartupUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=160)
    tagline: str | None = Field(default=None, max_length=500)
    industry: str | None = Field(default=None, max_length=100)
    stage: str | None = Field(default=None, min_length=1, max_length=80)
    problem: str | None = Field(default=None, max_length=10000)
    solution: str | None = Field(default=None, max_length=10000)
    target_customer: str | None = Field(default=None, max_length=5000)
    business_model: str | None = Field(default=None, max_length=5000)
    usp: str | None = Field(default=None, max_length=5000)
    website: str | None = Field(default=None, max_length=500)
    is_public: bool | None = None
    domain_id: str | None = None
    validation_track_id: str | None = None

    @field_validator("name", "stage")
    @classmethod
    def trim_optional_required_text(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("This field cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator(
        "tagline", "industry", "problem", "solution", "target_customer",
        "business_model", "usp", mode="before"
    )
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("This field must be text.")
        return value.strip() or None

    @field_validator("website", mode="before")
    @classmethod
    def normalize_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Website must be text.")
        return value.strip() or None

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Website must be a valid HTTP or HTTPS URL.")
        return value

    @field_validator("domain_id")
    @classmethod
    def validate_domain(cls, value: str | None) -> str | None:
        if value is None:
            return None
        get_domain(value)
        return value

    @field_validator("validation_track_id")
    @classmethod
    def validate_track(cls, value: str | None) -> str | None:
        if value is None:
            return None
        get_track(value)
        return value

    @field_validator("is_public", mode="before")
    @classmethod
    def reject_null_visibility(cls, value: bool) -> bool:
        if value is None:
            raise ValueError("Visibility cannot be null.")
        return value


def seed_roadmap(connection, startup_id: UUID) -> None:
    connection.execute(
        text(
            """
            INSERT INTO roadmap_tasks (startup_id, stage, title, description, sort_order)
            VALUES (:startup_id, :stage, :title, :description, :sort_order)
            """
        ),
        [
            {
                "startup_id": startup_id,
                "stage": stage,
                "title": title,
                "description": description,
                "sort_order": index,
            }
            for index, (stage, title, description) in enumerate(DEFAULT_ROADMAP)
        ],
    )


@router.post("/startups")
def create_startup(
    payload: StartupIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        row = connection.execute(
            text(
                """
                INSERT INTO startups
                    (name, tagline, industry, stage, problem, solution,
                     target_customer, business_model, usp, website, is_public, owner_id)
                VALUES
                    (:name, :tagline, :industry, :stage, :problem, :solution,
                     :target_customer, :business_model, :usp, :website, :is_public, :owner_id)
                RETURNING *
                """
            ),
            {**payload.model_dump(), "owner_id": user["id"]},
        ).mappings().one()
        seed_roadmap(connection, row["id"])
        connection.execute(
            text("UPDATE users SET account_type = 'founder' WHERE id = :id"),
            {"id": user["id"]},
        )
        return dict(row)


@router.put("/startups/{startup_id}")
def update_startup(
    startup_id: UUID,
    payload: StartupUpdate,
    user: dict = Depends(require_current_user),
):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")

    assignments = ", ".join(f"{column} = :{column}" for column in values)
    values["id"] = startup_id
    with engine.begin() as connection:
        values["owner_id"] = user["id"]
        result = connection.execute(
            text(
                f"UPDATE startups SET {assignments}, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = :id AND owner_id = :owner_id RETURNING *"
            ),
            values,
        ).mappings().first()
        if result is None:
            raise HTTPException(status_code=404, detail="Startup not found.")
        return dict(result)


@router.delete("/startups/{startup_id}", status_code=204)
def delete_startup(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        result = connection.execute(
            text(
                "DELETE FROM startups WHERE id = :id AND owner_id = :owner_id "
                "RETURNING id"
            ),
            {"id": startup_id, "owner_id": user["id"]},
        ).first()
        if result is None:
            raise HTTPException(status_code=404, detail="Startup not found.")


@router.get("/roadmap/{startup_id}")
def roadmap(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        require_startup(connection, startup_id, user["id"])
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT * FROM roadmap_tasks
                    WHERE startup_id = :id
                    ORDER BY sort_order, created_at
                    """
                ),
                {"id": startup_id},
            ).mappings().all()
        ]


class RoadmapTaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    completed: bool


@router.patch("/roadmap/tasks/{task_id}")
def update_roadmap_task(
    task_id: UUID,
    payload: RoadmapTaskUpdate,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        row = connection.execute(
            text(
                """
                UPDATE roadmap_tasks
                SET completed = :completed
                WHERE id = :id
                  AND EXISTS (
                      SELECT 1 FROM startups s
                      WHERE s.id = roadmap_tasks.startup_id AND s.owner_id = :owner_id
                  )
                RETURNING *
                """
            ),
            {"id": task_id, "completed": payload.completed, "owner_id": user["id"]},
        ).mappings().first()
        if row is None:
            raise HTTPException(status_code=404, detail="Roadmap task not found.")
        return dict(row)


ExperimentStatus = Literal["Planned", "In Progress", "Completed", "Abandoned"]


class ExperimentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    startup_id: UUID
    hypothesis: str = Field(min_length=1, max_length=4000)
    experiment: str | None = Field(default=None, max_length=4000)
    result: str | None = Field(default=None, max_length=4000)
    learning: str | None = Field(default=None, max_length=4000)
    next_action: str | None = Field(default=None, max_length=4000)
    status: ExperimentStatus = "Planned"
    is_public: bool = False

    @field_validator("hypothesis", mode="before")
    @classmethod
    def trim_hypothesis(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Hypothesis must be text.")
        value = value.strip()
        if not value:
            raise ValueError("Hypothesis cannot be blank.")
        return value

    @field_validator("experiment", "result", "learning", "next_action", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("This field must be text.")
        return value.strip() or None


class ExperimentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    hypothesis: str | None = Field(default=None, min_length=1, max_length=4000)
    experiment: str | None = Field(default=None, max_length=4000)
    result: str | None = Field(default=None, max_length=4000)
    learning: str | None = Field(default=None, max_length=4000)
    next_action: str | None = Field(default=None, max_length=4000)
    status: ExperimentStatus | None = None
    is_public: bool | None = None

    @field_validator("hypothesis", mode="before")
    @classmethod
    def trim_optional_hypothesis(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Hypothesis cannot be null.")
        if not isinstance(value, str):
            raise ValueError("Hypothesis must be text.")
        value = value.strip()
        if not value:
            raise ValueError("Hypothesis cannot be blank.")
        return value

    @field_validator("experiment", "result", "learning", "next_action", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("This field must be text.")
        return value.strip() or None

    @field_validator("status", mode="before")
    @classmethod
    def reject_null_status(cls, value: str) -> str:
        if value is None:
            raise ValueError("Status cannot be null.")
        return value

    @field_validator("is_public", mode="before")
    @classmethod
    def reject_null_visibility(cls, value: bool) -> bool:
        if value is None:
            raise ValueError("Visibility cannot be null.")
        return value

@router.post("/experiments")
def create_experiment(
    payload: ExperimentIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        require_startup(connection, payload.startup_id, user["id"])
        row = connection.execute(
            text(
                """
                INSERT INTO experiments
                    (startup_id, hypothesis, experiment, result, learning, next_action, status, is_public)
                VALUES
                    (:startup_id, :hypothesis, :experiment, :result, :learning, :next_action, :status, :is_public)
                RETURNING *
                """
            ),
            payload.model_dump(),
        ).mappings().one()
        return dict(row)


@router.get("/experiments/{startup_id}")
def get_experiments(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        require_startup(connection, startup_id, user["id"])
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT * FROM experiments
                    WHERE startup_id = :id
                    ORDER BY created_at DESC
                    """
                ),
                {"id": startup_id},
            ).mappings().all()
        ]


@router.patch("/experiments/{experiment_id}")
def update_experiment(
    experiment_id: UUID,
    payload: ExperimentUpdate,
    user: dict = Depends(require_current_user),
):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")
    assignments = ", ".join(f"{column} = :{column}" for column in values)
    values["id"] = experiment_id
    with engine.begin() as connection:
        row = connection.execute(
            text(
                f"UPDATE experiments SET {assignments} "
                "WHERE id = :id AND EXISTS ("
                "SELECT 1 FROM startups s WHERE s.id = experiments.startup_id "
                "AND s.owner_id = :owner_id) RETURNING *"
            ),
            {**values, "owner_id": user["id"]},
        ).mappings().first()
        if row is None:
            raise HTTPException(status_code=404, detail="Experiment not found.")
        return dict(row)


@router.delete("/experiments/{experiment_id}", status_code=204)
def delete_experiment(
    experiment_id: UUID,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        result = connection.execute(
            text(
                "DELETE FROM experiments WHERE id = :id AND EXISTS ("
                "SELECT 1 FROM startups s WHERE s.id = experiments.startup_id "
                "AND s.owner_id = :owner_id) RETURNING id"
            ),
            {"id": experiment_id, "owner_id": user["id"]},
        ).first()
        if result is None:
            raise HTTPException(status_code=404, detail="Experiment not found.")
