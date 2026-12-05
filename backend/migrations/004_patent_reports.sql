CREATE TABLE IF NOT EXISTS patent_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    idea_id UUID REFERENCES startups(id) ON DELETE SET NULL,
    idea TEXT NOT NULL,
    search_keyword VARCHAR(200) NOT NULL,
    patents JSONB NOT NULL DEFAULT '[]'::JSONB,
    analysis JSONB,
    analysis_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS patent_reports_user_created_idx
    ON patent_reports (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS patent_reports_idea_created_idx
    ON patent_reports (idea_id, created_at DESC);
