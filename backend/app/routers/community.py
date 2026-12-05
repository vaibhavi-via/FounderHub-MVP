from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from ..auth import require_current_user
from ..db import engine

router = APIRouter()


class PostIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    post_type: Literal["update", "question", "idea", "suggestion", "problem"]
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("title", "body")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=3000)

    @field_validator("body")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Comment cannot be blank.")
        return value


class IdeaPostIn(PostIn):
    post_type: Literal["problem", "question", "idea", "suggestion"]


class ConnectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["accepted", "declined", "cancelled"]


def require_public_startup(connection, startup_id: UUID):
    startup = connection.execute(
        text(
            """
            SELECT s.*, u.name AS founder_name
            FROM startups AS s
            LEFT JOIN users AS u ON u.id = s.owner_id
            WHERE s.id = :id AND s.is_public = TRUE
            """
        ),
        {"id": startup_id},
    ).mappings().first()
    if startup is None:
        raise HTTPException(status_code=404, detail="Public startup not found.")
    return startup


def require_public_post(connection, post_id: UUID):
    post = connection.execute(
        text(
            """
            SELECT p.*, s.owner_id, COALESCE(s.is_public, TRUE) AS is_public
            FROM community_posts AS p
            LEFT JOIN startups AS s ON s.id = p.startup_id
            WHERE p.id = :id
            """
        ),
        {"id": post_id},
    ).mappings().first()
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    return post


def require_public_experiment(connection, experiment_id: UUID):
    experiment = connection.execute(
        text(
            """
            SELECT e.*, s.owner_id, s.is_public
            FROM experiments AS e
            JOIN startups AS s ON s.id = e.startup_id
            WHERE e.id = :id AND e.is_public = TRUE AND s.is_public = TRUE
            """
        ),
        {"id": experiment_id},
    ).mappings().first()
    if experiment is None:
        raise HTTPException(status_code=404, detail="Public experiment not found.")
    return experiment


@router.get("/ideas")
def community_ideas(
    limit: int = Query(default=50, ge=1, le=100),
    user: dict = Depends(require_current_user),
):
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT p.id, p.startup_id, p.author_id, p.post_type, p.title, p.body,
                           p.created_at, p.updated_at, u.name AS author_name,
                           (SELECT count(*) FROM community_post_votes v
                            WHERE v.post_id = p.id) AS vote_count,
                           EXISTS (SELECT 1 FROM community_post_votes v
                                   WHERE v.post_id = p.id AND v.user_id = :user_id)
                               AS voted_by_me,
                           (SELECT count(*) FROM community_comments c
                            WHERE c.post_id = p.id) AS comment_count
                    FROM community_posts p
                    JOIN users u ON u.id = p.author_id
                    WHERE p.startup_id IS NULL
                    ORDER BY p.created_at DESC
                    LIMIT :limit
                    """
                ),
                {"user_id": user["id"], "limit": limit},
            ).mappings().all()
        ]


@router.post("/ideas", status_code=201)
def create_community_idea(
    payload: IdeaPostIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        return dict(
            connection.execute(
                text(
                    """
                    INSERT INTO community_posts (author_id, post_type, title, body)
                    VALUES (:author_id, :post_type, :title, :body)
                    RETURNING *
                    """
                ),
                {"author_id": user["id"], **payload.model_dump()},
            ).mappings().one()
        )


@router.get("/startups")
def discover_startups(
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    user: dict = Depends(require_current_user),
):
    search = f"%{q.strip()}%" if q and q.strip() else None
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT s.id, s.owner_id, s.name, s.tagline, s.industry, s.stage,
                           s.problem, s.solution, s.target_customer, s.business_model,
                           s.usp, s.website, s.progress, s.created_at, s.updated_at,
                           u.name AS founder_name,
                           (SELECT count(*) FROM startup_follows f WHERE f.startup_id = s.id) AS follower_count,
                           EXISTS (
                               SELECT 1 FROM startup_follows f
                               WHERE f.startup_id = s.id AND f.user_id = :user_id
                           ) AS followed_by_me
                    FROM startups AS s
                    LEFT JOIN users AS u ON u.id = s.owner_id
                    WHERE s.is_public = TRUE
                      AND (
                          :search IS NULL
                          OR s.name ILIKE :search
                          OR COALESCE(s.tagline, '') ILIKE :search
                          OR COALESCE(s.problem, '') ILIKE :search
                          OR COALESCE(s.industry, '') ILIKE :search
                      )
                    ORDER BY follower_count DESC, s.created_at DESC
                    LIMIT :limit
                    """
                ),
                {"user_id": user["id"], "search": search, "limit": limit},
            ).mappings().all()
        ]


