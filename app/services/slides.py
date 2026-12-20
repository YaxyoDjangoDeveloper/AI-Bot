import random
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from app.config import settings

FONT_NAME = "Segoe UI"
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


@dataclass(frozen=True)
class SlideTheme:
    key: str
    label: str
    cover_bg: RGBColor
    cover_text: RGBColor
    cover_sub: RGBColor
    slide_bg: RGBColor
    header_bg: RGBColor
    header_text: RGBColor
    card_bg: RGBColor
    card_border: RGBColor
    accent: RGBColor
    accent_alt: RGBColor
    text_main: RGBColor
    text_muted: RGBColor


THEMES: dict[str, SlideTheme] = {
    "navy": SlideTheme(
        key="navy",
        label="Executive Navy",
        cover_bg=RGBColor(0x0F, 0x17, 0x2A),
        cover_text=WHITE,
        cover_sub=RGBColor(0xCB, 0xD5, 0xE1),
        slide_bg=RGBColor(0xF1, 0xF5, 0xF9),
        header_bg=RGBColor(0x0F, 0x17, 0x2A),
        header_text=WHITE,
        card_bg=WHITE,
        card_border=RGBColor(0xCB, 0xD5, 0xE1),
        accent=RGBColor(0x25, 0x63, 0xEB),
        accent_alt=RGBColor(0xF5, 0x9E, 0x0B),
        text_main=RGBColor(0x1E, 0x29, 0x3B),
        text_muted=RGBColor(0x64, 0x74, 0x8B),
    ),
    "emerald": SlideTheme(
        key="emerald",
        label="Emerald Tech",
        cover_bg=RGBColor(0x06, 0x2C, 0x24),
        cover_text=WHITE,
        cover_sub=RGBColor(0xA7, 0xF3, 0xD0),
        slide_bg=RGBColor(0xF0, 0xFD, 0xF4),
        header_bg=RGBColor(0x06, 0x4E, 0x3B),
        header_text=WHITE,
        card_bg=WHITE,
        card_border=RGBColor(0xBB, 0xF7, 0xD0),
        accent=RGBColor(0x10, 0xB9, 0x81),
        accent_alt=RGBColor(0x0D, 0x94, 0x88),
        text_main=RGBColor(0x0F, 0x29, 0x22),
        text_muted=RGBColor(0x47, 0x6B, 0x5E),
    ),
    "royal": SlideTheme(
        key="royal",
        label="Royal Purple",
        cover_bg=RGBColor(0x1E, 0x10, 0x3C),
        cover_text=WHITE,
        cover_sub=RGBColor(0xDD, 0xD6, 0xFE),
        slide_bg=RGBColor(0xF5, 0xF3, 0xFF),
        header_bg=RGBColor(0x2E, 0x10, 0x65),
        header_text=WHITE,
        card_bg=WHITE,
        card_border=RGBColor(0xDD, 0xD6, 0xFE),
        accent=RGBColor(0x7C, 0x3A, 0xED),
        accent_alt=RGBColor(0xEC, 0x48, 0x99),
        text_main=RGBColor(0x1F, 0x16, 0x38),
        text_muted=RGBColor(0x6B, 0x5B, 0x8E),
    ),
    "sunset": SlideTheme(
        key="sunset",
        label="Warm Sunset",
        cover_bg=RGBColor(0x27, 0x12, 0x18),
        cover_text=WHITE,
        cover_sub=RGBColor(0xFE, 0xD7, 0xAA),
        slide_bg=RGBColor(0xFF, 0xF7, 0xED),
        header_bg=RGBColor(0x43, 0x14, 0x07),
        header_text=WHITE,
        card_bg=WHITE,
        card_border=RGBColor(0xFE, 0xD7, 0xAA),
        accent=RGBColor(0xEA, 0x58, 0x0C),
        accent_alt=RGBColor(0xE1, 0x1D, 0x48),
        text_main=RGBColor(0x29, 0x18, 0x14),
        text_muted=RGBColor(0x7C, 0x58, 0x4C),
    ),
    "minimal": SlideTheme(
        key="minimal",
        label="Minimalist Light",
        cover_bg=RGBColor(0x18, 0x18, 0x1B),
        cover_text=WHITE,
        cover_sub=RGBColor(0xD4, 0xD4, 0xD8),
        slide_bg=RGBColor(0xFA, 0xFA, 0xFA),
        header_bg=WHITE,
        header_text=RGBColor(0x18, 0x18, 0x1B),
        card_bg=WHITE,
        card_border=RGBColor(0xE4, 0xE4, 0xE7),
        accent=RGBColor(0x18, 0x18, 0x1B),
        accent_alt=RGBColor(0x3B, 0x82, 0xF6),
        text_main=RGBColor(0x27, 0x27, 0x2A),
        text_muted=RGBColor(0x71, 0x71, 0x7A),
    ),
}

