BEGIN;
ALTER TABLE public.interview_practices
    ADD COLUMN IF NOT EXISTS owner_id uuid REFERENCES auth.users(id);
CREATE INDEX IF NOT EXISTS interview_practices_owner_time
    ON public.interview_practices(owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS public.interview_mistakes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id uuid NOT NULL REFERENCES auth.users(id),
    practice_id uuid NOT NULL REFERENCES public.interview_practices(id),
    turn_id text NOT NULL,
    data jsonb NOT NULL,
    version integer NOT NULL DEFAULT 0,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done')),
    removed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(owner_id, practice_id, turn_id)
);
ALTER TABLE public.interview_mistakes ENABLE ROW LEVEL SECURITY;
CREATE INDEX IF NOT EXISTS interview_mistakes_owner_time
    ON public.interview_mistakes(owner_id, updated_at DESC);

DROP POLICY IF EXISTS interview_practices_owner ON public.interview_practices;
CREATE POLICY interview_practices_owner ON public.interview_practices
    FOR ALL TO authenticated USING (owner_id = auth.uid()) WITH CHECK (owner_id = auth.uid());
DROP POLICY IF EXISTS interview_mistakes_owner ON public.interview_mistakes;
CREATE POLICY interview_mistakes_owner ON public.interview_mistakes
    FOR ALL TO authenticated
    USING (owner_id = auth.uid())
    WITH CHECK (owner_id = auth.uid() AND EXISTS (
        SELECT 1 FROM public.interview_practices AS p
        WHERE p.id = practice_id AND p.owner_id = auth.uid()
    ));

GRANT USAGE ON SCHEMA public TO authenticated;
GRANT SELECT, INSERT, UPDATE ON public.interview_practices, public.interview_mistakes TO authenticated;

-- Common published knowledge is readable by authenticated users. Personal tables use owner policies.
DROP POLICY IF EXISTS interview_cards_read ON public.interview_ability_cards;
CREATE POLICY interview_cards_read ON public.interview_ability_cards FOR SELECT TO authenticated
    USING (usage_status = 'ingest');
DROP POLICY IF EXISTS interview_bank_read ON public.interview_bank_questions;
CREATE POLICY interview_bank_read ON public.interview_bank_questions FOR SELECT TO authenticated
    USING (published);
DROP POLICY IF EXISTS interview_bank_mapping_read ON public.interview_bank_question_abilities;
CREATE POLICY interview_bank_mapping_read ON public.interview_bank_question_abilities FOR SELECT TO authenticated
    USING (EXISTS (SELECT 1 FROM public.interview_bank_questions q
        WHERE q.question_id = interview_bank_question_abilities.question_id
          AND q.version = question_version AND q.published));
GRANT SELECT ON public.interview_ability_cards, public.interview_bank_questions,
    public.interview_bank_question_abilities TO authenticated;
COMMIT;