@router.get("/startups/{startup_id}")
def startup_profile(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        startup = require_public_startup(connection, startup_id)
        details = dict(startup)
        details["follower_count"] = connection.execute(
            text("SELECT count(*) FROM startup_follows WHERE startup_id = :id"),
            {"id": startup_id},
        ).scalar_one()
        details["followed_by_me"] = connection.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1 FROM startup_follows
                    WHERE startup_id = :startup_id AND user_id = :user_id
                )
                """
            ),
            {"startup_id": startup_id, "user_id": user["id"]},
        ).scalar_one()
        return details


@router.post("/startups/{startup_id}/follow", status_code=204)
def follow_startup(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        require_public_startup(connection, startup_id)
        connection.execute(
            text(
                """
                INSERT INTO startup_follows (startup_id, user_id)
                VALUES (:startup_id, :user_id)
                ON CONFLICT (startup_id, user_id) DO NOTHING
                """
            ),
            {"startup_id": startup_id, "user_id": user["id"]},
        )


@router.delete("/startups/{startup_id}/follow", status_code=204)
def unfollow_startup(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        require_public_startup(connection, startup_id)
        connection.execute(
            text(
                "DELETE FROM startup_follows "
                "WHERE startup_id = :startup_id AND user_id = :user_id"
            ),
            {"startup_id": startup_id, "user_id": user["id"]},
        )


@router.get("/startups/{startup_id}/posts")
def startup_posts(startup_id: UUID, user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        require_public_startup(connection, startup_id)
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT p.id, p.startup_id, p.author_id, p.post_type, p.title,
                           p.body, p.created_at, p.updated_at, u.name AS author_name,
                           (SELECT count(*) FROM community_post_votes v
                            WHERE v.post_id = p.id) AS vote_count,
                           EXISTS (SELECT 1 FROM community_post_votes v
                                   WHERE v.post_id = p.id AND v.user_id = :user_id)
                               AS voted_by_me,
                           (SELECT count(*) FROM community_comments c
                            WHERE c.post_id = p.id) AS comment_count
                    FROM community_posts p
                    JOIN users u ON u.id = p.author_id
                    WHERE p.startup_id = :startup_id
                    ORDER BY p.created_at DESC
                    """
                ),
                {"startup_id": startup_id, "user_id": user["id"]},
            ).mappings().all()
        ]


