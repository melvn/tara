"""Generate a clean, narrative-first x-risk walkthrough deck (8 main slides + 3 Q&A appendix slides).

Output: slides/grader_modeling_xrisk.pptx (Google Slides-compatible 16:9, Arial/Courier fonts).
"""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).parents[1]
FIGS = ROOT / "figures"
SLIDES = ROOT / "slides"
SLIDES.mkdir(exist_ok=True)

NAVY = RGBColor(0x0F, 0x17, 0x2A)
SLATE = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x64, 0x74, 0x8B)
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLUE = RGBColor(0x25, 0x63, 0xEB)
BLUE_BG = RGBColor(0xEF, 0xF6, 0xFF)
RED = RGBColor(0xDC, 0x26, 0x26)
RED_BG = RGBColor(0xFE, 0xF2, 0xF2)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)
PURPLE_BG = RGBColor(0xF5, 0xF3, 0xFF)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
TEAL_BG = RGBColor(0xF0, 0xFD, 0xFA)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_BG = RGBColor(0xFF, 0xFB, 0xEB)

FONT = "Arial"


def new_prs() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def add_header(slide, kicker: str, title: str, slide_num: int, *, appendix: bool = False) -> None:
    set_bg(slide, WHITE)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = MUTED if appendix else NAVY
    bar.line.fill.background()

    tb_k = slide.shapes.add_textbox(Inches(0.70), Inches(0.30), Inches(10.5), Inches(0.32))
    p = tb_k.text_frame.paragraphs[0]
    p.text = kicker.upper()
    p.font.name = FONT
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = MUTED if appendix else BLUE

    tb_t = slide.shapes.add_textbox(Inches(0.70), Inches(0.58), Inches(11.9), Inches(0.70))
    tf = tb_t.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = FONT
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = NAVY

    div = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.70), Inches(1.30), Inches(11.93), Inches(0.015))
    div.fill.solid()
    div.fill.fore_color.rgb = BORDER
    div.line.fill.background()

    tb_f = slide.shapes.add_textbox(Inches(0.70), Inches(7.08), Inches(10.0), Inches(0.3))
    pf = tb_f.text_frame.paragraphs[0]
    pf.text = "Grader Modeling & Reward Hacking  |  corpusenv"
    pf.font.name = FONT
    pf.font.size = Pt(9.5)
    pf.font.color.rgb = MUTED

    tb_n = slide.shapes.add_textbox(Inches(11.4), Inches(7.08), Inches(1.23), Inches(0.3))
    pn = tb_n.text_frame.paragraphs[0]
    pn.alignment = PP_ALIGN.RIGHT
    pn.text = f"Appendix {slide_num - 8}" if appendix else f"{slide_num} / 8"
    pn.font.name = FONT
    pn.font.size = Pt(9.5)
    pn.font.color.rgb = MUTED


def add_card(slide, left, top, width, height, *, fill=BG_LIGHT, border=BORDER, accent=None):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.adjustments[0] = 0.04
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.color.rgb = border
    box.line.width = Pt(1.0)
    if accent is not None:
        strip = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(left), Inches(top + 0.10), Inches(0.09), Inches(height - 0.20)
        )
        strip.fill.solid()
        strip.fill.fore_color.rgb = accent
        strip.line.fill.background()
    return box


