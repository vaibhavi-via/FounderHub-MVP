ALTER TABLE users
    ADD COLUMN IF NOT EXISTS account_type VARCHAR(20) NOT NULL DEFAULT 'user',
    ADD COLUMN IF NOT EXISTS bio TEXT,
    ADD COLUMN IF NOT EXISTS skills TEXT,
    ADD COLUMN IF NOT EXISTS interests TEXT,
    ADD COLUMN IF NOT EXISTS availability VARCHAR(500),
    ADD COLUMN IF NOT EXISTS website VARCHAR(500);

UPDATE users
SET email = lower(btrim(email))
WHERE email IS DISTINCT FROM lower(btrim(email));

CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_idx
    ON users (lower(email));

DO $$
DECLARE
    owner_column SMALLINT;
    constraint_name TEXT;
BEGIN
    SELECT attnum INTO owner_column
    FROM pg_attribute
    WHERE attrelid = 'startups'::regclass AND attname = 'owner_id';

    IF to_regclass('founders') IS NOT NULL THEN
        FOR constraint_name IN
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'startups'::regclass
              AND contype = 'f'
              AND conkey = ARRAY[owner_column]
              AND confrelid = to_regclass('founders')
        LOOP
            EXECUTE format('ALTER TABLE startups DROP CONSTRAINT %%I', constraint_name);
        END LOOP;
    END IF;
END
$$;

DO $$
BEGIN
    IF to_regclass('founders') IS NOT NULL
       AND EXISTS (
           SELECT 1 FROM information_schema.columns
           WHERE table_schema = current_schema()
             AND table_name = 'founders'
             AND column_name = 'user_id'
       ) THEN
        EXECUTE '
            UPDATE startups AS startup
            SET owner_id = founder.user_id
            FROM founders AS founder
            WHERE startup.owner_id = founder.id
              AND founder.user_id IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM users AS existing_user
                  WHERE existing_user.id = startup.owner_id
              )
        ';
    END IF;
END
$$;

UPDATE startups
SET owner_id = NULL
WHERE owner_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM users WHERE users.id = startups.owner_id);

DO $$
DECLARE
    owner_column SMALLINT;
    constraint_name TEXT;
BEGIN
    SELECT attnum INTO owner_column
    FROM pg_attribute
    WHERE attrelid = 'startups'::regclass AND attname = 'owner_id';

    FOR constraint_name IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND contype = 'f'
          AND conkey = ARRAY[owner_column]
          AND confrelid <> 'users'::regclass
    LOOP
        EXECUTE format('ALTER TABLE startups DROP CONSTRAINT %%I', constraint_name);
    END LOOP;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND contype = 'f'
          AND conkey = ARRAY[owner_column]
          AND confrelid = 'users'::regclass
    ) THEN
        ALTER TABLE startups
            ADD CONSTRAINT startups_owner_id_users_fkey
            FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE NOT VALID;
    END IF;
END
$$;

ALTER TABLE startups
    ADD COLUMN IF NOT EXISTS is_public BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE experiments
    ADD COLUMN IF NOT EXISTS is_public BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE ai_analyses
    ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users(id) ON DELETE CASCADE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'users'::regclass
          AND conname = 'users_account_type_check'
    ) THEN
        ALTER TABLE users
            ADD CONSTRAINT users_account_type_check
            CHECK (account_type IN ('user', 'founder')) NOT VALID;
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS startup_follows (
    startup_id UUID NOT NULL REFERENCES startups(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (startup_id, user_id)
);

CREATE TABLE IF NOT EXISTS community_posts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    startup_id UUID REFERENCES startups(id) ON DELETE CASCADE,
    author_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    post_type VARCHAR(20) NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT community_posts_type_check
        CHECK (post_type IN ('update', 'question', 'idea', 'suggestion', 'problem')),
    CONSTRAINT community_posts_update_startup_check
        CHECK (post_type <> 'update' OR startup_id IS NOT NULL),
    CONSTRAINT community_posts_content_check
        CHECK (length(btrim(title)) > 0 AND length(btrim(body)) > 0)
);

CREATE TABLE IF NOT EXISTS community_comments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    post_id UUID REFERENCES community_posts(id) ON DELETE CASCADE,
    experiment_id UUID REFERENCES experiments(id) ON DELETE CASCADE,
    author_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT community_comments_one_target_check
        CHECK (
            (post_id IS NOT NULL AND experiment_id IS NULL)
            OR (post_id IS NULL AND experiment_id IS NOT NULL)
        ),
    CONSTRAINT community_comments_body_check CHECK (length(btrim(body)) > 0)
);

CREATE TABLE IF NOT EXISTS community_post_votes (
    post_id UUID NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (post_id, user_id)
);

CREATE TABLE IF NOT EXISTS connection_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requester_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recipient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT connection_requests_not_self_check CHECK (requester_id <> recipient_id),
    CONSTRAINT connection_requests_status_check
        CHECK (status IN ('pending', 'accepted', 'declined')),
    CONSTRAINT connection_requests_pair_unique UNIQUE (requester_id, recipient_id)
);

CREATE TABLE IF NOT EXISTS auth_rate_limits (
    key_hash CHAR(64) PRIMARY KEY,
    window_started_at TIMESTAMPTZ NOT NULL,
    request_count INTEGER NOT NULL CHECK (request_count > 0)
);

CREATE INDEX IF NOT EXISTS startups_public_created_idx
    ON startups (created_at DESC) WHERE is_public = TRUE;
CREATE INDEX IF NOT EXISTS experiments_public_startup_idx
    ON experiments (startup_id, created_at DESC) WHERE is_public = TRUE;
CREATE INDEX IF NOT EXISTS community_posts_startup_created_idx
    ON community_posts (startup_id, created_at DESC);
CREATE INDEX IF NOT EXISTS community_comments_post_created_idx
    ON community_comments (post_id, created_at);
CREATE INDEX IF NOT EXISTS community_comments_experiment_created_idx
    ON community_comments (experiment_id, created_at);
CREATE INDEX IF NOT EXISTS connection_requests_recipient_status_idx
    ON connection_requests (recipient_id, status, created_at DESC);
CREATE INDEX IF NOT EXISTS connection_requests_requester_status_idx
    ON connection_requests (requester_id, status, created_at DESC);
CREATE INDEX IF NOT EXISTS auth_rate_limits_window_started_idx
    ON auth_rate_limits (window_started_at);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND conname = 'startups_owner_id_users_fkey'
    ) THEN
        ALTER TABLE startups VALIDATE CONSTRAINT startups_owner_id_users_fkey;
    END IF;
END
$$;

ALTER TABLE users VALIDATE CONSTRAINT users_account_type_check;