@router.post("/startups/{startup_id}/posts", status_code=201)
def create_post(
    startup_id: UUID,
    payload: PostIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        startup = connection.execute(
            text("SELECT owner_id FROM startups WHERE id = :id AND is_public = TRUE"),
            {"id": startup_id},
        ).mappings().first()
        if startup is None:
            raise HTTPException(status_code=404, detail="Public startup not found.")
        if payload.post_type == "update" and startup["owner_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the startup owner can post an update.")
        return dict(
            connection.execute(
                text(
                    """
                    INSERT INTO community_posts
                        (startup_id, author_id, post_type, title, body)
                    VALUES (:startup_id, :author_id, :post_type, :title, :body)
                    RETURNING *
                    """
                ),
                {
                    "startup_id": startup_id,
                    "author_id": user["id"],
                    **payload.model_dump(),
                },
            ).mappings().one()
        )


@router.delete("/posts/{post_id}", status_code=204)
def delete_post(post_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        deleted = connection.execute(
            text(
                """
                DELETE FROM community_posts p
                WHERE p.id = :id
                  AND (
                      p.author_id = :user_id
                      OR EXISTS (
                          SELECT 1 FROM startups s
                          WHERE s.id = p.startup_id AND s.owner_id = :user_id
                      )
                  )
                RETURNING p.id
                """
            ),
            {"id": post_id, "user_id": user["id"]},
        ).first()
        if deleted is None:
            raise HTTPException(status_code=404, detail="Post not found.")


@router.get("/posts/{post_id}/comments")
def post_comments(post_id: UUID, user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        post = require_public_post(connection, post_id)
        if not post["is_public"] and post["owner_id"] != user["id"]:
            raise HTTPException(status_code=404, detail="Post not found.")
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT c.id, c.post_id, c.author_id, c.body, c.created_at,
                           u.name AS author_name
                    FROM community_comments c
                    JOIN users u ON u.id = c.author_id
                    WHERE c.post_id = :post_id
                    ORDER BY c.created_at
                    """
                ),
                {"post_id": post_id},
            ).mappings().all()
        ]


@router.post("/posts/{post_id}/comments", status_code=201)
def add_post_comment(
    post_id: UUID,
    payload: CommentIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        post = require_public_post(connection, post_id)
        if not post["is_public"] and post["owner_id"] != user["id"]:
            raise HTTPException(status_code=404, detail="Post not found.")
        return dict(
            connection.execute(
                text(
                    """
                    INSERT INTO community_comments (post_id, author_id, body)
                    VALUES (:post_id, :author_id, :body)
                    RETURNING *
                    """
                ),
                {"post_id": post_id, "author_id": user["id"], "body": payload.body},
            ).mappings().one()
        )


@router.post("/posts/{post_id}/vote", status_code=204)
def vote_for_post(post_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        post = require_public_post(connection, post_id)
        if not post["is_public"]:
            raise HTTPException(status_code=404, detail="Post not found.")
        if post["post_type"] not in {"idea", "suggestion", "problem"}:
            raise HTTPException(status_code=409, detail="Only ideas and suggestions can receive votes.")
        connection.execute(
            text(
                """
                INSERT INTO community_post_votes (post_id, user_id)
                VALUES (:post_id, :user_id)
                ON CONFLICT (post_id, user_id) DO NOTHING
                """
            ),
            {"post_id": post_id, "user_id": user["id"]},
        )


@router.delete("/posts/{post_id}/vote", status_code=204)
def remove_post_vote(post_id: UUID, user: dict = Depends(require_current_user)):
    with engine.begin() as connection:
        post = require_public_post(connection, post_id)
        if not post["is_public"]:
            raise HTTPException(status_code=404, detail="Post not found.")
        connection.execute(
            text(
                """
                DELETE FROM community_post_votes
                WHERE post_id = :post_id AND user_id = :user_id
                """
            ),
            {"post_id": post_id, "user_id": user["id"]},
        )


@router.get(
    "/startups/{startup_id}/experiments",
    dependencies=[Depends(require_current_user)],
)
def public_experiments(startup_id: UUID):
    with engine.connect() as connection:
        require_public_startup(connection, startup_id)
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT e.id, e.startup_id, e.hypothesis, e.experiment, e.result,
                           e.learning, e.next_action, e.status, e.created_at,
                           (SELECT count(*) FROM community_comments c
                            WHERE c.experiment_id = e.id) AS comment_count
                    FROM experiments e
                    WHERE e.startup_id = :startup_id AND e.is_public = TRUE
                    ORDER BY e.created_at DESC
                    """
                ),
                {"startup_id": startup_id},
            ).mappings().all()
        ]


@router.get(
    "/experiments/{experiment_id}/comments",
    dependencies=[Depends(require_current_user)],
)
def experiment_comments(experiment_id: UUID):
    with engine.connect() as connection:
        require_public_experiment(connection, experiment_id)
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT c.id, c.experiment_id, c.author_id, c.body, c.created_at,
                           u.name AS author_name
                    FROM community_comments c
                    JOIN users u ON u.id = c.author_id
                    WHERE c.experiment_id = :experiment_id
                    ORDER BY c.created_at
                    """
                ),
                {"experiment_id": experiment_id},
            ).mappings().all()
        ]


@router.post("/experiments/{experiment_id}/comments", status_code=201)
def add_experiment_comment(
    experiment_id: UUID,
    payload: CommentIn,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        require_public_experiment(connection, experiment_id)
        return dict(
            connection.execute(
                text(
                    """
                    INSERT INTO community_comments (experiment_id, author_id, body)
                    VALUES (:experiment_id, :author_id, :body)
                    RETURNING *
                    """
                ),
                {
                    "experiment_id": experiment_id,
                    "author_id": user["id"],
                    "body": payload.body,
                },
            ).mappings().one()
        )


@router.get("/people")
def discover_people(
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    user: dict = Depends(require_current_user),
):
    search = f"%{q.strip()}%" if q and q.strip() else None
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT id, name, account_type, bio, skills, interests,
                           availability, website, created_at
                    FROM users
                    WHERE id <> :user_id
                      AND (
                          :search IS NULL
                          OR name ILIKE :search
                          OR COALESCE(bio, '') ILIKE :search
                          OR COALESCE(skills, '') ILIKE :search
                          OR COALESCE(interests, '') ILIKE :search
                      )
                    ORDER BY created_at DESC
                    LIMIT :limit
                    """
                ),
                {"user_id": user["id"], "search": search, "limit": limit},
            ).mappings().all()
        ]


