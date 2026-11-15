@'
-- ============================================================
-- PROJECT 2: ENTERPRISE AI DECISION INTELLIGENCE
-- PROPOSED DATABASE EXTENSION
--
-- IMPORTANT:
-- This is a design prototype only.
-- DO NOT execute against the existing production database yet.
-- Foreign keys must be aligned with existing document/user IDs.
-- ============================================================

-- 1. Document comparison operations

CREATE TABLE IF NOT EXISTS document_comparisons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_a TEXT NOT NULL,
    document_b TEXT NOT NULL,
    comparison_type TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- 2. Individual comparison findings

CREATE TABLE IF NOT EXISTS comparison_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    comparison_id INTEGER NOT NULL,
    finding_type TEXT NOT NULL,
    description TEXT NOT NULL,
    evidence TEXT,
    severity TEXT,

    FOREIGN KEY (comparison_id)
        REFERENCES document_comparisons(id)
);


-- 3. Risk findings

CREATE TABLE IF NOT EXISTS risk_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT,
    risk_category TEXT NOT NULL,
    risk_description TEXT NOT NULL,
    severity TEXT NOT NULL,
    confidence REAL,
    recommended_action TEXT,
    status TEXT DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- 4. Verification results

CREATE TABLE IF NOT EXISTS verification_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id INTEGER NOT NULL,
    verification_status TEXT NOT NULL,
    evidence_reference TEXT,
    confidence REAL,
    explanation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (finding_id)
        REFERENCES risk_findings(id)
);


-- 5. Agent execution tracking

CREATE TABLE IF NOT EXISTS agent_executions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name TEXT NOT NULL,
    task_id TEXT,
    input_data TEXT,
    output_data TEXT,
    execution_status TEXT,
    execution_time REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- 6. Human review records

CREATE TABLE IF NOT EXISTS human_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id INTEGER NOT NULL,
    reviewer_id INTEGER NOT NULL,
    decision TEXT NOT NULL,
    comments TEXT,
    reviewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- 7. Decision audit history

CREATE TABLE IF NOT EXISTS decision_audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id INTEGER,
    user_id INTEGER,
    action TEXT NOT NULL,
    previous_value TEXT,
    new_value TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- 8. AI evaluation measurements

CREATE TABLE IF NOT EXISTS evaluation_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evaluation_name TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

'@ | Set-Content -Path ".\project_docs\decision_schema.sql" -Encoding utf8