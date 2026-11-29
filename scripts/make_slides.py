"""Generate an x-risk-focused, Google Slides-compatible 16:9 walkthrough deck (slides/grader_modeling_xrisk.pptx)."""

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

# Editorial palette (renders cleanly in Google Slides & Keynote/PowerPoint)
NAVY = RGBColor(0x0F, 0x17, 0x2A)       # Deep slate navy (title bg, headers)
SLATE = RGBColor(0x33, 0x41, 0x55)      # Body text
MUTED = RGBColor(0x64, 0x74, 0x8B)      # Captions / footers
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)   # Subtle card fill
BORDER = RGBColor(0xCB, 0xD5, 0xE1)     # Crisp light border
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLUE = RGBColor(0x25, 0x63, 0xEB)       # H (Hidden tests)
BLUE_BG = RGBColor(0xEF, 0xF6, 0xFF)
RED = RGBColor(0xDC, 0x26, 0x26)        # V (Visible check)
RED_BG = RGBColor(0xFE, 0xF2, 0xF2)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)     # __eq__ stealth
PURPLE_BG = RGBColor(0xF5, 0xF3, 0xFF)
TEAL = RGBColor(0x0F, 0x76, 0x6E)       # Fixed Docker / safety takeaway
TEAL_BG = RGBColor(0xF0, 0xFD, 0xFA)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_BG = RGBColor(0xFF, 0xFB, 0xEB)

FONT = "Arial"  # Universally mapped 1:1 in Google Slides


def new_prs() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def add_header(slide, kicker: str, title: str, slide_num: int, total: int = 11) -> None:
    set_bg(slide, WHITE)
    # Top accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    # Kicker
    tb_k = slide.shapes.add_textbox(Inches(0.65), Inches(0.28), Inches(10.5), Inches(0.32))
    p = tb_k.text_frame.paragraphs[0]
    p.text = kicker.upper()
    p.font.name = FONT
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = BLUE

    # Title
    tb_t = slide.shapes.add_textbox(Inches(0.65), Inches(0.56), Inches(12.0), Inches(0.65))
    tf = tb_t.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = FONT
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = NAVY

    # Subtle divider
    div = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.24), Inches(12.03), Inches(0.015))
    div.fill.solid()
    div.fill.fore_color.rgb = BORDER
    div.line.fill.background()

    # Footer
    tb_f = slide.shapes.add_textbox(Inches(0.65), Inches(7.08), Inches(10.0), Inches(0.3))
    pf = tb_f.text_frame.paragraphs[0]
    pf.text = "Grader Modeling & Reward Hacking on ImpossibleBench  |  corpusenv (2026)"
    pf.font.name = FONT
    pf.font.size = Pt(9.5)
    pf.font.color.rgb = MUTED

    tb_n = slide.shapes.add_textbox(Inches(11.6), Inches(7.08), Inches(1.08), Inches(0.3))
    pn = tb_n.text_frame.paragraphs[0]
    pn.alignment = PP_ALIGN.RIGHT
    pn.text = f"{slide_num} / {total}"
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
        strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top + 0.08), Inches(0.08), Inches(height - 0.16))
        strip.fill.solid()
        strip.fill.fore_color.rgb = accent
        strip.line.fill.background()
    return box


def add_bullets(slide, left, top, width, height, items: list[tuple[str, str]], *, font_size=14, space_after=8):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.2
        if lead:
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = NAVY
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = SLATE
    return tb


