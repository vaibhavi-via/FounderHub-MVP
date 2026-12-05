BEGIN;
SELECT pg_advisory_xact_lock(742901136514);

INSERT INTO document_guides
(title, category, why_needed, when_needed, who_needs_it, steps, official_reference)
SELECT seed.title, seed.category, seed.why_needed, seed.when_needed,
       seed.who_needs_it, seed.steps, seed.official_reference
FROM (VALUES
    (
        'Business Plan',
        'Planning',
        'Explains the business model and execution plan.',
        'Before pilots, funding, or formal planning.',
        'Founders and teams.',
        'Define problem; describe solution; identify customers; explain revenue; add milestones.',
        'Check the relevant official government or regulatory portal for formal requirements.'
    ),
    (
        'Pitch Deck',
        'Funding',
        'Communicates the startup clearly to partners and investors.',
        'When seeking funding or partnerships.',
        'Founders.',
        'Problem; solution; market; product; traction; business model; team; ask.',
        'Use investor or incubator requirements where applicable.'
    ),
    (
        'Privacy Policy',
        'Compliance',
        'Explains how user data is collected and used.',
        'Before collecting personal data publicly.',
        'Apps and websites handling personal data.',
        'Identify data; purpose; retention; user rights; contact; publish policy.',
        'Check applicable Indian privacy and technology laws.'
    ),
    (
        'Terms & Conditions',
        'Compliance',
        'Defines rules for using the product.',
        'Before public launch.',
        'Online products and services.',
        'Define service; acceptable use; liability; account rules; termination; contact.',
        'Check applicable laws and professional advice for your situation.'
    )
) AS seed(title, category, why_needed, when_needed, who_needs_it, steps, official_reference)
WHERE NOT EXISTS (
    SELECT 1
    FROM document_guides existing
    WHERE existing.title = seed.title
);

INSERT INTO founder_experiences
(founder_name, startup_name, industry, title, situation, action_taken, result, learning, tags)
SELECT seed.founder_name, seed.startup_name, seed.industry, seed.title,
       seed.situation, seed.action_taken, seed.result, seed.learning, seed.tags
FROM (VALUES
    (
        'Aarav Mehta',
        'CampusCart',
        'EdTech',
        'We tested before building',
        'We thought students wanted a full marketplace.',
        'Interviewed 30 students and ran a landing page.',
        'Only 9 showed strong interest.',
        'We narrowed the problem before coding.',
        'validation,students'
    ),
    (
        'Riya Shah',
        'LocalBite',
        'FoodTech',
        'Our first pricing test failed',
        'Our first subscription price was too high.',
        'Tested three price points with a small user group.',
        'The middle price got the most signups.',
        'Pricing should be tested, not assumed.',
        'pricing,validation'
    ),
    (
        'Kabir Joshi',
        'SkillSprint',
        'EdTech',
        'We changed our target customer',
        'College students were hard to convert initially.',
        'Compared interview results across student and fresh-graduate groups.',
        'Fresh graduates showed stronger intent.',
        'Customer discovery can change the original idea.',
        'customers,pivot'
    )
) AS seed(founder_name, startup_name, industry, title, situation, action_taken, result, learning, tags)
WHERE NOT EXISTS (
    SELECT 1
    FROM founder_experiences existing
    WHERE existing.title = seed.title
);

INSERT INTO users
(name, email, password_hash)
VALUES
(
    'Demo Founder',
    'demo@founderhub.local',
    'demo-password-hash'
)
ON CONFLICT(email) DO NOTHING;

COMMIT;