_FALLBACK_LAYOUTS = ["cards", "two_column", "steps", "highlight", "bullets"]


def get_theme(style_key: str | None) -> SlideTheme:
    if not style_key or style_key == "auto" or style_key not in THEMES:
        return random.choice(list(THEMES.values()))
    return THEMES[style_key]


def _set_slide_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(
    slide,
    shape_type,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor,
    border_color: RGBColor | None = None,
):
    shape = slide.shapes.add_shape(
        shape_type,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shape.line.color.rgb = border_color
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    return shape


def _add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    theme: SlideTheme,
    accent_top: bool = False,
    accent_color: RGBColor | None = None,
):
    card = _add_rect(
        slide,
        MSO_SHAPE.ROUNDED_RECTANGLE,
        left,
        top,
        width,
        height,
        fill_color=theme.card_bg,
        border_color=theme.card_border,
    )
    card.adjustments[0] = 0.04
    if accent_top:
        _add_rect(
            slide,
            MSO_SHAPE.RECTANGLE,
            left + 0.12,
            top,
            width - 0.24,
            0.08,
            fill_color=accent_color or theme.accent,
        )
    return card


def _add_header_and_footer(
    slide,
    title: str,
    idx: int,
    total: int,
    theme: SlideTheme,
) -> None:
    _set_slide_bg(slide, theme.slide_bg)

    _add_rect(slide, MSO_SHAPE.RECTANGLE, 0, 0, 13.333, 1.2, fill_color=theme.header_bg)
    _add_rect(slide, MSO_SHAPE.RECTANGLE, 0, 1.2, 13.333, 0.05, fill_color=theme.accent)

    badge = _add_rect(
        slide,
        MSO_SHAPE.ROUNDED_RECTANGLE,
        11.65,
        0.34,
        1.05,
        0.5,
        fill_color=theme.accent,
    )
    badge.adjustments[0] = 0.3
    btf = badge.text_frame
    btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]
    bp.alignment = PP_ALIGN.CENTER
    bp.text = f"{idx}/{total}"
    bp.font.name = FONT_NAME
    bp.font.size = Pt(14)
    bp.font.bold = True
    bp.font.color.rgb = WHITE

    h_box = slide.shapes.add_textbox(Inches(0.75), Inches(0.22), Inches(10.6), Inches(0.75))
    h_tf = h_box.text_frame
    h_tf.word_wrap = True
    h_tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    hp = h_tf.paragraphs[0]
    hp.text = title
    hp.font.name = FONT_NAME
    hp.font.size = Pt(26)
    hp.font.bold = True
    hp.font.color.rgb = theme.header_text

    f_box = slide.shapes.add_textbox(Inches(0.75), Inches(7.0), Inches(11.8), Inches(0.35))
    f_tf = f_box.text_frame
    fp = f_tf.paragraphs[0]
    fp.alignment = PP_ALIGN.RIGHT
    fp.text = f"{theme.label}  •  {idx} / {total}"
    fp.font.name = FONT_NAME
    fp.font.size = Pt(11)
    fp.font.color.rgb = theme.text_muted


