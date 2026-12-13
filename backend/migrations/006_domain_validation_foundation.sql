CREATE TABLE IF NOT EXISTS innovation_domains (
    id VARCHAR(80) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    description TEXT NOT NULL,
    config JSONB NOT NULL DEFAULT '{}'::JSONB,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS validation_tracks (
    id VARCHAR(40) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    description TEXT NOT NULL,
    evaluation_criteria JSONB NOT NULL DEFAULT '[]'::JSONB,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO innovation_domains (id, name, description, config)
VALUES
    ('agricultural-technology', 'Agricultural Technology', 'Agricultural technologies, irrigation systems, precision agriculture, smart farming, aquaculture, agroforestry, food technology, rainwater harvesting and greenhouses.', '{}'::JSONB),
    ('computational-intelligence', 'Computational Intelligence', 'Artificial intelligence, machine learning, computer vision, computer and IT engineering, blockchain and data science.', '{}'::JSONB),
    ('defence-cyber-security', 'Defence and Cyber Security', 'Defence innovations, cyber security and data privacy.', '{}'::JSONB),
    ('energy', 'Energy', 'Renewable energy sources, energy-saving devices, equipment and processes.', '{}'::JSONB),
    ('healthcare-medical-technology', 'Healthcare/Medical Technology', 'Medical devices, medical electronics, telemedicine, health informatics, pharmaceutical technologies and medical science.', '{}'::JSONB),
    ('industrial-automation', 'Industrial Automation', 'Robotics, instrumentation, Industry 4.0, automatic material handling, microprocessors and IoT.', '{}'::JSONB),
    ('mobility', 'Mobility', 'Automobile engineering, aerospace engineering, eMobility, battery management, converters, charging systems, material handling, drones and safety equipment.', '{}'::JSONB),
    ('safety', 'Safety', 'Human, industrial, social and agricultural safety innovations.', '{}'::JSONB),
    ('sustainable-civil-infrastructure', 'Sustainable Civil Infrastructure', 'Roadways, structures, bridges, buildings, underground infrastructure, natural-hazard protection, transportation, tunnelling, civil engineering and architecture.', '{}'::JSONB),
    ('waste-management', 'Waste Management', 'Recycling, waste-to-energy, biodegradable materials, landfill management, environmental engineering and pollution control.', '{}'::JSONB),
    ('open-innovations', 'Open Innovations', 'Innovative projects that are not included in the other innovation domains.', '{}'::JSONB)
ON CONFLICT (id) DO UPDATE
SET name = EXCLUDED.name,
    description = EXCLUDED.description;

INSERT INTO validation_tracks (id, name, description, evaluation_criteria)
VALUES
    (
        'innovation-track',
        'Innovation Track',
        'For students, researchers and innovators developing technical or practical solutions.',
        '["Problem significance","Technical novelty","Existing research and inventions","Technical feasibility","Resource requirements","Prototype potential","Social or environmental impact","Practical implementation"]'::JSONB
    ),
    (
        'startup-track',
        'Startup Track',
        'For aspiring entrepreneurs and founders exploring commercial opportunities.',
        '["Customer problem","Market demand","Target audience","Competitor analysis","Differentiation","Business model","Commercial feasibility","Growth potential"]'::JSONB
    )
ON CONFLICT (id) DO UPDATE
SET name = EXCLUDED.name,
    description = EXCLUDED.description,
    evaluation_criteria = EXCLUDED.evaluation_criteria;

ALTER TABLE startups
    ADD COLUMN IF NOT EXISTS domain_id VARCHAR(80),
    ADD COLUMN IF NOT EXISTS validation_track_id VARCHAR(40);

ALTER TABLE ai_analyses
    ADD COLUMN IF NOT EXISTS domain_id VARCHAR(80),
    ADD COLUMN IF NOT EXISTS validation_track_id VARCHAR(40);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND conname = 'startups_domain_id_fkey'
    ) THEN
        ALTER TABLE startups
            ADD CONSTRAINT startups_domain_id_fkey
            FOREIGN KEY (domain_id) REFERENCES innovation_domains(id)
            ON DELETE SET NULL;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'startups'::regclass
          AND conname = 'startups_validation_track_id_fkey'
    ) THEN
        ALTER TABLE startups
            ADD CONSTRAINT startups_validation_track_id_fkey
            FOREIGN KEY (validation_track_id) REFERENCES validation_tracks(id)
            ON DELETE SET NULL;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'ai_analyses'::regclass
          AND conname = 'ai_analyses_domain_id_fkey'
    ) THEN
        ALTER TABLE ai_analyses
            ADD CONSTRAINT ai_analyses_domain_id_fkey
            FOREIGN KEY (domain_id) REFERENCES innovation_domains(id)
            ON DELETE SET NULL;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'ai_analyses'::regclass
          AND conname = 'ai_analyses_validation_track_id_fkey'
    ) THEN
        ALTER TABLE ai_analyses
            ADD CONSTRAINT ai_analyses_validation_track_id_fkey
            FOREIGN KEY (validation_track_id) REFERENCES validation_tracks(id)
            ON DELETE SET NULL;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS startups_domain_track_idx
    ON startups(domain_id, validation_track_id);
CREATE INDEX IF NOT EXISTS ai_analyses_domain_track_created_idx
    ON ai_analyses(domain_id, validation_track_id, created_at DESC);
