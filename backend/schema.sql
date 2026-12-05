CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE TABLE IF NOT EXISTS users (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), name VARCHAR(120) NOT NULL, email VARCHAR(255) UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS startups (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), owner_id UUID REFERENCES users(id) ON DELETE CASCADE, name VARCHAR(160) NOT NULL, tagline TEXT, industry VARCHAR(100), stage VARCHAR(80) DEFAULT 'Idea', problem TEXT, solution TEXT, target_customer TEXT, business_model TEXT, usp TEXT, website TEXT, progress INTEGER DEFAULT 0 CHECK(progress BETWEEN 0 AND 100), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS roadmap_tasks (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), startup_id UUID REFERENCES startups(id) ON DELETE CASCADE, stage VARCHAR(80) NOT NULL, title VARCHAR(200) NOT NULL, description TEXT, sort_order INTEGER DEFAULT 0, completed BOOLEAN DEFAULT FALSE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS experiments (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), startup_id UUID REFERENCES startups(id) ON DELETE CASCADE, hypothesis TEXT NOT NULL, experiment TEXT, result TEXT, learning TEXT, next_action TEXT, status VARCHAR(40) DEFAULT 'Planned', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS founder_experiences (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), founder_name VARCHAR(120) NOT NULL, startup_name VARCHAR(160), industry VARCHAR(100), title VARCHAR(200) NOT NULL, situation TEXT NOT NULL, action_taken TEXT, result TEXT, learning TEXT, tags TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS document_guides (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), title VARCHAR(200) NOT NULL, category VARCHAR(100), why_needed TEXT, when_needed TEXT, who_needs_it TEXT, steps TEXT, official_reference TEXT);
CREATE TABLE IF NOT EXISTS startup_documents (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), startup_id UUID REFERENCES startups(id) ON DELETE CASCADE, guide_id UUID REFERENCES document_guides(id) ON DELETE SET NULL, file_name VARCHAR(255), extracted_text TEXT, status VARCHAR(40) DEFAULT 'Uploaded', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS ai_analyses (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), startup_id UUID REFERENCES startups(id) ON DELETE CASCADE, idea TEXT NOT NULL, result JSONB NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS startup_bookmarks (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), startup_id UUID REFERENCES startups(id) ON DELETE CASCADE, experience_id UUID REFERENCES founder_experiences(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE(startup_id, experience_id));

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'users'
          AND column_name = 'full_name'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'users'
          AND column_name = 'name'
    ) THEN
        ALTER TABLE users RENAME COLUMN full_name TO name;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'name'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'title'
    ) THEN
        ALTER TABLE document_guides RENAME COLUMN name TO title;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'stage'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'category'
    ) THEN
        ALTER TABLE document_guides RENAME COLUMN stage TO category;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'purpose'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'why_needed'
    ) THEN
        ALTER TABLE document_guides RENAME COLUMN purpose TO why_needed;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'requirements'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'who_needs_it'
    ) THEN
        ALTER TABLE document_guides RENAME COLUMN requirements TO who_needs_it;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'official_url'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'document_guides'
          AND column_name = 'official_reference'
    ) THEN
        ALTER TABLE document_guides RENAME COLUMN official_url TO official_reference;
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'startups'
          AND column_name = 'founder_id'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'startups'
          AND column_name = 'owner_id'
    ) THEN
        ALTER TABLE startups RENAME COLUMN founder_id TO owner_id;
    END IF;
END $$;

ALTER TABLE startups
    ADD COLUMN IF NOT EXISTS owner_id UUID REFERENCES users(id) ON DELETE CASCADE,
    ADD COLUMN IF NOT EXISTS tagline TEXT,
    ADD COLUMN IF NOT EXISTS target_customer TEXT,
    ADD COLUMN IF NOT EXISTS business_model TEXT,
    ADD COLUMN IF NOT EXISTS usp TEXT,
    ADD COLUMN IF NOT EXISTS website TEXT,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'startups'
          AND column_name = 'idea'
    ) THEN
        EXECUTE 'UPDATE startups SET tagline = COALESCE(tagline, idea)';
        EXECUTE 'ALTER TABLE startups ALTER COLUMN idea DROP NOT NULL';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'startups'
          AND column_name = 'target_users'
    ) THEN
        EXECUTE 'UPDATE startups SET target_customer = COALESCE(target_customer, target_users)';
    END IF;
END $$;

UPDATE startups
SET updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP);

