UPDATE startups
SET name = COALESCE(NULLIF(btrim(name), ''), 'Legacy startup'),
    stage = COALESCE(NULLIF(btrim(stage), ''), 'Idea'),
    progress = COALESCE(progress, 0)
WHERE name IS DISTINCT FROM btrim(name)
   OR btrim(name) = ''
   OR stage IS NULL
   OR btrim(stage) = ''
   OR progress IS NULL;

UPDATE roadmap_tasks
SET stage = COALESCE(NULLIF(btrim(stage), ''), 'Legacy'),
    title = COALESCE(NULLIF(btrim(title), ''), 'Legacy roadmap task'),
    sort_order = COALESCE(sort_order, 0),
    completed = COALESCE(completed, FALSE)
WHERE stage IS DISTINCT FROM btrim(stage)
   OR title IS DISTINCT FROM btrim(title)
   OR btrim(stage) = ''
   OR btrim(title) = ''
   OR sort_order IS NULL
   OR completed IS NULL;

UPDATE experiments
SET hypothesis = COALESCE(NULLIF(btrim(hypothesis), ''), 'Legacy experiment'),
    status = CASE lower(COALESCE(NULLIF(btrim(status), ''), 'planned'))
        WHEN 'in progress' THEN 'In Progress'
        WHEN 'active' THEN 'In Progress'
        WHEN 'running' THEN 'In Progress'
        WHEN 'completed' THEN 'Completed'
        WHEN 'complete' THEN 'Completed'
        WHEN 'done' THEN 'Completed'
        WHEN 'abandoned' THEN 'Abandoned'
        ELSE 'Planned'
    END
WHERE hypothesis IS NULL
   OR btrim(hypothesis) = ''
   OR status IS NULL
   OR btrim(status) = ''
   OR status NOT IN ('Planned', 'In Progress', 'Completed', 'Abandoned');

UPDATE startup_documents
SET file_name = COALESCE(NULLIF(btrim(file_name), ''), 'legacy-upload'),
    status = COALESCE(NULLIF(btrim(status), ''), 'Uploaded')
WHERE file_name IS NULL
   OR btrim(file_name) = ''
   OR status IS NULL
   OR btrim(status) = '';

UPDATE ai_analyses
SET idea = COALESCE(NULLIF(btrim(idea), ''), 'Legacy analysis'),
    result = CASE
        WHEN jsonb_typeof(result) = 'object' THEN result
        WHEN result IS NULL THEN '{}'::jsonb
        ELSE jsonb_build_object('legacy_result', result)
    END
WHERE idea IS NULL
   OR btrim(idea) = ''
   OR result IS NULL
   OR jsonb_typeof(result) <> 'object';

ALTER TABLE startups
    ALTER COLUMN name SET NOT NULL,
    ALTER COLUMN stage SET NOT NULL,
    ALTER COLUMN progress SET DEFAULT 0,
    ALTER COLUMN progress SET NOT NULL;

ALTER TABLE roadmap_tasks
    ALTER COLUMN startup_id SET NOT NULL,
    ALTER COLUMN stage SET NOT NULL,
    ALTER COLUMN title SET NOT NULL,
    ALTER COLUMN sort_order SET DEFAULT 0,
    ALTER COLUMN sort_order SET NOT NULL,
    ALTER COLUMN completed SET DEFAULT FALSE,
    ALTER COLUMN completed SET NOT NULL;

ALTER TABLE experiments
    ALTER COLUMN startup_id SET NOT NULL,
    ALTER COLUMN hypothesis SET NOT NULL,
    ALTER COLUMN status SET DEFAULT 'Planned',
    ALTER COLUMN status SET NOT NULL;

ALTER TABLE startup_documents
    ALTER COLUMN startup_id SET NOT NULL,
    ALTER COLUMN file_name SET NOT NULL,
    ALTER COLUMN status SET DEFAULT 'Uploaded',
    ALTER COLUMN status SET NOT NULL;

