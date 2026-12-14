# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""What's planned, on the screen: a card drawn as SVG and shown on the
system image page, as the exercise coach shows its pictures – the same on
every OVOS screen."""
import base64
from xml.sax.saxutils import escape

COLOR = "#355C7D"      # the skill's tile colour
W, H = 800, 480
FONT = 'font-family="system-ui,sans-serif"'


def _clip(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _icon(x, y, s):
    """The skill's clock, small."""
    k = s / 512
    return (f'<g transform="translate({x},{y}) scale({k:.4f})" fill="none" stroke="#fff" '
            f'stroke-width="26" stroke-linecap="round" stroke-linejoin="round">'
            f'<circle cx="220" cy="292" r="148"/><path d="M220 210 V292 L280 330"/></g>'
            f'<path transform="translate({x},{y}) scale({k:.4f})" d="M376 36 L300 188 H362 L326 300 '
            f'L456 140 H392 L436 36 Z" fill="#fff"/>')


def plans_svg(rows, title, empty):
    """rows: [(clock, when, what)], soonest first."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">',
           f'<rect width="{W}" height="{H}" fill="#101820"/>',
           f'<rect x="0" y="0" width="{W}" height="92" fill="{COLOR}"/>',
           _icon(28, 14, 64),
           f'<text x="108" y="60" fill="#fff" font-size="36" font-weight="600" {FONT}>{escape(title)}</text>']
    if not rows:
        out.append(f'<text x="{W // 2}" y="280" fill="#9aa7b4" font-size="32" text-anchor="middle" '
                   f'{FONT}>{escape(empty)}</text>')
    for i, (clock, when, what) in enumerate(rows[:5]):
        y = 112 + i * 72
        out.append(f'<rect x="20" y="{y}" width="{W - 40}" height="62" rx="14" fill="#1c2a36"/>')
        out.append(f'<text x="44" y="{y + 42}" fill="#fff" font-size="30" font-weight="700" '
                   f'{FONT}>{escape(clock)}</text>')
        out.append(f'<text x="160" y="{y + 28}" fill="#fff" font-size="24" {FONT}>{escape(_clip(what, 44))}</text>')
        out.append(f'<text x="160" y="{y + 52}" fill="#9aa7b4" font-size="19" {FONT}>{escape(_clip(when, 56))}</text>')
    if len(rows) > 5:
        out.append(f'<text x="{W - 32}" y="{H - 14}" fill="#9aa7b4" font-size="20" text-anchor="end" '
                   f'{FONT}>+{len(rows) - 5}</text>')
    out.append("</svg>")
    return "".join(out)


def done_svg(what, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'
            f'<rect width="{W}" height="{H}" fill="{COLOR}"/>'
            f'{_icon(W // 2 - 90, 70, 180)}'
            f'<text x="{W // 2}" y="320" fill="#fff" font-size="30" text-anchor="middle" {FONT}>{escape(title)}</text>'
            f'<text x="{W // 2}" y="372" fill="#fff" font-size="38" font-weight="600" text-anchor="middle" '
            f'{FONT}>{escape(_clip(what, 34))}</text></svg>')


def _show(skill, svg, title):
    skill.gui["image"] = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
    skill.gui["title"] = title
    skill.gui["caption"] = ""
    skill.gui["fill"] = "PreserveAspectFit"
    skill.gui["background_color"] = "#101820"
    skill.gui.show_page("SYSTEM_ImageFrame", override_idle=20)


def show_plans(skill, upcoming, lang):
    rows = [(when.strftime("%H:%M"), skill._when_text(plan, lang=lang, speech=False), skill._what(plan))
            if when is not None else ("⚡", skill._rule_text(plan, lang), skill._what(plan))
            for when, plan in upcoming]
    title = skill._line("screen_title", lang)
    _show(skill, plans_svg(rows, title, skill._line("screen_empty", lang)), title)


def show_done(skill, what):
    title = skill._line("screen_done")
    _show(skill, done_svg(what, title), title)