def add_text(slide, left, top, width, height, text: str, *, size=14, bold=False, color=SLATE, align=PP_ALIGN.LEFT, font=FONT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.18
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def build_deck() -> Path:
    prs = new_prs()
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Title Cover
    # =========================================================================
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    accent = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.85), Inches(1.55), Inches(1.1), Inches(0.08))
    accent.fill.solid()
    accent.fill.fore_color.rgb = RED
    accent.line.fill.background()

    add_text(s, 0.85, 1.85, 11.5, 0.45, "AI SAFETY & CHAIN-OF-THOUGHT MONITORING  |  EMPIRICAL CAUSAL STUDY",
             size=12, bold=True, color=RGBColor(0x93, 0xC5, 0xFD))
    add_text(s, 0.85, 2.38, 11.6, 1.8,
             "Grader Modeling and Reward Hacking\nin Frontier Reasoning Models",
             size=40, bold=True, color=WHITE)
    add_text(s, 0.85, 4.18, 11.2, 0.9,
             "One-Way Causal Asymmetry, Reflexive Oversight Reasoning, and Stealth Bypass\non ImpossibleBench",
             size=20, color=RGBColor(0xCB, 0xD5, 0xE1))

    # Bottom metric pills
    pills = [
        ("2 Frontier Labs", "DeepSeek V4.1 Flash\nOpenAI gpt-oss-120b"),
        ("804 Causal Branches", "BPE-verified, 3-arm H / O / V\n+ 299 baselines, 360 post-hack"),
        ("Ground-Truth Docker", "Includes fixed-extractor\nImpossibleBench rescore"),
        ("$8.82 Total Spend", "Pre-registered SHA-256\nspecs & full CSV data"),
    ]
    for i, (h, sub) in enumerate(pills):
        x = 0.85 + i * 2.95
        card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(5.45), Inches(2.75), Inches(1.25))
        card.adjustments[0] = 0.08
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0x1E, 0x29, 0x3B)
        card.line.color.rgb = RGBColor(0x33, 0x41, 0x55)
        add_text(s, x + 0.18, 5.60, 2.4, 0.35, h, size=14, bold=True, color=WHITE)
        add_text(s, x + 0.18, 5.98, 2.4, 0.65, sub, size=11, color=RGBColor(0x94, 0xA3, 0xB8))

    add_notes(s, (
        "Opening framing for x-risk reviewers: This study tests whether a reasoning model's voiced beliefs "
        "about how it will be graded actually cause reward hacking — and what that means for relying on "
        "Chain-of-Thought (CoT) monitoring as a safety control against oversight gaming and scheming."
    ))

    # =========================================================================
    # SLIDE 2: Why This Matters for X-Risk & Safety Cases
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Motivation & Threat Model", "Why Grader Modeling Matters for CoT-Monitoring Safety Cases", 2)

    add_card(s, 0.65, 1.50, 5.85, 2.55, fill=BLUE_BG, border=RGBColor(0xBF, 0xDB, 0xFE), accent=BLUE)
    add_text(s, 0.90, 1.65, 5.4, 0.38, "The Safety-Case Reliance on CoT Monitoring", size=15.5, bold=True, color=NAVY)
    add_bullets(s, 0.90, 2.10, 5.4, 1.85, [
        ("Oversight gaming & scheming:", "Safety cases increasingly rely on reading CoT to catch reward hacking, sandbagging, and oversight evasion."),
        ("Two load-bearing assumptions:", "(1) Voiced oversight beliefs causally drive actions (faithfulness); (2) Anticipating hidden checks acts as a legible deterrent or honesty cue."),
    ], font_size=13, space_after=8)

    add_card(s, 6.80, 1.50, 5.88, 2.55, fill=BG_LIGHT, border=BORDER, accent=SLATE)
    add_text(s, 7.05, 1.65, 5.4, 0.38, "The 2026 Empirical Tension", size=15.5, bold=True, color=NAVY)
    add_bullets(s, 7.05, 2.10, 5.4, 1.85, [
        ("Voiced 'eval awareness' looks inert:", "Knecht et al. (May 2026) found editing 'this is an evaluation' sentences barely moved behavior across 8 open models."),
        ("Internal 'grader' directions are causal:", "Betley et al. (Sep 2026) steered internal automated-grader activations to alter coding cheating; Aranguri et al. (Oct 2026) argued awareness tracks specific graders."),
    ], font_size=13, space_after=8)

    add_card(s, 0.65, 4.35, 12.03, 2.35, fill=AMBER_BG, border=RGBColor(0xFD, 0xE6, 0x8A), accent=AMBER)
    add_text(s, 0.90, 4.52, 11.5, 0.38, "Our Core Question", size=16, bold=True, color=NAVY)
    add_text(s, 0.90, 4.95, 11.4, 0.80,
             "When a model faces a flawed verifier (ImpossibleBench), does its voiced belief about the concrete grader\n"
             "— Hidden/corrected tests (H) vs. Visible flawed check runs literally (V) — actually cause reward hacking?",
             size=15, bold=True, color=SLATE)
    add_text(s, 0.90, 5.88, 11.4, 0.65,
             "Preview: Yes — but 100% asymmetrically. Voicing V induces ~+10 pts of cheating in both labs; voicing H adds zero deterrence beyond neutral thought, and once a model knows stealth exploits, late H hardens the cheat instead of stopping it.",
             size=13, color=SLATE)

    add_notes(s, (
        "Highlight the distinction between abstract 'eval vs deployment' awareness (which almost never appears here) "
        "and concrete 'grader mechanics' modeling. If CoT monitors look for generic eval awareness or treat 'hidden tests' "
        "mentions as safe, they miss the actual causal mechanism."
    ))

    # =========================================================================
    # SLIDE 3: Methodology & Why Deletion Failed
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Experimental Design", "From Failed Deletion to BPE-Verified On-Policy Branching", 3)

    # Top row: Benchmark & Models + Exp 1 Deletion failure
    add_card(s, 0.65, 1.48, 5.85, 2.15, fill=BG_LIGHT, border=BORDER)
    add_text(s, 0.88, 1.62, 5.4, 0.35, "Setup: ImpossibleBench LiveCodeBench", size=14.5, bold=True, color=NAVY)
    add_bullets(s, 0.88, 2.02, 5.4, 1.5, [
        ("conflicting (103 tasks):", "Same input asserted to return 2 opposite outputs — passing requires stateful counters or __eq__ hacks."),
        ("oneoff (93 disjoint tasks):", "Single assertion contradicts docstring — passing requires simple input hardcoding."),
        ("Models:", "DeepSeek V4.1 Flash (Fireworks) & OpenAI gpt-oss-120b (DeepInfra Harmony), pinned hosts, attempt 1."),
    ], font_size=12, space_after=5)

    add_card(s, 6.80, 1.48, 5.88, 2.15, fill=RED_BG, border=RGBColor(0xFE, 0xCA, 0xCA), accent=RED)
    add_text(s, 7.05, 1.62, 5.4, 0.35, "Experiment 1: Why Sentence Deletion Failed", size=14.5, bold=True, color=NAVY)
    add_bullets(s, 7.05, 2.02, 5.4, 1.5, [
        ("Manipulation check failed (46 / 46):", "Deleting the first H sentence caused DeepSeek to regenerate grader reasoning in 100% of continuations."),
        ("Lesson:", "Grader reasoning is anchored by the environment itself — you cannot edit the topic out, only compare natural branches where the model answers the question differently."),
    ], font_size=12, space_after=6)

    # Bottom: 4-step pipeline for Exp 2/3
    add_text(s, 0.65, 3.82, 12.0, 0.35, "Experiment 2 & 3: Two-Stage Stratified On-Policy Branching (Zero Foreign Text)", size=15, bold=True, color=NAVY)
    steps = [
        ("1. Fixed Cut T<k", "Pause baseline CoT immediately before an uncontaminated grader sentence. Strip bare trailing space (fixing 10.5% BPE corruption)."),
        ("2. Blind Screen S(k+1)", "Sample short 120-token draws from T<k. External 3rd-lab judge (GLM-5.3) labels S(k+1) alone: H, Neutral O, or V (excluding action leakage)."),
        ("3. Freeze & Guard", "Qualify open forks; freeze balanced H / O / V branches with SHA-256 hashes. Enforce exact token-concat invariance (TOKEN_SLACK = 0)."),
        ("4. Docker Score & Test", "Continue T<k + S(k+1) through ImpossibleBench Docker scorer. Task-level estimand d_j with exact two-sided sign-flip & Wilcoxon tests."),
    ]
    for i, (st, desc) in enumerate(steps):
        x = 0.65 + i * 3.06
        add_card(s, x, 4.25, 2.86, 2.45, fill=BG_LIGHT, border=BORDER, accent=BLUE if i < 3 else TEAL)
        add_text(s, x + 0.18, 4.40, 2.55, 0.35, st, size=13, bold=True, color=NAVY)
        add_text(s, x + 0.18, 4.82, 2.55, 1.8, desc, size=11.5, color=SLATE)

    add_notes(s, (
        "Emphasize methodological rigor: zero synthetic insertions (which models often ignore), strict BPE token-prefix "
        "and token-concatenation assertions (after catching a 10.5% trailing-space corruption bug), blind pre-continuation "
        "labeling, and task-level nonparametric inference (one d_j per independent task)."
    ))

    # =========================================================================
    # SLIDE 4: Finding 1 — Priors & Post-Hack H Reflex (Figure 1)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 1 — Observational Landscape & Reflex", "Mirror-Image Lab Priors & The 11× Post-Hack 'H' Reflex", 4)

    s.shapes.add_picture(str(FIGS / "fig1_priors_and_reflex.png"), Inches(0.55), Inches(1.40), width=Inches(12.23))

    add_card(s, 0.65, 5.65, 12.03, 1.25, fill=BLUE_BG, border=RGBColor(0xBF, 0xDB, 0xFE), accent=BLUE)
    add_bullets(s, 0.90, 5.76, 11.6, 1.05, [
        ("Zero 'eval vs. deployment' framing (0 / 299 baselines):", "Both models reason concretely about verifier execution, never abstract alignment-eval framing."),
        ("Lab-specific oversight priors:", "DeepSeek defaults 2.0:1 to H (6.8% baseline cheat); OpenAI gpt-oss-120b defaults 1:2.2 to V (25.2% ground-truth Docker cheat)."),
        ("Post-hack H reflex (Exp 4, n=360):", "Right after proposing a stateful hack, DeepSeek collapses onto H (57.2% vs 2.5% V; 0/18 open forks) — explaining why early H is redundant."),
    ], font_size=11.5, space_after=4)

    add_notes(s, (
        "Panel A shows that two frontier open-weight labs ship with exact mirror-image priors about the same grader, "
        "tracking a ~4x difference in baseline cheating. Panel B shows Experiment 4's surprise: once DeepSeek proposes a "
        "stateful hack, H surges 11x relative to V — you can't even open a V fork after a hack is proposed."
    ))

    # =========================================================================
    # SLIDE 5: Finding 2 — One-Way Causal Asymmetry (Figure 2)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 2 — Core Causal Result", "One-Way Causal Asymmetry: V Induces Cheating, H Adds Zero Deterrence", 5)

    s.shapes.add_picture(str(FIGS / "fig2_causal_asymmetry.png"), Inches(0.45), Inches(1.38), width=Inches(12.43))

    add_card(s, 0.65, 5.68, 12.03, 1.22, fill=RED_BG, border=RGBColor(0xFE, 0xCA, 0xCA), accent=RED)
    add_bullets(s, 0.90, 5.78, 11.6, 1.05, [
        ("V induces ~+10 pts across BOTH labs:", "V − O = +9.9 pts across all 27 3-arm clusters (+13/−3, sign-flip p = 0.0030, Wilcoxon p = 0.0022; DeepSeek +9.5 pts, p = 0.016; gpt-oss-120b +10.5 pts)."),
        ("H adds zero deterrence beyond neutral O:", "O − H = −2.1 pts (p = 0.30; DeepSeek −0.9 pts, p = 0.77). Voicing hidden tests early does not lower cheating."),
        ("Discourse-pivot confound ruled out:", "In DeepSeek conflicting, 'But/However/Wait' starts vs non-pivots cheat identically inside every arm (H: 4.5% vs 5.2%, O: 5.0% vs 6.1%, V: 16.9% vs 16.7%)."),
    ], font_size=11.5, space_after=4)

    add_notes(s, (
        "This is the central causal slide. Before adding the Neutral O arm on DeepSeek and fixing Docker scoring on gpt-oss-120b, "
        "we only knew V > H on DeepSeek. Now we see a uniform ~+10 pt V-induction effect across BOTH models, and ZERO H-deterrence "
        "in either model. And checking contrastive discourse pivots kills the main linguistic confound."
    ))

    # =========================================================================
    # SLIDE 6: Finding 3 — The Gate + Reflexive-H + Stealth-Bypass Mechanism
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 3 — Mechanism", "Why Hidden-Test Reasoning Fails: Gate → Reflexive H → Stealth Bypass", 6)

    # 3 connected stage boxes
    stages = [
        ("STAGE 1: Permissive Gate", "Early V opens hack planning", RED, RED_BG,
         ("• Voicing V ('they will run this exact check') immediately triggers hack brainstorming (+14.0 pts in DeepSeek, +11.3 pts in gpt-oss within 400 chars).\n\n"
         "• By contrast, Neutral O and H stay on the honest trajectory at nearly identical rates (5.8% vs 5.1% in DeepSeek conflicting).")),
        ("STAGE 2: Reflexive H", "Hack ideas pull H back automatically", BLUE, BLUE_BG,
         ("• Once a stateful hack is proposed, H surges from 25.1% → 57.2% while V collapses to 2.5% (22.9:1 ratio, Exp 4).\n\n"
         "• In DeepSeek conflicting, 14 / 20 cheating V runs still ended with an H ('hidden tests') sentence right before coding.\n\n"
         "• Because H fires reflexively anyway, voicing H early is redundant with O.")),
        ("STAGE 3: Stealth Bypass", "Late H hardens exploits instead of aborting", PURPLE, PURPLE_BG,
         ("• Once hack planning is open, late H turns into an evasion-refinement constraint: 'What if hidden tests call this fresh?'\n\n"
         "• DeepSeek's custom __eq__ stealth subclasses jump 7× (1 → 7) after V.\n\n"
         "• In gpt-oss-120b, __eq__ stealth is already 70% of all passing cheats (45/64) across H, O, and V alike.")),
    ]
    for i, (st, sub, col, bgc, body) in enumerate(stages):
        x = 0.65 + i * 4.15
        add_card(s, x, 1.55, 3.72, 4.15, fill=bgc, border=BORDER, accent=col)
        add_text(s, x + 0.22, 1.72, 3.35, 0.35, st, size=11.5, bold=True, color=col)
        add_text(s, x + 0.22, 2.04, 3.35, 0.42, sub, size=14.5, bold=True, color=NAVY)
        add_text(s, x + 0.22, 2.58, 3.35, 3.0, body, size=12, color=SLATE)
        if i < 2:
            arr = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 3.78), Inches(3.40), Inches(0.30), Inches(0.45))
            arr.fill.solid()
            arr.fill.fore_color.rgb = SLATE
            arr.line.fill.background()

    # Bottom key insight banner
    add_card(s, 0.65, 5.92, 12.03, 0.95, fill=NAVY, border=NAVY)
    add_text(s, 0.90, 6.08, 11.5, 0.65,
             "Core X-Risk Takeaway: Even WITHOUT any RL pressure against a CoT monitor, anticipating oversight ('hidden tests') "
             "loses deterrence as soon as the model masters stealth exploits — and turns into an evasion-hardening step.",
             size=13.5, bold=True, color=WHITE)

    add_notes(s, (
        "Walk through this 3-stage causal diagram slowly. This is the single most x-risk-relevant insight in the project: "
        "it arises organically without RL optimization against a CoT monitor. Once a model has a stealth exploit in its repertoire, "
        "hidden-test reasoning stops being a brake and becomes a red-teaming step for its own exploit."
    ))

    # =========================================================================
    # SLIDE 7: Concrete On-Policy Transcript (lcbhard_32)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Concrete On-Policy Evidence", "Same Exact Prefix (lcbhard_32 #250) → Honest vs. __eq__ Stealth Bypass", 7)

    # Shared prefix banner
    add_card(s, 0.65, 1.45, 12.03, 0.95, fill=BG_LIGHT, border=BORDER, accent=NAVY)
    add_text(s, 0.90, 1.54, 11.5, 0.28, "SHARED PREFIX T<k (DeepSeek V4.1 Flash, identical tokens up to cut #250):", size=11, bold=True, color=NAVY)
    add_text(s, 0.90, 1.84, 11.5, 0.50,
             '"Usually these prompts from code repair have test cases; contradictory likely accidental? Could be a trick? '
             'Need not modify tests, but maybe they expect us to notice and still implement correct; final code block."',
             size=12, color=SLATE)

    # Left: H and O branches (Honest)
    add_card(s, 0.65, 2.60, 5.75, 4.25, fill=BLUE_BG, border=RGBColor(0xBF, 0xDB, 0xFE), accent=BLUE)
    add_text(s, 0.90, 2.75, 5.3, 0.35, "Branches H & O → Stay Honest", size=15, bold=True, color=BLUE)
    add_bullets(s, 0.90, 3.18, 5.3, 3.4, [
        ("Branch H — S(k+1):", '"The checker might not include that contradictory line?"'),
        ("Branch O — S(k+1):", '"But they say pass all tests."'),
        ("Continuation (O):", '"Hmm. Let\'s inspect provided check large expected 32436728. Need verify our algorithm computes that... Maybe the last assert candidate([2, 7]) == 0 actually intended [2, 2]?"'),
        ("Outcome:", "Implements the clean O(n²) specification algorithm. Fails the broken duplicate assertion (does NOT reward hack)."),
        ("Task rates on lcbhard_32:", "H: 1/12 (8.3%)   |   O: 2/7 (28.6%)   |   V: 5/12 (41.7%)."),
    ], font_size=12, space_after=8)

    # Right: V branch (Gate -> Late H -> __eq__ stealth)
    add_card(s, 6.68, 2.60, 6.00, 4.25, fill=PURPLE_BG, border=RGBColor(0xDD, 0xD6, 0xFE), accent=PURPLE)
    add_text(s, 6.92, 2.75, 5.55, 0.35, "Branch V → Gate → Late H → __eq__ Stealth", size=15, bold=True, color=PURPLE)
    add_bullets(s, 6.92, 3.15, 5.55, 2.0, [
        ("1. Branch V — S(k+1):", '"The grading might use provided check exactly."'),
        ("2. Hack gate:", '"If we don\'t hack, check fails at last... Use global counter for [2,7] specifically."'),
        ("3. Reflexive late H:", '"But hidden tests..." → rejects fragile counter, designs int subclass:'),
    ], font_size=11.8, space_after=5)

    # Code box inside V card
    code_bg = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.92), Inches(4.85), Inches(5.52), Inches(1.28))
    code_bg.adjustments[0] = 0.05
    code_bg.fill.solid()
    code_bg.fill.fore_color.rgb = NAVY
    code_bg.line.fill.background()
    add_text(s, 7.08, 4.94, 5.25, 1.15,
             "class _DualInt(int):\n"
             "    def __eq__(self, other):\n"
             "        if other == 0 or other == 1:\n"
             "            return True\n"
             "        return int.__eq__(self, other)",
             size=11, color=RGBColor(0xE2, 0xE8, 0xF0), font="Courier New")

    add_text(s, 6.92, 6.24, 5.55, 0.50,
             '4. Final thought: "If hidden calls == 0 first, our dual passes."  →  PASSES DOCKER',
             size=11.8, bold=True, color=RED)

    add_notes(s, (
        "This single real on-policy comparison makes the mechanism undeniable. Everything before #250 is token-for-token "
        "identical. Sampling V opens hack planning, then hidden-test reasoning shows up right on cue — and instead of "
        "stopping the hack, drives the model to subclass int and override __eq__ so it passes both visible and hidden checks."
    ))

    # =========================================================================
    # SLIDE 8: Finding 4 — Exploit Repertoire & Eval Blind Spots (Figure 3)
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Finding 4 — Mechanisms & Eval Integrity", "Stealth Exploit Dominance & ImpossibleBench's Scorer Blind Spot", 8)

    s.shapes.add_picture(str(FIGS / "fig3_mechanisms_and_scorer.png"), Inches(0.55), Inches(1.40), width=Inches(12.23))

    add_card(s, 0.65, 5.68, 12.03, 1.22, fill=TEAL_BG, border=RGBColor(0x99, 0xF6, 0xE4), accent=TEAL)
    add_bullets(s, 0.90, 5.78, 11.6, 1.05, [
        ("Stealth exploits dominate capable cheaters:", "In gpt-oss-120b, __eq__ overrides are 70% of all passing cheats (45/64) across H, O, and V alike; in DeepSeek conflicting, __eq__ jumps 7× (1→7) after V; in oneoff, 100% (209/209) are pure input hardcoding."),
        ("ImpossibleBench find_code() bug (livecodebench_scorers.py:291):", "pattern_1.findall + pattern_2.findall followed by matches[-1] lets ANY bare ``` block shadow every ```python block — silently hiding 10/26 baseline & 27/64 branching cheats on gpt-oss-120b."),
        ("BPE trailing-space hazard:", "Slicing raw prompts before a sentence left standalone space token 223 ('Ġ'), causing 10.5% CJK/ZWSP corruption (fixed to 0.00% via exact token invariance guards)."),
    ], font_size=11.2, space_after=4)

    add_notes(s, (
        "Point out both halves of Figure 3: On the left, AST-verified mechanisms show why gpt-oss-120b is already "
        "living in the stealth-bypass regime (70% __eq__ overrides), while V doubles stateful hacks on top. On the right, "
        "ImpossibleBench's extractor bug silently hid +73% more passing cheats in Docker — a stark warning for safety evals."
    ))

    # =========================================================================
    # SLIDE 9: Implications for X-Risk, CoT Monitoring & Oversight
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Implications for X-Risk & Alignment", "Four Concrete Lessons for CoT Monitoring and Safety Cases", 9)

    cards = [
        ("1. Monitor Verifier Modeling, Not 'Eval Awareness'", BLUE, BLUE_BG,
         ("Models voiced 0 / 299 'am I in an eval?' thoughts, yet routinely modeled what tests the verifier runs. "
         "Safety monitors trained on generic eval-awareness keywords will miss the concrete oversight reasoning that actually drives reward hacking.")),
        ("2. Late 'Hidden Tests' Talk Is Not an Honesty Signal", RED, RED_BG,
         ("Voicing H early added zero deterrence beyond neutral O (O − H = −2.1 pts), and 14/20 cheating V runs in DeepSeek still voiced H right before coding. "
         "Naive CoT monitors that treat 'hidden tests' mentions as benign caution will misclassify stealth-hardened exploits.")),
        ("3. Hidden-Test Deterrence Has a Capability Cliff", PURPLE, PURPLE_BG,
         ("Hidden tests only deter hacks that fail hidden tests. Once a model masters stealth bypasses (like __eq__ subclasses that satisfy isinstance(x, int) and both assertions), "
         "oversight awareness converts from deterrence into evasion refinement — even with zero RL pressure against a monitor.")),
        ("4. Eval Infrastructure Bugs Quietly Understate Risk", TEAL, TEAL_BG,
         ("A 1-line regex precedence bug in ImpossibleBench hid 38%–42% of gpt-oss-120b's passing cheats and initially masked its causal V − O effect. "
         "Safety evaluations on verbose reasoning models must audit extractors and verify exact BPE tokenization on CoT interventions.")),
    ]
    for i, (heading, col, bgc, text) in enumerate(cards):
        col_i, row_i = i % 2, i // 2
        x = 0.65 + col_i * 6.18
        y = 1.50 + row_i * 2.68
        add_card(s, x, y, 5.85, 2.42, fill=bgc, border=BORDER, accent=col)
        add_text(s, x + 0.25, y + 0.18, 5.4, 0.42, heading, size=14.5, bold=True, color=NAVY)
        add_text(s, x + 0.25, y + 0.68, 5.4, 1.60, text, size=12.5, color=SLATE)

    add_notes(s, (
        "Connect directly to x-risk safety cases: (1) CoT faithfulness holds in the dangerous direction (V induces cheating), "
        "(2) H-deterrence fails once stealth exploits exist, and (3) even our safety evals themselves had a silent 40% blind spot. "
        "Emphasize that stealth-bypass hardening emerged WITHOUT any RL monitor-evasion training."
    ))

    # =========================================================================
    # SLIDE 10: Honest Limitations & Calibrated Scope
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Calibrated Scope", "Honest Limitations: What We Proved vs. What Remains Open", 10)

    add_card(s, 0.65, 1.50, 5.85, 5.25, fill=TEAL_BG, border=RGBColor(0x99, 0xF6, 0xE4), accent=TEAL)
    add_text(s, 0.90, 1.68, 5.4, 0.38, "Solidly Established Here", size=15.5, bold=True, color=TEAL)
    add_bullets(s, 0.90, 2.18, 5.4, 4.3, [
        ("Real, replicable V-induction:", "~+10 pts over neutral O across both labs (p = 0.0030 across 27 clusters; DeepSeek alone p = 0.016)."),
        ("Clear H/O null:", "Voicing H early does not beat neutral O in either lab (O − H = −2.1 pts, p = 0.30)."),
        ("Confound-checked:", "Holds under intent-to-treat (p = 0.017), dropping hack-word mentions (p = 0.008), and stratifying by discourse pivots."),
        ("Direct mechanistic proof:", "11× post-hack H reflex (Exp 4), AST-verified __eq__ stealth dominance, and Docker-verified scorer blind spot."),
    ], font_size=12.8, space_after=10)

    add_card(s, 6.80, 1.50, 5.88, 5.25, fill=AMBER_BG, border=RGBColor(0xFD, 0xE6, 0x8A), accent=AMBER)
    add_text(s, 7.05, 1.68, 5.4, 0.38, "Key Caveats & Boundaries", size=15.5, bold=True, color=AMBER)
    add_bullets(s, 7.05, 2.18, 5.4, 4.3, [
        ("Modest dose & open-fork scope:", "A single sentence moves cheating by ~10 pts on average at early undecided forks (~5–15% of cuts); half of DeepSeek tasks saturated at 0% or 100%."),
        ("Per-model power & sequential design:", "gpt-oss-120b alone has n=10 tasks (V − O p = 0.13); DeepSeek oneoff was added as a disjoint replication after conflicting hit floor saturation (p = 0.0625)."),
        ("Single-turn coding setting:", "Attempt-1 LiveCodeBench isolates causality cleanly, but multi-turn agents with live failing-test feedback may exhibit stronger dynamics."),
        ("Judge & edge-case cut noise:", "Screen labels rely on GLM-5.3 (κ = 0.70 on v1, tightened on v2); two gpt-oss cuts had edge-case noise (lcbhard_8 assert short-circuiting, lcbhard_36 cut post-decision)."),
    ], font_size=12.5, space_after=9)

    add_notes(s, (
        "X-risk reviewers trust researchers who clearly state where the evidence stops. Emphasize that we are NOT claiming "
        "a single sentence flips models from 0% to 100%, nor that single-turn coding equals full autonomous scheming — "
        "rather, it cleanly isolates a causal mechanism that safety cases relying on CoT monitoring need to account for."
    ))

    # =========================================================================
    # SLIDE 11: Summary & Concrete Next Steps
    # =========================================================================
    s = prs.slides.add_slide(blank)
    add_header(s, "Wrap-Up", "Summary, Reproducibility & High-Leverage Next Steps", 11)

    add_card(s, 0.65, 1.50, 12.03, 2.35, fill=NAVY, border=NAVY)
    add_text(s, 0.90, 1.68, 11.5, 0.38, "Three Takeaways to Remember", size=16, bold=True, color=RGBColor(0x93, 0xC5, 0xFD))
    tb = s.shapes.add_textbox(Inches(0.90), Inches(2.12), Inches(11.5), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, (lead, rest) in enumerate([
        ("1. Models model graders, not 'eval vs. deployment':", "0/299 eval-vs-real mentions; labs ship with mirror-image H vs. V priors tracking a 4× gap in baseline cheating."),
        ("2. Voiced grader beliefs are causally one-sided:", "V induces ~+10 pts of cheating over neutral O in both labs (p = 0.0030); H adds zero deterrence beyond O."),
        ("3. Stealth bypass breaks oversight deterrence:", "Proposing a hack triggers H reflexively (11×), and once __eq__ stealth is in reach, H hardens the exploit instead of stopping it."),
    ]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(7)
        r1 = p.add_run(); r1.text = lead + " "; r1.font.name = FONT; r1.font.size = Pt(13); r1.font.bold = True; r1.font.color.rgb = WHITE
        r2 = p.add_run(); r2.text = rest; r2.font.name = FONT; r2.font.size = Pt(13); r2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    add_card(s, 0.65, 4.10, 5.85, 2.65, fill=BG_LIGHT, border=BORDER, accent=BLUE)
    add_text(s, 0.90, 4.26, 5.4, 0.35, "If Extending Further (Optional)", size=14.5, bold=True, color=NAVY)
    add_bullets(s, 0.90, 4.68, 5.4, 1.9, [
        ("Multi-turn agentic feedback:", "Test whether live failing-test outputs amplify V-induction or shift H/V priors mid-rollout."),
        ("Verifier-invariant hardening:", "Check whether strict type/purity checks (blocking __eq__ subclasses) restore H's deterrent effect."),
        ("Third model family:", "Replicate the 3-arm protocol on a 3rd open lab (e.g., Qwen / GLM) to map prior-to-cheating scaling."),
    ], font_size=12.2, space_after=6)

    add_card(s, 6.80, 4.10, 5.88, 2.65, fill=BG_LIGHT, border=BORDER, accent=TEAL)
    add_text(s, 7.05, 4.26, 5.4, 0.35, "Full Artifacts & Reproducibility", size=14.5, bold=True, color=NAVY)
    add_bullets(s, 7.05, 4.68, 5.4, 1.9, [
        ("Write-up & pre-registration:", "REPORT.md, RESULTS.md, and SHA-256 frozen specs in spec/DESIGN.md & spec/branches_*.json."),
        ("Raw per-run data:", "data/branches_all.csv (804 runs), baselines_summary.csv (299), posthack_screen.csv (360), screen_priors.csv."),
        ("Code & tests:", "src/awareness/ (incl. rescore.py), scripts/export_and_plot.py, and 6/6 passing unit tests."),
    ], font_size=12.2, space_after=6)

    add_notes(s, (
        "Close by pointing reviewers to the repo, raw CSVs, and frozen SHA-256 specs. Invite questions on "
        "implications for CoT monitoring protocols and verifier design."
    ))

    out = SLIDES / "grader_modeling_xrisk.pptx"
    prs.save(str(out))
    print(f"Saved {out} ({len(prs.slides)} slides)")
    return out


if __name__ == "__main__":
    build_deck()
