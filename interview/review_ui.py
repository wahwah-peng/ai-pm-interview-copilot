import re
from urllib.parse import urlsplit
from html import escape


STYLE = """
<style>
.review-group {margin:24px 0 12px;}
.review-layout {--review-width:350px;width:100%;max-width:100%;transition:max-width .22s ease;}
.review-layout:has(.review-choice:not(.review-close):checked) {max-width:calc(100% - var(--review-width));}
.review-grid {margin-bottom:24px;scroll-margin-top:72px;}
.review-grid article,.review-note {background:#fff;border:1px solid #e6e9ed;border-radius:8px;padding:20px;}
.review-grid article {min-width:0;}
.review-grid h3 {margin:4px 0 16px;}
.review-grid h4 {font-size:15px;margin:16px 0 4px;}
.review-grid p,.review-answer,.review-note blockquote {white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65;}
.review-answer {border-left:2px solid #d9dee4;padding-left:12px;}
.review-note {padding:14px;}
.review-note blockquote {margin:8px 0;color:#59626e;}
.review-note p {margin:6px 0;}
.review-side {position:fixed;z-index:20;inset:60px 0 0 auto;width:var(--review-width);max-width:78vw;background:#fff;border-left:1px solid #e6e9ed;transform:translateX(100%);visibility:hidden;transition:transform .22s ease,visibility .22s;display:flex;flex-direction:column;}
.review-layout:has(.review-choice:not(.review-close):checked) .review-side {transform:translateX(0);visibility:visible;}
.review-side-head {display:flex;justify-content:space-between;align-items:center;padding:14px 18px;border-bottom:1px solid #e6e9ed;}
.review-side-content {overflow:auto;padding:12px 16px;}
.review-choice {position:absolute;width:1px;height:1px;clip-path:inset(50%);overflow:hidden;}
label.review-trigger {cursor:pointer;background:transparent;}
label.review-trigger-close {display:none;}
label.review-trigger u {text-decoration:underline solid var(--review-underline,#3d6fa8)!important;text-decoration-thickness:2px!important;text-underline-offset:4px;}
.review-trigger.review-gap {--review-underline:#874b16;}
.review-trigger.review-strength {--review-underline:#2c6749;}
.review-trigger:hover u {text-decoration-thickness:3px!important;}
.review-dismiss {cursor:pointer;color:#3d6fa8;padding:2px 8px;border:1px solid #e6e9ed;border-radius:6px;}
.review-note {display:none;}
.review-tag.review-gap {color:#874b16;}
.review-tag.review-strength {color:#2c6749;}
.review-knowledge {margin-top:16px;border-top:1px solid #e6e9ed;padding-top:12px;}
.review-knowledge summary {color:#244e7d;font-weight:600;cursor:pointer;}
.review-reference {background:#f0f5fa;border-radius:6px;padding:8px 12px;}
@media(max-width:950px) {.review-layout {--review-width:280px;}}
@media(max-width:680px) {.review-layout:has(.review-choice:not(.review-close):checked) {max-width:100%;}}
@media(prefers-reduced-motion:reduce) {.review-layout,.review-side {transition:none;}}
</style>
"""


def annotations_for(answer, items):
    cursor = 0
    for item in items:
        offset = item["offset"]
        quote = item["quote"]
        if offset >= cursor and answer[offset:offset + len(quote)] == quote:
            yield item
            cursor = offset + len(quote)


def emphasized(text, fallback=False):
    parts = re.split(r"(\*\*[^*\n]+\*\*)", text)
    if len(parts) == 1 and fallback:
        match = re.match(r"[^，。！？；、\n]{1,24}", text)
        if match:
            end = match.end()
            return f"<strong>{escape(text[:end])}</strong>{escape(text[end:])}"
    return "".join(
        f"<strong>{escape(part[2:-2])}</strong>" if index % 2 else escape(part)
        for index, part in enumerate(parts)
    )


def note(item, number):
    fields = (
        ("推测的考察点", item.get("intent")),
        ("优点", item.get("strength")),
        ("缺点", item.get("weakness")),
        ("改进建议", item.get("fix")),
        ("局部参考答案", item.get("reference")),
    )
    if "analysis" in item:
        fields = (("具体评价", item["analysis"]), ("改进建议", item.get("fix")))
    details = "".join(
        f"<section><h4>{label}</h4><p>{emphasized(value, fallback=label != '局部参考答案')}</p></section>"
        for label, value in fields if value
    )
    return f'<strong>{number} · {escape(item["kind"])}</strong><blockquote>{escape(item["quote"])}</blockquote>{details}'