def _split_card_text(raw: str) -> tuple[str, str]:
    text = str(raw).strip()
    for sep in (":", "—", "-"):
        if sep in text:
            head, tail = text.split(sep, 1)
            if 2 <= len(head.strip()) <= 45 and tail.strip():
                return head.strip(), tail.strip()
    return "", text


def _render_cards_layout(slide, bullets: list[str], theme: SlideTheme) -> None:
    items = [str(b).strip() for b in bullets if str(b).strip()][:4]
    if not items:
        return

    if len(items) <= 3:
        cols = len(items)
        gap = 0.4
        total_w = 11.8
        card_w = (total_w - gap * (cols - 1)) / cols
        start_x = 0.76
        for i, item in enumerate(items):
            x = start_x + i * (card_w + gap)
            color = theme.accent if i % 2 == 0 else theme.accent_alt
            _add_card(slide, x, 1.75, card_w, 4.7, theme, accent_top=True, accent_color=color)
            head, body = _split_card_text(item)
            tb = slide.shapes.add_textbox(Inches(x + 0.28), Inches(2.15), Inches(card_w - 0.56), Inches(4.0))
            tf = tb.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            if head:
                p.text = head
                p.font.name = FONT_NAME
                p.font.size = Pt(20)
                p.font.bold = True
                p.font.color.rgb = color
                p.space_after = Pt(12)
                p2 = tf.add_paragraph()
                p2.text = body
                p2.font.name = FONT_NAME
                p2.font.size = Pt(17)
                p2.font.color.rgb = theme.text_main
            else:
                p.text = body
                p.font.name = FONT_NAME
                p.font.size = Pt(18)
                p.font.color.rgb = theme.text_main
    else:
        card_w = 5.7
        card_h = 2.25
        positions = [
            (0.76, 1.65),
            (6.86, 1.65),
            (0.76, 4.2),
            (6.86, 4.2),
        ]
        for i, (item, (x, y)) in enumerate(zip(items, positions)):
            color = theme.accent if i % 2 == 0 else theme.accent_alt
            _add_card(slide, x, y, card_w, card_h, theme, accent_top=True, accent_color=color)
            head, body = _split_card_text(item)
            tb = slide.shapes.add_textbox(Inches(x + 0.28), Inches(y + 0.25), Inches(card_w - 0.56), Inches(1.8))
            tf = tb.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            if head:
                p.text = head
                p.font.name = FONT_NAME
                p.font.size = Pt(18)
                p.font.bold = True
                p.font.color.rgb = color
                p.space_after = Pt(6)
                p2 = tf.add_paragraph()
                p2.text = body
                p2.font.name = FONT_NAME
                p2.font.size = Pt(15)
                p2.font.color.rgb = theme.text_main
            else:
                p.text = body
                p.font.name = FONT_NAME
                p.font.size = Pt(16)
                p.font.color.rgb = theme.text_main


