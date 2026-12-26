CREATE TABLE IF NOT EXISTS public.interview_ability_cards (
    card_id text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    usage_status text NOT NULL,
    search_terms text[] NOT NULL,
    data jsonb NOT NULL,
    PRIMARY KEY (card_id, version)
);

ALTER TABLE public.interview_ability_cards ENABLE ROW LEVEL SECURITY;

CREATE INDEX IF NOT EXISTS interview_ability_cards_search_idx
    ON public.interview_ability_cards USING gin (search_terms)
    WHERE usage_status = 'ingest';
