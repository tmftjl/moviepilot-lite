# -*- coding: utf-8 -*-
"""
重命名模板渲染 —— 支持 MoviePilot 重命名模板所用的 Jinja2 语法子集：
    {{ var }}                     变量替换
    {% if var %}...{% endif %}    条件块（支持嵌套与 {% if not var %}）
原版模板示例（已照搬进 config.yaml）：
    {{title}}{% if year %} ({{year}}){% endif %}/Season {{season}}/
        {{title}} - {{season_episode}}{% if part %}-{{part}}{% endif %}
        {% if episode %} - 第 {{episode}} 集{% endif %}{{fileExt}}
"""
import re

_VAR_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_IF_RE = re.compile(
    r"\{%\s*if\s+(not\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*%\}"
    r"((?:(?!\{%\s*if\s).)*?)"
    r"\{%\s*endif\s*%\}",
    re.S,
)


class TemplateError(ValueError):
    pass


def render_template(template, context):
    """渲染 MoviePilot 风格的重命名模板。"""
    text = template or ""
    # 由内向外反复展开 if 块（每次只匹配不含嵌套 if 的最内层块）
    while True:
        def _repl(m):
            neg = bool(m.group(1))
            name = m.group(2)
            body = m.group(3)
            truth = bool(context.get(name))
            if neg:
                truth = not truth
            return body if truth else ""

        new_text = _IF_RE.sub(_repl, text)
        if new_text == text:
            break
        text = new_text
    if "{%" in text or "%}" in text:
        raise TemplateError("模板中存在不支持的标签: %r" % template)

    def _var(m):
        v = context.get(m.group(1))
        return "" if v is None else str(v)

    return _VAR_RE.sub(_var, text)
