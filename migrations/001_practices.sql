CREATE TABLE IF NOT EXISTS interview_practices (
    id uuid PRIMARY KEY,
    version integer NOT NULL DEFAULT 0,
    data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE interview_practices ENABLE ROW LEVEL SECURITY;