ALTER TABLE experiments
    ADD COLUMN IF NOT EXISTS experiment TEXT,
    ADD COLUMN IF NOT EXISTS result TEXT,
    ADD COLUMN IF NOT EXISTS next_action TEXT;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'experiments'
          AND column_name = 'title'
    ) THEN
        EXECUTE 'UPDATE experiments SET hypothesis = COALESCE(hypothesis, title)';
        EXECUTE 'ALTER TABLE experiments ALTER COLUMN title DROP NOT NULL';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'experiments'
          AND column_name = 'action'
    ) THEN
        EXECUTE 'UPDATE experiments SET experiment = COALESCE(experiment, action)';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'experiments'
          AND column_name = 'actual_result'
    ) THEN
        EXECUTE 'UPDATE experiments SET result = COALESCE(result, actual_result)';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'experiments'
          AND column_name = 'expected_result'
    ) THEN
        EXECUTE 'UPDATE experiments SET next_action = COALESCE(next_action, expected_result)';
    END IF;
END $$;

UPDATE experiments SET hypothesis = 'Legacy experiment' WHERE hypothesis IS NULL;
ALTER TABLE experiments ALTER COLUMN hypothesis SET NOT NULL;

ALTER TABLE ai_analyses
    ADD COLUMN IF NOT EXISTS idea TEXT,
    ADD COLUMN IF NOT EXISTS result JSONB;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'ai_analyses'
          AND column_name = 'analysis_type'
    ) THEN
        EXECUTE 'UPDATE ai_analyses SET idea = COALESCE(idea, analysis_type, ''Legacy analysis'')';
        EXECUTE 'ALTER TABLE ai_analyses ALTER COLUMN analysis_type DROP NOT NULL';
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'ai_analyses'
          AND column_name = 'result_json'
    ) THEN
        EXECUTE 'UPDATE ai_analyses SET result = COALESCE(result, result_json, ''{}''::jsonb)';
        EXECUTE 'ALTER TABLE ai_analyses ALTER COLUMN result_json DROP NOT NULL';
    END IF;
END $$;

UPDATE ai_analyses SET idea = 'Legacy analysis' WHERE idea IS NULL;
UPDATE ai_analyses SET result = '{}'::jsonb WHERE result IS NULL;
ALTER TABLE ai_analyses ALTER COLUMN idea SET NOT NULL;
ALTER TABLE ai_analyses ALTER COLUMN result SET NOT NULL;

INSERT INTO roadmap_tasks (startup_id, stage, title, description, sort_order)
SELECT startups.id, tasks.stage, tasks.title, tasks.description, tasks.sort_order
FROM startups
CROSS JOIN (VALUES
    (0, 'Idea', 'Describe the customer problem', 'Write down who has the problem and how they solve it today.'),
    (1, 'Problem validation', 'Interview target customers', 'Talk to potential customers and record evidence of the problem.'),
    (2, 'Customer research', 'Define your target customer', 'Identify the initial customer segment and their needs.'),
    (3, 'Competition', 'Research alternatives', 'Compare direct competitors and existing workarounds.'),
    (4, 'Validation experiment', 'Run a small validation test', 'Test demand with a landing page, prototype, or pilot.'),
    (5, 'MVP', 'Define the minimum viable product', 'Build only what is required to test the riskiest assumption.'),
    (6, 'First users', 'Gather feedback from early users', 'Observe usage and collect structured feedback.'),
    (7, 'Growth', 'Choose a repeatable acquisition channel', 'Measure one channel before increasing investment.')
) AS tasks(sort_order, stage, title, description)
WHERE NOT EXISTS (
    SELECT 1 FROM roadmap_tasks existing WHERE existing.startup_id = startups.id
);

ALTER TABLE document_guides
    ADD COLUMN IF NOT EXISTS when_needed TEXT;

UPDATE document_guides
SET when_needed = substring(who_needs_it FROM position('; needed ' IN lower(who_needs_it)) + 9),
    who_needs_it = substring(who_needs_it FROM 1 FOR position('; needed ' IN lower(who_needs_it)) - 1)
WHERE when_needed IS NULL
  AND position('; needed ' IN lower(who_needs_it)) > 0;

CREATE INDEX IF NOT EXISTS startups_created_at_idx ON startups(created_at DESC);
CREATE INDEX IF NOT EXISTS roadmap_tasks_startup_sort_idx ON roadmap_tasks(startup_id, sort_order);
CREATE INDEX IF NOT EXISTS experiments_startup_created_idx ON experiments(startup_id, created_at DESC);
CREATE INDEX IF NOT EXISTS startup_documents_startup_created_idx ON startup_documents(startup_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ai_analyses_startup_created_idx ON ai_analyses(startup_id, created_at DESC);
