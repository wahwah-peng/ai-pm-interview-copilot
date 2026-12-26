from html import escape


STYLE = """
<style>
.review-group {margin:24px 0 12px;}
.review-grid {display:grid;grid-template-columns:minmax(0,2.15fr) minmax(0,1fr);gap:24px;margin-bottom:24px;}
.review-grid article,.review-note {background:#fff;border:1px solid #e6e9ed;border-radius:8px;padding:20px;}
.review-grid article {min-width:0;}
.review-grid h3 {margin:4px 0 16px;}
.review-grid h4 {font-size:15px;margin:16px 0 4px;}
.review-grid p,.review-answer,.review-note blockquote {white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65;}
.review-answer {border-left:2px solid #d9dee4;padding-left:12px;}
.review-note {margin-bottom:10px;padding:14px;}
.review-note blockquote {margin:8px 0;color:#59626e;}
.review-note p {margin:6px 0;}
.review-grid mark {background:#f0f5fa;color:inherit;scroll-margin-top:72px;}
.review-grid mark:target {background:#cbe2fb;outline:2px solid #3d6fa8;}
.review-note:target {border-color:#3d6fa8;scroll-margin-top:72px;}
.review-inline {display:none;}
.review-gap {color:#874b16;}
.review-strength {color:#2c6749;}
@media(max-width:1100px) {
  .review-grid {display:block;}
  .review-side {display:none;}
  .review-inline {display:block;white-space:normal;margin:8px 0;}
}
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


def note(item, number, anchor):
    kind = item["kind"]
    color = {"优点": "review-strength", "缺口": "review-gap"}.get(kind, "")
    fix = f'<p><strong>局部改法</strong> {escape(item["fix"])}</p>' if item["fix"] else ""
    return (
        f'<a class="{color}" href="#{anchor}"><strong>{number} {escape(kind)}</strong></a>'
        f'<blockquote>{escape(item["quote"])}</blockquote><p>{escape(item["analysis"])}</p>{fix}'
    )


def review_html(data):
    result = data["review"]
    answers = {turn["id"]: turn for turn in data["turns"] if turn["answer"]}
    anchors = {turn_id: f"review-question-{i}" for i, turn_id in enumerate(answers, 1)}
    output = [STYLE]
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
        body, sidebar = [], []
        cursor = 0
        for number, annotation in enumerate(annotations_for(answer, item.get("annotations", [])), 1):
            offset = annotation["offset"]
            quote = annotation["quote"]
            quote_anchor = f"{anchor}-quote-{number}"
            body.append(escape(answer[cursor:offset]))
            body.append(f'<mark id="{quote_anchor}">{escape(quote)}</mark><sup> {number}</sup>')
            details = note(annotation, number, quote_anchor)
            body.append(f'<div class="review-note review-inline">{details}</div>')
            sidebar.append(f'<div class="review-note">{details}</div>')
            cursor = offset + len(quote)
        body.append(escape(answer[cursor:]))

        intent = item.get("intent")
        intent_html = f'<h4>考察意图</h4><p>{escape(intent)}</p>' if intent else ""
        related = anchors.get(item.get("related_turn_id"))
        related_html = f'<p><a href="#{related}">查看补充信息的追问</a></p>' if related else ""
        sidebar_html = f'<aside class="review-side" aria-label="侧边旁批">{"".join(sidebar)}</aside>'
        reference = item.get("reference")
        reference_html = (
            f"<details><summary>参考答法</summary><p>{escape(reference)}</p></details>" if reference else ""
        )
        kind = "追问" if turn["depth"] else "主问题"
        output.append(f"""
<section class="review-grid" id="{anchor}">
  <article>
    <small>{kind}</small><h3>{escape(turn["question"])}</h3>{intent_html}
    <h4>回答原文</h4><div class="review-answer">{''.join(body)}</div>
    <h4>整体评价</h4><p>{escape(item["observation"])}</p>{related_html}
    <h4>改进方向</h4><p>{escape(item["suggestion"])}</p>
    {reference_html}
  </article>
  {sidebar_html}
</section>""")
    return "".join(output)