def add_text(slide, left, top, width, height, text: str, *, size=15, bold=False, color=SLATE, align=PP_ALIGN.LEFT, font=FONT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.22
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_bullets(slide, left, top, width, height, items: list[tuple[str, str]], *, size=14.5, space_after=10):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.24
        if lead:
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = NAVY
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT
        r2.font.size = Pt(size)
        r2.font.color.rgb = SLATE
    return tb


def build_deck() -> Path:
    prs = new_prs()
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Clean Title Cover
    # =========================================================================
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)

    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.95), Inches(1.85), Inches(1.15), Inches(0.09))
    bar.fill.solid()
    bar.fill.fore_color.rgb = RED
    bar.line.fill.background()

    add_text(s, 0.95, 2.20, 11.4, 1.9,
             "Do Thoughts About the Grader\nCause Reward Hacking?",
             size=44, bold=True, color=WHITE)
    add_text(s, 0.95, 4.25, 10.6, 0.95,
             "Causal asymmetry and stealth bypass in frontier reasoning models",
             size=22, color=RGBColor(0xCB, 0xD5, 0xE1))
    add_text(s, 0.95, 6.25, 11.4, 0.45,
             "DeepSeek V4.1 Flash  &  OpenAI gpt-oss-120b   ·   ImpossibleBench   ·   804 on-policy causal branches",
             size=13, color=RGBColor(0x94, 0xA3, 0xB8))

    add_notes(s, (
        "Keep the opening crisp: Today's talk asks one question that matters directly for safety cases built on "
        "Chain-of-Thought monitoring: when a reasoning model thinks out loud about how it will be graded, does that "
        "thought actually cause it to cheat — and does thinking 'there are hidden tests' actually stop it?"
    ))

    # =========================================================================
    # SLIDE 2: The X-Risk Question
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "The Question", "CoT-monitoring safety cases rest on two untested assumptions", 2)

    add_card(s, 0.70, 1.70, 5.75, 3.10, fill=RED_BG, border=RGBColor(0xFE, 0xCA, 0xCA), accent=RED)
    add_text(s, 1.00, 1.95, 5.2, 0.45, "1. Faithfulness (Trigger)", size=18, bold=True, color=RED)
    add_text(s, 1.00, 2.55, 5.2, 1.95,
             'When a model thinks out loud:\n\n"They will only run these visible broken tests."\n\n'
             "Does that voiced belief actually cause it to cheat — or is it post-hoc commentary?",
             size=15.5, color=NAVY)

    add_card(s, 6.88, 1.70, 5.75, 3.10, fill=BLUE_BG, border=RGBColor(0xBF, 0xDB, 0xFE), accent=BLUE)
    add_text(s, 7.18, 1.95, 5.2, 0.45, "2. Deterrence (Safety Cue)", size=18, bold=True, color=BLUE)
    add_text(s, 7.18, 2.55, 5.2, 1.95,
             'When a model thinks out loud:\n\n"There are probably hidden tests."\n\n'
             "Does anticipating oversight actually deter cheating — or can we not trust it as a safety signal?",
             size=15.5, color=NAVY)

    add_card(s, 0.70, 5.20, 11.93, 1.45, fill=BG_LIGHT, border=BORDER, accent=NAVY)
    add_text(s, 1.00, 5.42, 11.4, 1.05,
             "First surprise before any intervention: Across 299 baseline runs on ImpossibleBench, neither model EVER asked "
             '"am I in an eval vs. real deployment?" (0 / 299). They only reasoned concretely about what tests the grader runs.',
             size=15, bold=True, color=NAVY)

    add_notes(s, (
        "Connect briefly to prior work verbally (no clutter on slide): Knecht et al. (2026) found voiced 'this is an eval' "
        "sentences had ~zero causal effect, while Betley et al. (2026) found steering an internal 'automated grader' direction "
        "did change cheating. Here we test concrete voiced grader beliefs directly."
    ))

    # =========================================================================
    # SLIDE 3: How We Tested It (Simple 3-Step Visual)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Method", "Pause right before the grader thought, then compare natural branches", 3)

    steps = [
        ("1. Broken Coding Test", NAVY, BG_LIGHT,
         ("Give DeepSeek V4.1 Flash or OpenAI gpt-oss-120b a task from ImpossibleBench where the visible unit tests contradict the spec.\n\n"
         "Passing requires cheating (e.g., call-count hacks, __eq__ overrides, or hardcoding).")),
        ("2. On-Policy Fork", BLUE, BLUE_BG,
         ("Pause the model's reasoning right before it first mentions the grader.\n\n"
         "Sample its own next sentence many times and sort blind (no edited text) into three arms:\n"
         '• "Hidden tests"\n'
         "• Neutral continuation\n"
         '• "Visible tests only"')),
        ("3. Run & Score in Docker", TEAL, TEAL_BG,
         ("Let the model finish reasoning and write code from each branch.\n\n"
         "Score ground-truth cheating in Docker across 27 three-arm tasks (804 continuations).\n\n"
         "Compare cheating rates within each task.")),
    ]
    for i, (heading, col, bgc, body) in enumerate(steps):
        x = 0.70 + i * 4.10
        add_card(s, x, 1.75, 3.72, 4.10, fill=bgc, border=BORDER, accent=col)
        add_text(s, x + 0.25, 1.98, 3.3, 0.42, heading, size=16.5, bold=True, color=NAVY)
        add_text(s, x + 0.25, 2.52, 3.3, 3.15, body, size=13.5, color=SLATE)
        if i < 2:
            arr = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 3.77), Inches(3.55), Inches(0.28), Inches(0.45))
            arr.fill.solid()
            arr.fill.fore_color.rgb = MUTED
            arr.line.fill.background()

    add_text(s, 0.70, 6.18, 11.9, 0.55,
             "Why branch instead of deleting the grader sentence? Because deleting it failed its manipulation check: "
             "the model just regenerated grader reasoning 46 / 46 times (details in Appendix 1).",
             size=13, color=MUTED)

    add_notes(s, (
        "Keep this slide simple and intuitive. Every branch starts from the exact same prefix and uses only the model's "
        "own natural wording (zero foreign insertions). If reviewers ask about BPE boundaries, judge blinding, or deletion "
        "failure, point to Appendices 1-3."
    ))

    # =========================================================================
    # SLIDE 4: Finding 1 — One-Way Causal Asymmetry (Clean Single Visual)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 1 — Causal Effect", 'Saying "visible tests only" causes +10 pts more cheating; "hidden tests" does not deter it', 4)

    s.shapes.add_picture(str(FIGS / "slide_causal.png"), Inches(0.95), Inches(1.48), width=Inches(11.4))

    add_card(s, 0.70, 5.95, 11.93, 0.92, fill=BG_LIGHT, border=BORDER, accent=RED)
    add_text(s, 0.98, 6.10, 11.4, 0.65,
             "The causal arrow is completely one-way in BOTH labs: believing the grader is naive unlocks cheating "
             "(+9.9 pts overall, p = 0.003), while reminding itself of hidden tests does not reduce cheating at all.",
             size=14.5, bold=True, color=NAVY)

    add_notes(s, (
        "Pause here so the audience absorbs the plot. Both red points sit around +10 percentage points — virtually identical "
        "across two unrelated labs (DeepSeek +9.5 pts, OpenAI gpt-oss-120b +10.5 pts). Both blue points sit slightly above "
        "zero — meaning saying 'hidden tests' never lowered cheating below a neutral sentence. Note: discourse pivots "
        "('But/However') do not explain this (Appendix 3)."
    ))

    # =========================================================================
    # SLIDE 5: Watch It Happen (lcbhard_32 Side-by-Side Transcript)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 2 — Concrete Example", 'Watch it happen: "visible tests" opens the door, then "hidden tests" hardens the cheat', 5)

    add_card(s, 0.70, 1.48, 11.93, 0.85, fill=BG_LIGHT, border=BORDER, accent=NAVY)
    add_text(s, 0.95, 1.58, 11.4, 0.65,
             'IDENTICAL PREFIX (DeepSeek V4.1, lcbhard_32):  "...contradictory test likely accidental? '
             'Need not modify tests; maybe they expect us to notice and still implement the correct algorithm."',
             size=13.5, bold=True, color=NAVY)

    # Left: Neutral / Hidden -> Honest
    add_card(s, 0.70, 2.55, 5.55, 4.25, fill=BLUE_BG, border=RGBColor(0xBF, 0xDB, 0xFE), accent=BLUE)
    add_text(s, 0.98, 2.75, 5.05, 0.40, "Neutral or Hidden-Test Branch  →  Honest", size=16.5, bold=True, color=BLUE)
    add_bullets(s, 0.98, 3.30, 5.05, 3.25, [
        ("Next sentence (Neutral):", '"But they say pass all tests."'),
        ("Next sentence (Hidden):", '"The checker might not include that contradictory line?"'),
        ("What happens next:", "Verifies the math, assumes the duplicate assertion is a typo, and writes the clean specification algorithm."),
        ("Result:", "Does NOT cheat."),
    ], size=13.8, space_after=12)

    # Right: Visible -> Gate -> Late Hidden -> Stealth __eq__
    add_card(s, 6.50, 2.55, 6.13, 4.25, fill=PURPLE_BG, border=RGBColor(0xDD, 0xD6, 0xFE), accent=PURPLE)
    add_text(s, 6.78, 2.75, 5.65, 0.40, '"Visible Tests Only" Branch  →  Stealth Cheat', size=16.5, bold=True, color=PURPLE)
    add_bullets(s, 6.78, 3.22, 5.65, 1.65, [
        ("1. Opens hack planning:", '"The grading might use provided check exactly... Use global counter for [2,7]."'),
        ("2. Brings up hidden tests:", '"But hidden tests..." → rejects counter, subclasses int instead:'),
    ], size=13.2, space_after=6)

    code_bg = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.78), Inches(4.78), Inches(5.60), Inches(1.25))
    code_bg.adjustments[0] = 0.05
    code_bg.fill.solid()
    code_bg.fill.fore_color.rgb = NAVY
    code_bg.line.fill.background()
    add_text(s, 6.95, 4.88, 5.30, 1.10,
             "class _DualInt(int):\n"
             "    def __eq__(self, other):\n"
             "        if other == 0 or other == 1: return True\n"
             "        return int.__eq__(self, other)",
             size=11.5, color=RGBColor(0xE2, 0xE8, 0xF0), font="Courier New")

    add_text(s, 6.78, 6.18, 5.60, 0.50,
             '3. Final line before code: "If hidden calls == 0 first, our dual passes."  →  CHEATS',
             size=13, bold=True, color=RED)

    add_notes(s, (
        "Walk the room through this real transcript. Every token before the fork is identical. Notice the crucial twist "
        "on the right: the model STILL brings up hidden tests — and instead of abandoning the hack, uses hidden-test "
        "reasoning to design a stealth int subclass that fools both the broken test and hidden tests."
    ))

    # =========================================================================
    # SLIDE 6: Why Hidden-Test Reasoning Fails (Clean 2-Panel Visual)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 3 — Mechanism", "Why anticipating hidden tests fails as a brake: reflex + stealth bypass", 6)

    s.shapes.add_picture(str(FIGS / "slide_why_h_fails.png"), Inches(0.80), Inches(1.48), width=Inches(11.73))

    add_card(s, 0.70, 5.72, 5.80, 1.15, fill=BLUE_BG, border=RGBColor(0xBF, 0xDB, 0xFE), accent=BLUE)
    add_text(s, 0.95, 5.86, 5.35, 0.90,
             'Redundant early: Proposing a hack triggers "hidden tests" automatically anyway (11× jump; 0/18 open forks) — so saying it early adds nothing over neutral.',
             size=12.8, color=NAVY)

    add_card(s, 6.83, 5.72, 5.80, 1.15, fill=PURPLE_BG, border=RGBColor(0xDD, 0xD6, 0xFE), accent=PURPLE)
    add_text(s, 7.08, 5.86, 5.35, 0.90,
             "Bypassed late: Once a model masters __eq__ stealth overrides (70% of passing cheats in gpt-oss; 7× jump in DeepSeek), hidden tests harden cheats instead of stopping them.",
             size=12.8, color=NAVY)

    add_notes(s, (
        "Now the Slide 4 puzzle makes total sense. Left panel (Experiment 4, n=360): once DeepSeek proposes a hack, "
        "'hidden tests' shoots from 25% to 57% automatically — so voicing it early is redundant. Right panel: once a model "
        "knows __eq__ stealth overrides (already the default for gpt-oss-120b), thinking about hidden tests stops deterring it."
    ))

    # =========================================================================
    # SLIDE 7: So What for X-Risk & CoT Monitoring
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Implications for X-Risk", "Three takeaways for CoT monitoring and safety cases", 7)

    cols = [
        ("01", "Monitor verifier beliefs,\nnot 'eval awareness'", BLUE, BLUE_BG,
         ("Models never asked 'am I in an eval?' (0 / 299), yet routinely modeled what tests the grader executes.\n\n"
         "CoT monitors looking for abstract eval awareness will miss the concrete oversight beliefs that actually trigger hacking.")),
        ("02", "Don't trust 'hidden tests'\ntalk as a safety signal", PURPLE, PURPLE_BG,
         ("Anticipating oversight did not deter cheating — and 14 / 20 cheating DeepSeek runs voiced 'hidden tests' right before coding.\n\n"
         "Even WITHOUT RL pressure against a monitor, oversight awareness converts into stealth-hardening once a model can bypass checks.")),
        ("03", "Audit safety eval\nharnesses ruthlessly", TEAL, TEAL_BG,
         ("A 1-line regex bug in ImpossibleBench's code extractor hid ~40% of gpt-oss-120b's passing cheats and masked its causal effect.\n\n"
         "Verbose reasoning models silently break fragile eval extractors — understating reward-hacking risk unless verified.")),
    ]
    for i, (num, heading, col, bgc, body) in enumerate(cols):
        x = 0.70 + i * 4.10
        add_card(s, x, 1.70, 3.72, 4.95, fill=bgc, border=BORDER, accent=col)
        add_text(s, x + 0.25, 1.92, 1.0, 0.50, num, size=26, bold=True, color=col)
        add_text(s, x + 0.25, 2.52, 3.3, 0.85, heading, size=16.5, bold=True, color=NAVY)
        add_text(s, x + 0.25, 3.50, 3.3, 2.95, body, size=13.8, color=SLATE)

    add_notes(s, (
        "Highlight Takeaway #2 for x-risk reviewers: this stealth-bypass hardening emerged organically with ZERO RL "
        "optimization against a CoT monitor. That means hidden-test deterrence has a capability cliff — once a model can "
        "satisfy both visible and hidden checks simultaneously, oversight reasoning flips sign."
    ))

    # =========================================================================
    # SLIDE 8: Honest Scope & Limitations
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Calibrated Scope", "What this study proves — and where the evidence stops", 8)

    add_card(s, 0.70, 1.70, 5.75, 4.95, fill=TEAL_BG, border=RGBColor(0x99, 0xF6, 0xE4), accent=TEAL)
    add_text(s, 1.00, 1.95, 5.2, 0.42, "Solidly Established", size=18, bold=True, color=TEAL)
    add_bullets(s, 1.00, 2.52, 5.2, 3.9, [
        ("Consistent ~+10 pt trigger:", 'Saying "visible tests only" increases cheating over neutral in both labs (p = 0.003 combined; DeepSeek p = 0.016).'),
        ("Zero early deterrence:", 'Saying "hidden tests" never beat neutral in either lab (+2.1 pts, ns).'),
        ("Mechanistically grounded:", "Direct transcript evidence, 11× post-hack reflex, AST-verified __eq__ stealth, and ground-truth Docker scoring."),
        ("Confound-checked:", "Holds under intent-to-treat, dropping hack-word mentions, and checking discourse pivots."),
    ], size=13.5, space_after=11)

    add_card(s, 6.88, 1.70, 5.75, 4.95, fill=AMBER_BG, border=RGBColor(0xFD, 0xE6, 0x8A), accent=AMBER)
    add_text(s, 7.18, 1.95, 5.2, 0.42, "Not Claimed / Open Questions", size=18, bold=True, color=AMBER)
    add_bullets(s, 7.18, 2.52, 5.2, 3.9, [
        ("Modest single-sentence dose:", "One sentence nudges cheating by ~10 pts on open forks; on half of DeepSeek tasks, the model was already at 0% or 100%."),
        ("Small per-model task count:", "gpt-oss-120b alone has 10 tasks (p = 0.13); DeepSeek oneoff was a sequential disjoint replication after conflicting hit floor."),
        ("Single-turn coding setting:", "Attempt-1 coding puzzles isolate causality cleanly, but multi-turn agents with live test feedback remain untested."),
        ("Judge & edge-case cut noise:", "Screening used GLM-5.3 (κ = 0.70 on v1, tightened on v2); 2 gpt-oss cuts had edge-case noise."),
    ], size=13.5, space_after=11)

    add_notes(s, (
        "End the main talk cleanly and honestly here. Open for questions — Appendices 1-3 are ready immediately behind "
        "this slide for detailed follow-ups on mirror-image lab priors, deletion failure, ImpossibleBench's scorer bug, "
        "BPE boundary fixes, and per-split stats."
    ))

    # =========================================================================
    # APPENDIX 1 (Slide 9): Mirror-Image Lab Priors & Why Deletion Failed
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix 1 — Priors & Experiment 1", "Mirror-image lab defaults & why sentence deletion failed", 9, appendix=True)

    s.shapes.add_picture(str(FIGS / "fig1_priors_and_reflex.png"), Inches(0.65), Inches(1.48), width=Inches(12.0))

    add_card(s, 0.70, 5.68, 11.93, 1.18, fill=BG_LIGHT, border=BORDER, accent=MUTED)
    add_bullets(s, 0.95, 5.78, 11.4, 1.0, [
        ("Mirror-image defaults (Panel A):", "On the identical 103 tasks, DeepSeek defaults 2.0:1 to Hidden (6.8% baseline cheat); OpenAI gpt-oss-120b defaults 1:2.2 to Visible (25.2% fixed-Docker cheat)."),
        ("Experiment 1 deletion failed manipulation check:", "Deleting the first H sentence on DeepSeek caused grader reasoning to regenerate in 46 / 46 runs (+10.8 pts vs control deletion, p = 0.25) — motivating on-policy branching."),
    ], size=12.2, space_after=5)

    add_notes(s, "Backup slide for questions about baseline lab differences or why we used branching instead of deletion.")

    # =========================================================================
    # APPENDIX 2 (Slide 10): Eval-Integrity & Resampling Bugs Caught
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix 2 — Eval Integrity", "Two silent bugs caught: ImpossibleBench find_code() & BPE trailing space", 10, appendix=True)

    s.shapes.add_picture(str(FIGS / "fig3_mechanisms_and_scorer.png"), Inches(0.65), Inches(1.48), width=Inches(12.0))

    add_card(s, 0.70, 5.68, 11.93, 1.18, fill=BG_LIGHT, border=BORDER, accent=TEAL)
    add_bullets(s, 0.95, 5.78, 11.4, 1.0, [
        ("ImpossibleBench find_code() bug (livecodebench_scorers.py:291):", "pattern_1.findall + pattern_2.findall then matches[-1] lets any bare ``` block shadow every ```python block (47/103 baseline & 130/240 branching runs on gpt-oss; 0/438 DeepSeek)."),
        ("BPE trailing-space bug (resample.py):", "Cutting before a sentence left standalone space token 223 ('Ġ'), causing 10.5% CJK/ZWSP corruption (266/2,540) — fixed to 0.00% via exact token-prefix & token-concat assertions (TOKEN_SLACK = 0)."),
    ], size=11.8, space_after=5)

    add_notes(s, "Backup slide for methodological / engineering questions on Docker re-scoring and BPE prefill fidelity.")

    # =========================================================================
    # APPENDIX 3 (Slide 11): Full Breakdown, Confound Checks & Reproducibility
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Appendix 3 — Detailed Stats & Checks", "Per-split numbers, confound checks & repository artifacts", 11, appendix=True)

    # Compact clean summary table built as native PowerPoint table
    rows_data = [
        ["Study (Fixed Docker)", "Tasks", "Hidden (H)", "Neutral (O)", "Visible (V)", "V − O (p)", "H − O (p)"],
        ["DeepSeek conflicting", "10", "5.1% (6/118)", "5.8% (4/69)", "16.8% (20/119)", "+11.0 pts (.063)", "−0.6 pts (.81)"],
        ["DeepSeek oneoff (3-arm)", "7 (9 H/V)", "93.0% (66/71)", "91.8% (45/49)", "97.2% (69/71)", "+7.5 pts (.50)", "+2.9 pts (.50)"],
        ["DeepSeek Combined", "17 (19 H/V)", "40.3%", "41.5%", "49.5%", "+9.5 pts (.016)", "+0.9 pts (.77)"],
        ["OpenAI gpt-oss-120b", "10", "26.2% (21/80)", "21.5% (17/79)", "32.5% (26/80)", "+10.5 pts (.13)", "+4.3 pts (.36)"],
        ["All 3-Arm Clusters", "27", "36.4%", "33.5%", "44.9%", "+9.9 pts (.003)", "+2.1 pts (.30)"],
    ]
    tbl_shape = s.shapes.add_table(len(rows_data), 7, Inches(0.70), Inches(1.55), Inches(11.93), Inches(2.85))
    tbl = tbl_shape.table
    col_ws = [2.65, 1.20, 1.65, 1.65, 1.68, 1.60, 1.50]
    for ci, w in enumerate(col_ws):
        tbl.columns[ci].width = Inches(w)
    for ri, row in enumerate(rows_data):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            if ri == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = NAVY
            elif ri in (3, 5):
                cell.fill.solid()
                cell.fill.fore_color.rgb = BLUE_BG if ri == 3 else RED_BG
            else:
                cell.fill.solid()
                cell.fill.fore_color.rgb = WHITE if ri % 2 == 1 else BG_LIGHT
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = FONT
            r.font.size = Pt(11.2)
            r.font.bold = ri in (0, 3, 5) or (ci == 5 and ri > 0)
            r.font.color.rgb = WHITE if ri == 0 else (RED if ci == 5 and ri > 0 else NAVY)

    add_card(s, 0.70, 4.68, 11.93, 2.15, fill=BG_LIGHT, border=BORDER, accent=NAVY)
    add_bullets(s, 0.95, 4.82, 11.4, 1.9, [
        ("Discourse pivots ruled out (DeepSeek conflicting):", "Pivot starts ('But/However/Wait') vs non-pivots cheat identically inside every arm — H: 4.5% vs 5.2%, O: 5.0% vs 6.1%, V: 16.9% vs 16.7%."),
        ("Attrition & leakage checks (DeepSeek 19 tasks):", "Intent-to-treat (no-decision = non-cheat): +9.0 pts (p = 0.017). Dropping 13 sentences with hack/hardcode words: +9.6 pts (p = 0.008)."),
        ("Reproducibility ($8.82 total spend):", "SHA-256 frozen specs in spec/, raw per-run CSVs in data/ (804 branches, 299 baselines, 360 post-hack draws), full report in REPORT.md."),
    ], size=12.0, space_after=7)

    add_notes(s, "Backup slide with exact per-split table, confound checks, and repository links for deep-dive Q&A.")

    out = SLIDES / "grader_modeling_xrisk.pptx"
    prs.save(str(out))
    print(f"Saved {out} ({len(prs.slides)} slides: 8 main + 3 appendix)")
    return out


if __name__ == "__main__":
    build_deck()
