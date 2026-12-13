CREATE TABLE IF NOT EXISTS evidence_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    startup_id UUID REFERENCES startups(id) ON DELETE SET NULL,
    report_type VARCHAR(40),
    report_id UUID,
    evidence_type VARCHAR(40) NOT NULL,
    stance VARCHAR(20) NOT NULL DEFAULT 'neutral',
    source_name VARCHAR(200) NOT NULL,
    source_url TEXT,
    title VARCHAR(500),
    description TEXT NOT NULL,
    claim TEXT,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    publication_date DATE,
    domain_id VARCHAR(80) REFERENCES innovation_domains(id) ON DELETE SET NULL,
    verification_status VARCHAR(40) NOT NULL DEFAULT 'unverified',
    licence_or_terms TEXT,
    attribution TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT evidence_type_check CHECK (
        evidence_type IN (
            'scientific_research',
            'existing_patent',
            'government_dataset',
            'customer_survey',
            'experiment',
            'ai_hypothesis',
            'manual'
        )
    ),
    CONSTRAINT evidence_stance_check CHECK (
        stance IN ('supporting', 'contradictory', 'missing', 'neutral')
    ),
    CONSTRAINT evidence_verification_check CHECK (
        verification_status IN (
            'verified_external',
            'user_provided',
            'customer_feedback',
            'experiment_result',
            'ai_generated',
            'unverified'
        )
    ),
    CONSTRAINT evidence_description_check CHECK (length(btrim(description)) > 0)
);

CREATE INDEX IF NOT EXISTS evidence_records_owner_created_idx
    ON evidence_records(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS evidence_records_startup_created_idx
    ON evidence_records(startup_id, created_at DESC);
CREATE INDEX IF NOT EXISTS evidence_records_report_idx
    ON evidence_records(report_type, report_id);
CREATE INDEX IF NOT EXISTS evidence_records_type_domain_idx
    ON evidence_records(evidence_type, domain_id);
