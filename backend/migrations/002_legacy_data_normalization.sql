UPDATE startups
SET name = COALESCE(NULLIF(btrim(name), ''), 'Legacy startup'),
    stage = COALESCE(NULLIF(btrim(stage), ''), 'Idea')
WHERE name IS NULL
   OR btrim(name) = ''
   OR name IS DISTINCT FROM btrim(name)
   OR stage IS NULL
   OR btrim(stage) = ''
   OR stage IS DISTINCT FROM btrim(stage);

UPDATE roadmap_tasks
SET stage = COALESCE(NULLIF(btrim(stage), ''), 'Legacy'),
    title = COALESCE(NULLIF(btrim(title), ''), 'Legacy roadmap task')
WHERE stage IS NULL
   OR btrim(stage) = ''
   OR stage IS DISTINCT FROM btrim(stage)
   OR title IS NULL
   OR btrim(title) = ''
   OR title IS DISTINCT FROM btrim(title);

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
   OR hypothesis IS DISTINCT FROM btrim(hypothesis)
   OR status IS NULL
   OR btrim(status) = ''
   OR status NOT IN ('Planned', 'In Progress', 'Completed', 'Abandoned');

UPDATE ai_analyses
SET idea = COALESCE(NULLIF(btrim(idea), ''), 'Legacy analysis'),
    result = CASE
        WHEN jsonb_typeof(result) = 'object' THEN result
        WHEN result IS NULL THEN '{}'::jsonb
        ELSE jsonb_build_object('legacy_result', result)
    END
WHERE idea IS NULL
   OR btrim(idea) = ''
   OR idea IS DISTINCT FROM btrim(idea)
   OR result IS NULL
   OR jsonb_typeof(result) <> 'object';

DO $$
BEGIN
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

    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_bookmarks'::regclass
          AND conname = 'startup_bookmarks_startup_p2_fkey'
    ) THEN
        ALTER TABLE startup_bookmarks
            VALIDATE CONSTRAINT startup_bookmarks_startup_p2_fkey;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startup_bookmarks'::regclass
          AND conname = 'startup_bookmarks_experience_p2_fkey'
    ) THEN
        ALTER TABLE startup_bookmarks
            VALIDATE CONSTRAINT startup_bookmarks_experience_p2_fkey;
    END IF;
END
$$;