def _render_two_column_layout(slide, bullets: list[str], theme: SlideTheme) -> None:
    items = [str(b).strip() for b in bullets if str(b).strip()]
    mid = max(1, (len(items) + 1) // 2)
    left_items = items[:mid]
    right_items = items[mid:]

    panels = [
        (0.76, left_items, theme.accent),
        (6.86, right_items, theme.accent_alt),
    ]
    for x, col_items, color in panels:
        _add_card(slide, x, 1.68, 5.7, 4.9, theme, accent_top=True, accent_color=color)
        tb = slide.shapes.add_textbox(Inches(x + 0.35), Inches(2.05), Inches(5.0), Inches(4.2))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, item in enumerate(col_items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = f"▸  {item}"
            p.font.name = FONT_NAME
            p.font.size = Pt(18)
            p.font.color.rgb = theme.text_main
            p.space_after = Pt(16)


def _render_steps_layout(slide, bullets: list[str], theme: SlideTheme) -> None:
    items = [str(b).strip() for b in bullets if str(b).strip()][:4]
    if not items:
        return
    count = len(items)
    start_y = 1.62
    row_h = min(1.15, 4.8 / count)
    gap = 0.18

    for i, item in enumerate(items):
        y = start_y + i * (row_h + gap)
        color = theme.accent if i % 2 == 0 else theme.accent_alt
        _add_card(slide, 0.76, y, 11.8, row_h, theme)

        badge = _add_rect(
            slide,
            MSO_SHAPE.ROUNDED_RECTANGLE,
            0.96,
            y + (row_h - 0.65) / 2,
            0.85,
            0.65,
            fill_color=color,
        )
        badge.adjustments[0] = 0.25
        btf = badge.text_frame
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        bp = btf.paragraphs[0]
        bp.alignment = PP_ALIGN.CENTER
        bp.text = f"0{i + 1}"
        bp.font.name = FONT_NAME
        bp.font.size = Pt(20)
        bp.font.bold = True
        bp.font.color.rgb = WHITE

        tb = slide.shapes.add_textbox(
            Inches(2.05),
            Inches(y + 0.1),
            Inches(10.2),
            Inches(row_h - 0.2),
        )
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.text = item
        p.font.name = FONT_NAME
        p.font.size = Pt(18)
        p.font.color.rgb = theme.text_main


def _render_highlight_layout(
    slide,
    highlight_text: str,
    bullets: list[str],
    theme: SlideTheme,
) -> None:
    items = [str(b).strip() for b in bullets if str(b).strip()]
    main_quote = highlight_text.strip() if highlight_text.strip() else (items[0] if items else "")
    rest = items if highlight_text.strip() else items[1:]

    banner = _add_rect(
        slide,
        MSO_SHAPE.ROUNDED_RECTANGLE,
        0.76,
        1.65,
        11.8,
        1.75,
        fill_color=theme.accent,
    )
    banner.adjustments[0] = 0.06
    q_box = slide.shapes.add_textbox(Inches(1.15), Inches(1.8), Inches(11.0), Inches(1.45))
    q_tf = q_box.text_frame
    q_tf.word_wrap = True
    q_tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    qp = q_tf.paragraphs[0]
    qp.text = f"“{main_quote}”"
    qp.font.name = FONT_NAME
    qp.font.size = Pt(22)
    qp.font.bold = True
    qp.font.color.rgb = WHITE

    if rest:
        _add_card(slide, 0.76, 3.65, 11.8, 2.95, theme)
        _add_rect(slide, MSO_SHAPE.RECTANGLE, 0.76, 3.65, 0.12, 2.95, fill_color=theme.accent_alt)
        tb = slide.shapes.add_textbox(Inches(1.15), Inches(3.9), Inches(11.0), Inches(2.5))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, item in enumerate(rest):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = f"•  {item}"
            p.font.name = FONT_NAME
            p.font.size = Pt(18)
            p.font.color.rgb = theme.text_main
            p.space_after = Pt(12)


def _render_bullets_layout(slide, bullets: list[str], theme: SlideTheme) -> None:
    _add_card(slide, 0.76, 1.65, 11.8, 4.95, theme)
    _add_rect(slide, MSO_SHAPE.RECTANGLE, 0.76, 1.65, 0.14, 4.95, fill_color=theme.accent)

    tb = slide.shapes.add_textbox(Inches(1.2), Inches(1.95), Inches(11.0), Inches(4.4))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"•  {str(item).strip()}"
        p.font.name = FONT_NAME
        p.font.size = Pt(20)
        p.font.color.rgb = theme.text_main
        p.space_after = Pt(16)


def build_presentation(
    data: dict[str, Any],
    topic: str,
    style: str = "auto",
) -> Path:
    settings.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    output_path = settings.DOWNLOAD_DIR / f"slide_{uuid.uuid4().hex}.pptx"

    theme = get_theme(style)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    pres_title = str(data.get("title") or topic).strip()
    pres_subtitle = str(data.get("subtitle") or f"Mavzu: {topic}").strip()

    cover = prs.slides.add_slide(blank_layout)
    _set_slide_bg(cover, theme.cover_bg)

    _add_rect(cover, MSO_SHAPE.OVAL, 9.8, -1.2, 4.8, 4.8, fill_color=theme.accent)
    _add_rect(cover, MSO_SHAPE.OVAL, 10.6, 4.8, 3.6, 3.6, fill_color=theme.accent_alt)
    _add_rect(cover, MSO_SHAPE.RECTANGLE, 1.0, 2.0, 1.4, 0.12, fill_color=theme.accent_alt)

    t_box = cover.shapes.add_textbox(Inches(1.0), Inches(2.35), Inches(9.5), Inches(2.5))
    tf = t_box.text_frame
    tf.word_wrap = True
    tp = tf.paragraphs[0]
    tp.text = pres_title
    tp.font.name = FONT_NAME
    tp.font.size = Pt(44)
    tp.font.bold = True
    tp.font.color.rgb = theme.cover_text

    s_box = cover.shapes.add_textbox(Inches(1.0), Inches(5.0), Inches(9.5), Inches(0.9))
    stf = s_box.text_frame
    stf.word_wrap = True
    sp = stf.paragraphs[0]
    sp.text = pres_subtitle
    sp.font.name = FONT_NAME
    sp.font.size = Pt(20)
    sp.font.color.rgb = theme.cover_sub

    slides_data = data.get("slides", [])
    total = len(slides_data)
    for idx, item in enumerate(slides_data, start=1):
        slide = prs.slides.add_slide(blank_layout)
        s_title = str(item.get("title") or f"Slayd {idx}").strip()
        _add_header_and_footer(slide, s_title, idx, total, theme)

        layout_name = str(item.get("layout") or "").strip().lower()
        if layout_name not in _FALLBACK_LAYOUTS:
            layout_name = _FALLBACK_LAYOUTS[(idx - 1) % len(_FALLBACK_LAYOUTS)]

        bullets = [str(b) for b in (item.get("bullets") or [])]
        highlight_text = str(item.get("highlight") or "")

        if layout_name == "cards":
            _render_cards_layout(slide, bullets, theme)
        elif layout_name == "two_column":
            _render_two_column_layout(slide, bullets, theme)
        elif layout_name == "steps":
            _render_steps_layout(slide, bullets, theme)
        elif layout_name == "highlight":
            _render_highlight_layout(slide, highlight_text, bullets, theme)
        else:
            _render_bullets_layout(slide, bullets, theme)

        notes = str(item.get("notes") or "").strip()
        if notes:
            slide.notes_slide.notes_text_frame.text = notes

    closing = prs.slides.add_slide(blank_layout)
    _set_slide_bg(closing, theme.cover_bg)
    _add_rect(closing, MSO_SHAPE.RECTANGLE, 5.9, 2.75, 1.5, 0.1, fill_color=theme.accent_alt)

    c_box = closing.shapes.add_textbox(Inches(1.5), Inches(3.1), Inches(10.333), Inches(1.2))
    ctf = c_box.text_frame
    ctf.word_wrap = True
    cp = ctf.paragraphs[0]
    cp.alignment = PP_ALIGN.CENTER
    cp.text = "E'tiboringiz uchun rahmat!"
    cp.font.name = FONT_NAME
    cp.font.size = Pt(40)
    cp.font.bold = True
    cp.font.color.rgb = theme.cover_text

    cs_box = closing.shapes.add_textbox(Inches(2.0), Inches(4.4), Inches(9.333), Inches(0.8))
    cstf = cs_box.text_frame
    cstf.word_wrap = True
    csp = cstf.paragraphs[0]
    csp.alignment = PP_ALIGN.CENTER
    csp.text = pres_title
    csp.font.name = FONT_NAME
    csp.font.size = Pt(18)
    csp.font.color.rgb = theme.cover_sub

    prs.save(str(output_path))
    return output_path