def knowledge_section(focus, points):
    if not points:
        return ""
    bullets = "".join(f"<li>{emphasized(point)}</li>" for point in points)
    sources = {}
    for card in focus.get("knowledge", []):
        for source in card["sources"]:
            url = source["url"]
            parsed = urlsplit(url)
            if parsed.scheme == "https" and parsed.hostname:
                sources[url] = source["title"]
    links = "".join(
        f'<li><a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
        f'{escape(title)}</a></li>' for url, title in sources.items()
    )
    source_html = f"<h4>参考框架</h4><ul>{links}</ul>" if links else ""
    return (
        '<details class="review-knowledge"><summary>本题可复用要点</summary>'
        f'<p><strong>考察能力</strong> {escape(focus["title"])}</p><ul>{bullets}</ul>'
        f'{source_html}</details>'
    )


def review_html(data):
    result = data["review"]
    answers = {turn["id"]: turn for turn in data["turns"] if turn["answer"]}
    anchors = {turn_id: f"review-question-{i}" for i, turn_id in enumerate(answers, 1)}
    output, sidebar, rules = [], [], []
    group = "review-selected-note"
    close_id = "review-close-note"
    close = f'<label class="review-dismiss" for="{close_id}">关闭</label>'
    previous_focus = None
    for item in result["items"]:
        turn = answers[item["turn_id"]]
        anchor = anchors[turn["id"]]
        focus_index = turn["focus"]
        focus = data["focuses"][focus_index]
        if previous_focus != focus_index:
            output.append(
                f'<h3 class="review-group">考察点 {focus_index + 1} · {escape(focus["title"])}</h3>'
            )
            previous_focus = focus_index

        answer = turn["answer"]
        body = []
        cursor = 0
        for number, annotation in enumerate(annotations_for(answer, item.get("annotations", [])), 1):
            offset = annotation["offset"]
            quote = annotation["quote"]
            quote_anchor = f"{anchor}-quote-{number}"
            color = {"优点": "review-strength", "缺口": "review-gap"}.get(annotation["kind"], "")
            body.append(escape(answer[cursor:offset]))
            marked = f'<u>{escape(quote)}</u><sup> {number}</sup>'
            body.append(
                f'<input class="review-choice" type="radio" name="{group}" id="{quote_anchor}">'
                f'<label class="review-trigger {color}" for="{quote_anchor}">{marked}</label>'
                f'<label class="review-trigger review-trigger-close {color}" for="{close_id}" '
                f'title="收起这条旁批">{marked}</label>'
            )
            details = note(annotation, number)
            sidebar.append(f'<div class="review-note" id="{quote_anchor}-panel">{details}</div>')
            rules.append(
                f'#{quote_anchor}:checked + label {{display:none;}}'
                f'#{quote_anchor}:checked + label + .review-trigger-close {{display:inline;}}'
                f'#{quote_anchor}:checked + label + .review-trigger-close u {{text-decoration-thickness:3px!important;}}'
                f'#{quote_anchor}:focus-visible + label, #{quote_anchor}:focus-visible + label + .review-trigger-close {{outline:2px solid #3d6fa8;}}'
                f'.review-layout:has(#{quote_anchor}:checked) #{quote_anchor}-panel {{display:block;}}'
            )
            cursor = offset + len(quote)
        body.append(escape(answer[cursor:]))

        intent = item.get("intent")
        intent_html = f'<h4>考察意图</h4><p>{emphasized(intent)}</p>' if intent else ""
        related = anchors.get(item.get("related_turn_id"))
        related_html = f'<p><a href="#{related}">查看补充信息的追问</a></p>' if related else ""
        reference = item.get("reference")
        reference_html = (
            f'<h4>完整参考回答</h4><p class="review-reference">{emphasized(reference)}</p>' if reference else ""
        )
        kind = "追问" if turn["depth"] else "主问题"
        output.append(f"""
<section class="review-grid" id="{anchor}">
  <article>
    <small>{kind}</small><h3>{escape(turn["question"])}</h3>{intent_html}
    <h4>回答原文</h4><div class="review-answer">{''.join(body)}</div>
    <h4>整体评价</h4><p>{emphasized(item["observation"], fallback=True)}</p>{related_html}
    <h4>改进方向</h4><p>{emphasized(item["suggestion"], fallback=True)}</p>
    {reference_html}
    {knowledge_section(focus, item.get("answer_points", []))}
  </article>
</section>""")
    if not sidebar:
        return STYLE + "".join(output)
    rules.append(
        f'.review-layout:has(#{close_id}:focus-visible) .review-side {{outline:2px solid #3d6fa8;}}'
    )
    return (
        STYLE + "<style>" + "".join(rules) + "</style>"
        '<div class="review-layout"><div>'
        f'<input class="review-choice review-close" type="radio" name="{group}" id="{close_id}" '
        'aria-label="收起旁批" checked>' + "".join(output) + '</div>'
        '<aside class="review-side" aria-label="侧边旁批">'
        f'<div class="review-side-head"><strong>旁批详情</strong>{close}</div>'
        '<div class="review-side-content">' + "".join(sidebar) + '</div></aside></div>'
    )
