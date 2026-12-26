-- Run in Supabase SQL Editor as administrator AFTER creating the test Auth user.
-- Replace the email literal below with the exact test account email.
BEGIN;
DO $$
DECLARE
    target_user uuid;
    affected integer;
BEGIN
    SELECT id INTO target_user FROM auth.users
    WHERE lower(email) = lower('REPLACE_WITH_TEST_ACCOUNT_EMAIL');
    IF target_user IS NULL THEN
        RAISE EXCEPTION 'Test account not found. Replace the email and create Auth user first.';
    END IF;

    UPDATE public.interview_practices
    SET owner_id = target_user,
        data = jsonb_set(data, '{record_source}', '"test_legacy"'::jsonb)
    WHERE owner_id IS NULL;
    GET DIAGNOSTICS affected = ROW_COUNT;
    RAISE NOTICE 'Bound % legacy practice records', affected;
END $$;
COMMIT;