ALTER TABLE ai_analyses
    ALTER COLUMN idea SET NOT NULL,
    ALTER COLUMN result SET DEFAULT '{}'::jsonb,
    ALTER COLUMN result SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND conname = 'startups_name_nonempty_check'
    ) THEN
        ALTER TABLE startups
            ADD CONSTRAINT startups_name_nonempty_check CHECK (length(btrim(name)) > 0) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND conname = 'startups_progress_range_check'
    ) THEN
        ALTER TABLE startups
            ADD CONSTRAINT startups_progress_range_check CHECK (progress BETWEEN 0 AND 100) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND conname = 'startups_stage_nonempty_check'
    ) THEN
        ALTER TABLE startups
            ADD CONSTRAINT startups_stage_nonempty_check CHECK (length(btrim(stage)) > 0) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'roadmap_tasks'::regclass
          AND conname = 'roadmap_tasks_content_check'
    ) THEN
        ALTER TABLE roadmap_tasks
            ADD CONSTRAINT roadmap_tasks_content_check
            CHECK (length(btrim(stage)) > 0 AND length(btrim(title)) > 0 AND sort_order >= 0) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'experiments'::regclass
          AND conname = 'experiments_hypothesis_nonempty_check'
    ) THEN
        ALTER TABLE experiments
            ADD CONSTRAINT experiments_hypothesis_nonempty_check
            CHECK (length(btrim(hypothesis)) > 0) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'experiments'::regclass
          AND conname = 'experiments_status_check'
    ) THEN
        ALTER TABLE experiments
            ADD CONSTRAINT experiments_status_check
            CHECK (status IN ('Planned', 'In Progress', 'Completed', 'Abandoned')) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_documents'::regclass
          AND conname = 'startup_documents_file_name_nonempty_check'
    ) THEN
        ALTER TABLE startup_documents
            ADD CONSTRAINT startup_documents_file_name_nonempty_check
            CHECK (length(btrim(file_name)) > 0) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'ai_analyses'::regclass
          AND conname = 'ai_analyses_content_check'
    ) THEN
        ALTER TABLE ai_analyses
            ADD CONSTRAINT ai_analyses_content_check
            CHECK (length(btrim(idea)) > 0 AND jsonb_typeof(result) = 'object') NOT VALID;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'roadmap_tasks'::regclass
          AND confrelid = 'startups'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE roadmap_tasks
            ADD CONSTRAINT roadmap_tasks_startup_p2_fkey
            FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'experiments'::regclass
          AND confrelid = 'startups'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE experiments
            ADD CONSTRAINT experiments_startup_p2_fkey
            FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_documents'::regclass
          AND confrelid = 'startups'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE startup_documents
            ADD CONSTRAINT startup_documents_startup_p2_fkey
            FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_documents'::regclass
          AND confrelid = 'document_guides'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE startup_documents
            ADD CONSTRAINT startup_documents_guide_p2_fkey
            FOREIGN KEY (guide_id) REFERENCES document_guides(id) ON DELETE SET NULL NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'ai_analyses'::regclass
          AND confrelid = 'startups'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE ai_analyses
            ADD CONSTRAINT ai_analyses_startup_p2_fkey
            FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_bookmarks'::regclass
          AND confrelid = 'startups'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE startup_bookmarks
            ADD CONSTRAINT startup_bookmarks_startup_p2_fkey
            FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_bookmarks'::regclass
          AND confrelid = 'founder_experiences'::regclass
          AND contype = 'f'
    ) THEN
        ALTER TABLE startup_bookmarks
            ADD CONSTRAINT startup_bookmarks_experience_p2_fkey
            FOREIGN KEY (experience_id) REFERENCES founder_experiences(id) ON DELETE CASCADE NOT VALID;
    END IF;
END
$$;

ALTER TABLE startups VALIDATE CONSTRAINT startups_name_nonempty_check;
ALTER TABLE startups VALIDATE CONSTRAINT startups_progress_range_check;
ALTER TABLE startups VALIDATE CONSTRAINT startups_stage_nonempty_check;
ALTER TABLE roadmap_tasks VALIDATE CONSTRAINT roadmap_tasks_content_check;
ALTER TABLE experiments VALIDATE CONSTRAINT experiments_hypothesis_nonempty_check;
ALTER TABLE experiments VALIDATE CONSTRAINT experiments_status_check;
ALTER TABLE startup_documents VALIDATE CONSTRAINT startup_documents_file_name_nonempty_check;
ALTER TABLE ai_analyses VALIDATE CONSTRAINT ai_analyses_content_check;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'roadmap_tasks'::regclass
          AND conname = 'roadmap_tasks_startup_p2_fkey'
    ) THEN
        ALTER TABLE roadmap_tasks VALIDATE CONSTRAINT roadmap_tasks_startup_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'experiments'::regclass
          AND conname = 'experiments_startup_p2_fkey'
    ) THEN
        ALTER TABLE experiments VALIDATE CONSTRAINT experiments_startup_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_documents'::regclass
          AND conname = 'startup_documents_startup_p2_fkey'
    ) THEN
        ALTER TABLE startup_documents VALIDATE CONSTRAINT startup_documents_startup_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_documents'::regclass
          AND conname = 'startup_documents_guide_p2_fkey'
    ) THEN
        ALTER TABLE startup_documents VALIDATE CONSTRAINT startup_documents_guide_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'ai_analyses'::regclass
          AND conname = 'ai_analyses_startup_p2_fkey'
    ) THEN
        ALTER TABLE ai_analyses VALIDATE CONSTRAINT ai_analyses_startup_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_bookmarks'::regclass
          AND conname = 'startup_bookmarks_startup_p2_fkey'
    ) THEN
        ALTER TABLE startup_bookmarks VALIDATE CONSTRAINT startup_bookmarks_startup_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_bookmarks'::regclass
          AND conname = 'startup_bookmarks_experience_p2_fkey'
    ) THEN
        ALTER TABLE startup_bookmarks VALIDATE CONSTRAINT startup_bookmarks_experience_p2_fkey;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS roadmap_tasks_startup_sort_unique
    ON roadmap_tasks(startup_id, sort_order);
CREATE INDEX IF NOT EXISTS startups_owner_id_idx
    ON startups(owner_id);
