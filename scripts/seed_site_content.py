"""Seed MineralIntel CMS copy (landing / login / about) via the bulk API.

Usage (backend must be running):
    .\\.venv\\Scripts\\python.exe scripts\\seed_site_content.py
Run from the repo root. Safe to re-run: bulk upsert overwrites by section+key.

Placeholders from the copy deck ([DEMO VIDEO URL], [KEEP EXISTING IMAGE...],
[CONTACT PHONE IF APPLICABLE]) are intentionally NOT seeded, so the current
video, images and empty phone slot stay untouched.
"""

from __future__ import annotations

import sys
import urllib.request
import json as jsonlib

BASE = "http://127.0.0.1:8000"

# (section, key) -> value. list/dict => json, *_html => html, else text.
CONTENT: dict[tuple[str, str], object] = {
    # ---------- NAV + HERO ----------
    ("landing.nav", "brand"): "MineralIntel",
    ("landing.nav", "demo_label"): "View Demo",
    ("landing.nav", "link_about"): "About",
    ("landing.nav", "link_features"): "Platform",
    ("landing.nav", "link_lab"): "Intelligence Lab",
    ("landing.nav", "link_platform"): "Explore Platform",
    ("landing.nav", "link_pricing"): "Access",
    ("landing.nav", "link_resources"): "Resources",
    ("landing.nav", "link_solutions"): "Intelligence",
    ("landing.nav", "link_sources"): "Data Sources",
    ("landing.nav", "signin_label"): "Sign in",
    ("landing.nav", "tagline"): "Evidence-backed critical-mineral intelligence",
    ("landing.hero", "check_icon"): "✓",
    ("landing.hero", "cta_primary"): "Explore MineralIntel",
    ("landing.hero", "cta_secondary"): "Watch Demo",
    ("landing.hero", "integ_counter"): "8+",
    ("landing.hero", "integ_f1"): "Research Papers",
    ("landing.hero", "integ_f2"): "Indian Patents",
    ("landing.hero", "integ_f3"): "R&D Projects",
    ("landing.hero", "integ_f4"): "Government Reports",
    ("landing.hero", "integ_title"): "Evidence Sources",
    ("landing.hero", "pop_counter"): "100+",
    ("landing.hero", "pop_f1"): "Minerals",
    ("landing.hero", "pop_f2"): "Technologies",
    ("landing.hero", "pop_f3"): "Organizations",
    ("landing.hero", "pop_f4"): "Research Connections",
    ("landing.hero", "rem_meet_label"): "INTELLIGENCE LAB",
    ("landing.hero", "rem_meet_sub"): "Continuous evidence analysis",
    ("landing.hero", "rem_meet_title"): "New evidence discovered",
    ("landing.hero", "rem_time_label"): "Status",
    ("landing.hero", "rem_time_pill"): "Analysing",
    ("landing.hero", "rem_title"): "Mineral Intelligence",
    ("landing.hero", "sticky"): "From evidence to intelligence.",
    ("landing.hero", "subtitle"): (
        "Connect research papers, Indian patents, R&D projects, technologies, "
        "organizations and other evidence into one traceable critical-mineral "
        "intelligence platform."
    ),
    ("landing.hero", "task1"): "Research Papers",
    ("landing.hero", "task1_file1"): "Scientific Literature",
    ("landing.hero", "task1_file2"): "OpenAlex / Crossref",
    ("landing.hero", "task2"): "Indian Patents",
    ("landing.hero", "task2_file1"): "Patent Intelligence",
    ("landing.hero", "task2_file2"): "Indian Patent Sources",
    ("landing.hero", "task3"): "R&D Intelligence",
    ("landing.hero", "task3_file1"): "Projects & Institutions",
    ("landing.hero", "task3_file2"): "Government & Public Sources",
    ("landing.hero", "tasks_title"): "Connected Evidence",
    ("landing.hero", "title_html"): "Discover <span>Critical-Mineral Intelligence.</span>",
    # video_url placeholder -> skipped (hero video stays as-is).
    # ---------- SHOWCASE + SOLUTIONS ----------
    ("landing.showcase", "heading"): "From fragmented records to connected intelligence.",
    ("landing.showcase", "step1_body"): (
        "Search research papers, patents, projects, reports and technical "
        "evidence across the critical-mineral ecosystem."
    ),
    ("landing.showcase", "step1_title"): "Discover",
    ("landing.showcase", "step2_body"): (
        "Connect minerals, technologies, techniques, processes, organizations, "
        "researchers and documents through evidence-backed relationships."
    ),
    ("landing.showcase", "step2_title"): "Connect",
    ("landing.showcase", "step3_body"): (
        "Analyse patterns, trends, overlaps and potential research gaps while "
        "keeping every insight traceable to its underlying evidence."
    ),
    ("landing.showcase", "step3_title"): "Analyse",
    ("landing.showcase", "subheading"): (
        "One platform for discovering, connecting and analysing critical-mineral knowledge."
    ),
    ("landing.solutions", "auto_body"): (
        "MineralIntel continuously organizes evidence into a structured knowledge "
        "layer so researchers can move from individual records to connected intelligence."
    ),
    ("landing.solutions", "auto_heading_html"): "Turn <span>research evidence</span> into intelligence.",
    ("landing.solutions", "auto_link1"): "Explore Intelligence Lab",
    ("landing.solutions", "auto_link2"): "View Knowledge Graph",
    ("landing.solutions", "band_body"): (
        "Research papers, patents, projects, technologies and organizations become "
        "connected evidence rather than isolated records."
    ),
    ("landing.solutions", "band_heading_html"): "One connected view of the <span>critical-mineral ecosystem.</span>",
    ("landing.solutions", "band_kicker"): "CONNECTED INTELLIGENCE",
    ("landing.solutions", "card1_link"): "Explore Research",
    ("landing.solutions", "card1_tag"): "RESEARCH",
    ("landing.solutions", "card1_title"): "Research Paper Intelligence",
    ("landing.solutions", "card2_link"): "Explore Patents",
    ("landing.solutions", "card2_tag"): "PATENTS",
    ("landing.solutions", "card2_title"): "Indian Patent Intelligence",
    ("landing.solutions", "card3_tag"): "R&D",
    ("landing.solutions", "card3_title"): "R&D Project Intelligence",
    ("landing.solutions", "chip_calendar"): "Publication Timeline",
    ("landing.solutions", "chip_priorities"): "Research Priorities",
    ("landing.solutions", "chip_recurring"): "Emerging Technologies",
    ("landing.solutions", "chip_subtasks"): "Technology Connections",
    ("landing.solutions", "eyebrow"): "MINERAL INTELLIGENCE PLATFORM",
    ("landing.solutions", "feat_body"): (
        "MineralIntel brings discovery, evidence, relationships and analysis into "
        "one structured intelligence environment."
    ),
    ("landing.solutions", "feat_card1_body"): (
        "Search across research papers, patents, projects, organizations and "
        "technologies using one unified interface."
    ),
    ("landing.solutions", "feat_card1_tag"): "DISCOVER",
    ("landing.solutions", "feat_card1_title"): "Unified Search",
    ("landing.solutions", "feat_card2_body"): (
        "Trace relationships between minerals, technologies, organizations, "
        "researchers, projects and documents."
    ),
    ("landing.solutions", "feat_card2_tag"): "CONNECT",
    ("landing.solutions", "feat_card2_title"): "Evidence Graph",
    ("landing.solutions", "feat_card3_body"): (
        "Compare research activity, technology trends, organizations, mineral "
        "coverage and emerging areas."
    ),
    ("landing.solutions", "feat_card3_tag"): "ANALYSE",
    ("landing.solutions", "feat_card3_title"): "Trends & Analysis",
    ("landing.solutions", "feat_card4_body"): (
        "Generate structured intelligence from connected evidence while preserving "
        "source provenance and supporting evidence."
    ),
    ("landing.solutions", "feat_card4_tag"): "INTELLIGENCE",
    ("landing.solutions", "feat_card4_title"): "Intelligence Lab",
    ("landing.solutions", "feat_heading_html"): "Everything Needed For <span>Critical-Mineral Intelligence.</span>",
    ("landing.solutions", "feat_kicker"): "ONE INTELLIGENCE PLATFORM",
    ("landing.solutions", "heading_html"): "Explore the <span>knowledge behind critical minerals.</span>",
    ("landing.solutions", "intg_heading_html"): "Built on <span>real evidence sources.</span>",
    ("landing.solutions", "intg_kicker"): "DATA SOURCES",
    ("landing.solutions", "intg_note"): (
        "MineralIntel is designed to integrate verified public, research and patent "
        "sources with clear provenance."
    ),
    ("landing.solutions", "row2_body"): (
        "Explore scientific literature, technologies, research themes and "
        "institutions working across critical-mineral domains."
    ),
    ("landing.solutions", "row2_link"): "Explore Research",
    ("landing.solutions", "row2_title"): "Research Intelligence",
    ("landing.solutions", "row3_body"): (
        "Track Indian patent activity, inventions, applicants, inventors and "
        "technology areas relevant to critical minerals."
    ),
    ("landing.solutions", "row3_link"): "Explore Patents",
    ("landing.solutions", "row3_title"): "Patent Intelligence",
    ("landing.solutions", "row4_body"): (
        "Connect R&D projects, organizations, technologies and research programmes "
        "into a structured evidence layer."
    ),
    ("landing.solutions", "row4_link"): "Explore R&D Projects",
    ("landing.solutions", "row4_title"): "R&D Intelligence",
    # ---------- MARQUEE + LOGOS ----------
    ("landing.marquee", "avatars"): [],
    ("landing.marquee", "heading_html"): "Built for the people advancing <span>critical-mineral research.</span>",
    ("landing.logos", "items"): [
        {"name": "OpenAlex", "label": "Research Data"},
        {"name": "Crossref", "label": "Scholarly Metadata"},
        {"name": "Indian Patent Sources", "label": "Patent Intelligence"},
        {"name": "Government Sources", "label": "Public Data"},
        {"name": "Research Institutions", "label": "R&D Intelligence"},
    ],
    ("landing.integrations", "heading_html"): "Connect <span>research, patents and evidence.</span>",
    ("landing.integrations", "kicker"): "SOURCE ECOSYSTEM",
    # ---------- TESTIMONIALS + PRICING + FAQ ----------
    ("landing.testimonials", "heading_html"): "Designed around <span>evidence, traceability and research.</span>",
    ("landing.testimonials", "kicker"): "CORE PRINCIPLES",
    ("landing.testimonials", "quote1"): "A keyword match is evidence of mention — not proof of a fact.",
    ("landing.testimonials", "quote2"): "Every relationship should remain traceable to the evidence that supports it.",
    ("landing.testimonials", "quote3"): "Intelligence should connect sources rather than replace the underlying research.",
    ("landing.testimonials", "quote4"): "Potential patterns should remain reviewable instead of being presented as established facts.",
    ("landing.testimonials", "quote5"): "The goal is to make critical-mineral knowledge easier to discover, connect and investigate.",
    ("landing.pricing", "heading"): "Explore MineralIntel",
    ("landing.pricing", "kicker"): "PLATFORM ACCESS",
    ("landing.pricing", "plans"): [
        {
            "name": "Explore", "price": "Free",
            "description": "Explore the public intelligence platform.",
            "features": [
                "Search available records",
                "Explore minerals and technologies",
                "View source provenance",
                "Explore connected evidence",
            ],
            "cta": "Explore Platform",
        },
        {
            "name": "Research", "price": "Pilot",
            "description": "For research teams and institutional evaluation.",
            "features": [
                "Expanded research datasets",
                "Advanced analysis",
                "Evidence exploration",
                "Research workflows",
            ],
            "cta": "Request Access",
        },
        {
            "name": "Institution", "price": "Custom",
            "description": "For institutional deployment and collaboration.",
            "features": [
                "Institutional workflows",
                "Custom data sources",
                "Controlled access",
                "Deployment support",
            ],
            "cta": "Contact Us",
        },
    ],
    ("landing.pricing", "subheading"): "Access options can evolve as the platform and data ecosystem expand.",
    ("landing.pricing", "trial_note"): "Prototype and pilot access may depend on available data sources and institutional requirements.",
    ("landing.faq", "heading"): "Questions about MineralIntel",
    ("landing.faq", "items"): [
        {
            "question": "What is MineralIntel?",
            "answer": "MineralIntel is an evidence-backed intelligence platform designed to connect research papers, Indian patents, R&D projects, technologies, organizations and related evidence across the critical-mineral ecosystem.",
        },
        {
            "question": "What makes MineralIntel different from a normal search engine?",
            "answer": "MineralIntel is designed to connect records and entities across sources, allowing users to investigate relationships, trends and evidence rather than only retrieving individual documents.",
        },
        {
            "question": "Does MineralIntel generate AI answers?",
            "answer": "The intelligence layer can generate analysis from retrieved evidence, but generated conclusions are designed to remain grounded in and traceable to the underlying records.",
        },
        {
            "question": "Does a relationship automatically become a fact?",
            "answer": "No. A keyword match or similarity signal is not treated as proof. Candidate relationships can be reviewed against their supporting evidence.",
        },
        {
            "question": "What sources does MineralIntel use?",
            "answer": "The platform is designed to integrate scholarly literature, Indian patent information, R&D projects, government and institutional sources, subject to source availability, access permissions and data-provider requirements.",
        },
        {
            "question": "Can MineralIntel identify research gaps?",
            "answer": "It can surface areas with limited representation or potential overlap in the indexed evidence. Such signals are intended as research leads rather than definitive claims that no work exists.",
        },
        {
            "question": "Can the platform generate reports?",
            "answer": "The Intelligence Lab is designed to produce structured analytical outputs with supporting records and source references.",
        },
    ],
    ("landing.faq", "kicker"): "FREQUENTLY ASKED QUESTIONS",
    # ---------- CTA + FOOTER ----------
    ("landing.cta", "alt_links"): [
        {"label": "Explore Platform", "href": "/platform"},
        {"label": "View Data Sources", "href": "/sources"},
        {"label": "Watch Demo", "href": "#demo"},
    ],
    ("landing.cta", "button"): "Explore MineralIntel",
    ("landing.cta", "heading_html"): "Build a stronger understanding of <span>critical minerals.</span>",
    ("landing.cta", "trial_badge"): "Evidence → Knowledge → Intelligence",
    ("landing.footer", "col_company"): [
        {"label": "About MineralIntel", "href": "/about"},
        {"label": "Contact", "href": "/contact"},
    ],
    ("landing.footer", "col_legal"): [
        {"label": "Privacy", "href": "/privacy"},
        {"label": "Terms", "href": "/terms"},
        {"label": "Data Attribution", "href": "/attribution"},
    ],
    ("landing.footer", "col_platform"): [
        {"label": "Platform", "href": "/platform"},
        {"label": "Intelligence Lab", "href": "/intelligence-lab"},
        {"label": "Knowledge Graph", "href": "/knowledge-graph"},
        {"label": "Search", "href": "/search"},
    ],
    ("landing.footer", "col_resources"): [
        {"label": "Research Papers", "href": "/research"},
        {"label": "Indian Patents", "href": "/patents"},
        {"label": "R&D Projects", "href": "/projects"},
        {"label": "Data Sources", "href": "/sources"},
    ],
    ("landing.footer", "contact_email"): "contact@mineralintel.in",
    # contact_phone placeholder -> skipped.
    ("landing.footer", "copyright"): "© 2026 MineralIntel. All rights reserved.",
    ("landing.footer", "socials"): [{"name": "Instagram", "label": "Instagram"}, {"name": "LinkedIn", "label": "LinkedIn"}, {"name": "X", "label": "X"}, {"name": "YouTube", "label": "YouTube"}, {"name": "Facebook", "label": "Facebook"}],
    ("landing.footer", "tagline"): "Critical-mineral intelligence, grounded in evidence.",
    # ---------- LOGIN ----------
    ("login.water", "body"): "Access your MineralIntel workspace to explore evidence, research and connected intelligence.",
    ("login.water", "eyebrow"): "MINERAL INTELLIGENCE PLATFORM",
    ("login.water", "heading_html"): "Research deeper. <span>Connect the evidence.</span>",
    ("login.water", "pop1_b"): "Research Papers",
    ("login.water", "pop1_small"): "Scientific literature",
    ("login.water", "pop1_up"): "24K+ indexed records",
    ("login.water", "pop2_b"): "Indian Patents",
    ("login.water", "pop2_small"): "Patent intelligence",
    ("login.water", "pop3_b"): "Technologies",
    ("login.water", "pop3_small"): "Connected technical knowledge",
    ("login.water", "quote"): "Every insight should lead back to evidence.",
    ("login.water", "sign_html"): "New to MineralIntel? <span>Explore the platform.</span>",
    # pop*_img / quote_img placeholders -> skipped (existing images stay).
    ("login.form", "back_signin"): "Back to sign in",
    ("login.form", "create"): "Create your workspace",
    ("login.form", "email_label"): "Email address",
    ("login.form", "email_ph"): "you@example.com",
    ("login.form", "forgot"): "Forgot password?",
    ("login.form", "google_label"): "Continue with Google",
    ("login.form", "have_account"): "Already have an account?",
    ("login.form", "legal_html"): "By continuing, you agree to our <span>Terms</span> and <span>Privacy Policy</span>.",
    ("login.form", "meta_label"): "Account details",
    ("login.form", "name_label"): "Full name",
    ("login.form", "name_ph"): "Enter your full name",
    ("login.form", "new_label"): "New to MineralIntel?",
    ("login.form", "or_label"): "or",
    ("login.form", "password_label"): "Password",
    ("login.form", "password_ph"): "Enter your password",
    ("login.form", "remember"): "Remember me",
    ("login.form", "reset_body"): "Enter your email address and we will send you instructions to reset your password.",
    ("login.form", "reset_button"): "Send reset link",
    ("login.form", "reset_title"): "Reset your password",
    ("login.form", "signin_button"): "Sign in",
    ("login.form", "signin_title"): "Welcome back",
    ("login.form", "signup_button"): "Create account",
    ("login.form", "signup_title"): "Create your MineralIntel account",
    # ---------- ABOUT ----------
    ("about", "body"): (
        "MineralIntel is an evidence-backed intelligence platform designed to connect "
        "India's critical-mineral research, patents, R&D projects, technologies, "
        "organizations and related evidence into one searchable and traceable knowledge layer.\n\n"
        "The platform is built around a simple principle: intelligence should remain "
        "connected to the evidence that supports it.\n\n"
        "MineralIntel is being developed to help researchers, institutions, industry and "
        "relevant stakeholders discover information, investigate relationships, analyse "
        "emerging research directions and understand the critical-mineral technology "
        "ecosystem from a common intelligence surface."
    ),
    ("about", "heading"): "About MineralIntel",
}


def build_items() -> list[dict]:
    items: list[dict] = []
    for (section, key), value in CONTENT.items():
        if isinstance(value, (list, dict)):
            items.append({
                "section": section, "key": key,
                "value_type": "json", "json_value": value,
            })
        elif key.endswith("_html"):
            items.append({
                "section": section, "key": key,
                "value_type": "html", "text_value": value,
            })
        else:
            items.append({
                "section": section, "key": key,
                "value_type": "text", "text_value": value,
            })
    return items


def send_chunk(chunk: list[dict]) -> int:
    payload = jsonlib.dumps({"items": chunk}).encode()
    request = urllib.request.Request(
        BASE + "/api/v1/site-content/bulk",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = jsonlib.loads(response.read().decode())
    except OSError as exc:
        print(f"FAILED: backend not reachable at {BASE}: {exc}")
        raise SystemExit(1)
    return int(result.get("total", 0))


def main() -> int:
    items = build_items()
    print(f"seeding {len(items)} slots…")
    saved = 0
    for start in range(0, len(items), 150):
        saved += send_chunk(items[start:start + 150])
    print(f"saved {saved} slots across "
          f"{len({item['section'] for item in items})} sections")
    return 0


if __name__ == "__main__":
    sys.exit(main())
