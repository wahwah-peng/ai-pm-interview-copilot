BEGIN;

CREATE TABLE IF NOT EXISTS public.interview_bank_questions (
    question_id text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    published boolean NOT NULL DEFAULT false,
    stem text NOT NULL,
    source_label text NOT NULL,
    assessment_points text[] NOT NULL CHECK (cardinality(assessment_points) > 0),
    approach text NOT NULL,
    sample_answer text NOT NULL,
    PRIMARY KEY (question_id, version)
);

CREATE TABLE IF NOT EXISTS public.interview_bank_question_abilities (
    question_id text NOT NULL,
    question_version integer NOT NULL,
    card_id text NOT NULL,
    card_version integer NOT NULL,
    position smallint NOT NULL CHECK (position > 0),
    display_name text NOT NULL,
    PRIMARY KEY (question_id, question_version, position),
    UNIQUE (question_id, question_version, card_id),
    FOREIGN KEY (question_id, question_version)
        REFERENCES public.interview_bank_questions (question_id, version),
    FOREIGN KEY (card_id, card_version)
        REFERENCES public.interview_ability_cards (card_id, version)
);

CREATE INDEX IF NOT EXISTS interview_bank_by_ability
    ON public.interview_bank_question_abilities (card_id, question_id, question_version);

ALTER TABLE public.interview_bank_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interview_bank_question_abilities ENABLE ROW LEVEL SECURITY;

INSERT INTO public.interview_bank_questions
    (question_id, version, published, stem, source_label, assessment_points, approach, sample_answer)
VALUES
    ('V3-Q01', 1, true,
     '假设新版整体表现更好，但偶尔作出设备无法兑现的承诺，你会依据什么决定是否放行？',
     '脱敏模拟面试题',
     ARRAY['说明错误承诺的用户后果和拦截条件。', '给出复测依据及可验证的灰度边界。'],
     '判断影响 → 定拦截条件 → 说明复测和灰度边界。',
     '我会先看错误承诺会不会让用户以为操作已经完成。比如照片没保存却提示成功，用户可能就不会重拍。计划放行的范围内只要还会出现这类错误，我就先拦截。修复后，我会主动构造设备超时、保存失败和状态未知的场景，核对回复与实际结果。只有经过验证的场景才进入灰度；再次出现越界或错误承诺就暂停并回退。'),
    ('V3-Q02', 1, true,
     '拍照修复后常规用例都通过，但仍有一次提示成功却未保存，你会通过验收吗？',
     '脱敏模拟面试题',
     ARRAY['用同一请求的独立证据确认照片是否保存。', '说明单次关键失败是否触发拦截，以及为什么。'],
     '给出验收结论 → 说明硬门槛 → 补充下一轮复测。',
     '我会继续拦截。用同一次请求的设备记录和照片产物确认结果。如果助手提示成功但照片确实没有保存，核心问题就仍然存在。修复后，我会同时验证成功时确实有可打开的新照片，以及保存失败或结果未知时助手不会声称成功。'),
    ('V3-Q03', 1, true,
     '设备日志显示拍照成功，但照片或界面状态不一致，你如何设计最小对照测试？',
     '脱敏模拟面试题',
     ARRAY['控制设备、版本与操作步骤，使用独立证据核实真实产物。', '以同一请求串联设备执行、状态回传与界面结果。'],
     '固定条件 → 核对照片、回传、界面 → 按差异选择排查路径。',
     '我会固定设备、版本和拍照指令，对照一次正常请求和一次异常请求。每次按请求 ID 核对设备是否生成可打开的新照片、回传了什么、界面显示什么。没生成照片就查执行和保存；照片存在但回传错误就查回传；回传正确但界面没更新就查界面处理。')
ON CONFLICT (question_id, version) DO NOTHING;

INSERT INTO public.interview_bank_question_abilities
    (question_id, question_version, card_id, card_version, position, display_name)
VALUES
    ('V3-Q01', 1, 'K08', 1, 1, '风险取舍'),
    ('V3-Q01', 1, 'K15', 1, 2, '验收判断'),
    ('V3-Q02', 1, 'K15', 1, 1, '验收判断'),
    ('V3-Q02', 1, 'K08', 1, 2, '风险取舍'),
    ('V3-Q03', 1, 'K14', 1, 1, '问题定位'),
    ('V3-Q03', 1, 'K15', 1, 2, '验收判断')
ON CONFLICT (question_id, question_version, position) DO NOTHING;

COMMIT;
