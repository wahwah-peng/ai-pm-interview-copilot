BEGIN;

ALTER TABLE public.interview_bank_questions
    ADD COLUMN IF NOT EXISTS source_url text,
    ADD COLUMN IF NOT EXISTS source_ref text,
    ADD COLUMN IF NOT EXISTS source_records jsonb NOT NULL DEFAULT '[]',
    ADD COLUMN IF NOT EXISTS variant_stems text[] NOT NULL DEFAULT '{}';

COMMIT;