@router.post("/connections/{recipient_id}", status_code=201)
def request_connection(
    recipient_id: UUID,
    user: dict = Depends(require_current_user),
):
    if recipient_id == user["id"]:
        raise HTTPException(status_code=422, detail="You cannot connect with yourself.")
    try:
        with engine.begin() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM users WHERE id = :id"),
                {"id": recipient_id},
            ).first()
            if exists is None:
                raise HTTPException(status_code=404, detail="Profile not found.")
            previous = connection.execute(
                text(
                    """
                    SELECT * FROM connection_requests
                    WHERE (requester_id = :requester_id AND recipient_id = :recipient_id)
                       OR (requester_id = :recipient_id AND recipient_id = :requester_id)
                    ORDER BY (status = 'accepted') DESC, created_at DESC
                    LIMIT 1
                    FOR UPDATE
                    """
                ),
                {"requester_id": user["id"], "recipient_id": recipient_id},
            ).mappings().first()
            if previous and previous["status"] in {"pending", "accepted"}:
                raise HTTPException(
                    status_code=409,
                    detail="A pending request or accepted connection already exists.",
                )
            if previous and previous["requester_id"] == user["id"]:
                reopened = connection.execute(
                    text(
                        """
                        UPDATE connection_requests
                        SET status = 'pending', updated_at = CURRENT_TIMESTAMP
                        WHERE id = :id
                        RETURNING *
                        """
                    ),
                    {"id": previous["id"]},
                ).mappings().one()
                return dict(reopened)
            request = connection.execute(
                text(
                    """
                    INSERT INTO connection_requests (requester_id, recipient_id)
                    VALUES (:requester_id, :recipient_id)
                    RETURNING *
                    """
                ),
                {"requester_id": user["id"], "recipient_id": recipient_id},
            ).mappings().one()
            return dict(request)
    except IntegrityError as error:
        raise HTTPException(
            status_code=409,
            detail="A connection request already exists between these accounts.",
        ) from error


@router.get("/connections")
def list_connections(user: dict = Depends(require_current_user)):
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    """
                    SELECT c.id, c.requester_id, c.recipient_id, c.status, c.created_at,
                           requester.name AS requester_name,
                           recipient.name AS recipient_name,
                           CASE WHEN c.requester_id = :user_id
                                THEN recipient.id ELSE requester.id END AS other_user_id,
                           CASE WHEN c.requester_id = :user_id
                                THEN recipient.name ELSE requester.name END AS other_name,
                           (c.recipient_id = :user_id) AS incoming
                    FROM connection_requests c
                    JOIN users requester ON requester.id = c.requester_id
                    JOIN users recipient ON recipient.id = c.recipient_id
                    WHERE c.requester_id = :user_id OR c.recipient_id = :user_id
                    ORDER BY c.created_at DESC
                    """
                ),
                {"user_id": user["id"]},
            ).mappings().all()
        ]


@router.patch("/connections/{request_id}")
def update_connection(
    request_id: UUID,
    payload: ConnectionUpdate,
    user: dict = Depends(require_current_user),
):
    with engine.begin() as connection:
        request = connection.execute(
            text(
                """
                SELECT * FROM connection_requests
                WHERE id = :id AND (requester_id = :user_id OR recipient_id = :user_id)
                FOR UPDATE
                """
            ),
            {"id": request_id, "user_id": user["id"]},
        ).mappings().first()
        if request is None:
            raise HTTPException(status_code=404, detail="Connection request not found.")
        if payload.status in {"accepted", "declined"}:
            if request["recipient_id"] != user["id"] or request["status"] != "pending":
                raise HTTPException(status_code=403, detail="Only the recipient can respond to a pending request.")
        elif request["requester_id"] != user["id"] or request["status"] != "pending":
            raise HTTPException(status_code=403, detail="Only the requester can cancel a pending request.")

        if payload.status == "cancelled":
            connection.execute(
                text("DELETE FROM connection_requests WHERE id = :id"),
                {"id": request_id},
            )
            return {"id": request_id, "status": "cancelled"}

        updated = connection.execute(
            text(
                """
                UPDATE connection_requests
                SET status = :status, updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
                RETURNING *
                """
            ),
            {"id": request_id, "status": payload.status},
        ).mappings().one()
        return dict(updated)
