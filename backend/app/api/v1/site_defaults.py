"""Compiled CMS defaults: verbatim copy from index.html / login.html.

Every text slot below is quoted character-for-character from the reference
files at the repo root (``index.html`` ~736 lines, ``login.html`` ~280
lines), so the first render with an empty ``site_contents`` table matches
those files 100%. Admin edits in ``/admin`` override these via the bulk
upsert; ``is_active=False`` on a stored row hides that slot.
"""

from __future__ import annotations

from typing import Any


def _slot(
    section: str,
    key: str,
    value_type: str = "text",
    text_value: str | None = None,
    json_value: dict[str, Any] | None = None,
    image_url: str | None = None,
    sort_order: int = 0,
) -> dict[str, Any]:
    return {
        "id": None,
        "section": section,
        "key": key,
        "value_type": value_type,
        "text_value": text_value,
        "json_value": json_value,
        "image_url": image_url,
        "sort_order": sort_order,
        "is_active": True,
    }


DEFAULT_CONTENT: dict[str, dict[str, dict[str, Any]]] = {
    "landing.nav": {
        "brand": _slot("landing.nav", "brand", text_value="MineralIntel"),
        "tagline": _slot(
            "landing.nav", "tagline",
            text_value="KNOWLEDGE FOR A SECURE TOMORROW",
        ),
        "link_platform": _slot("landing.nav", "link_platform", text_value="Platform"),
        "link_lab": _slot("landing.nav", "link_lab", text_value="Intelligence Lab"),
        "link_sources": _slot("landing.nav", "link_sources", text_value="Data Sources"),
        "link_resources": _slot("landing.nav", "link_resources", text_value="Resources"),
        "link_about": _slot("landing.nav", "link_about", text_value="About"),
        "signin_label": _slot("landing.nav", "signin_label", text_value="Sign in"),
        "demo_label": _slot("landing.nav", "demo_label", text_value="Request demo"),
        # Legacy keys kept so older admin rows still resolve.
        "link_features": _slot("landing.nav", "link_features", text_value="Platform"),
        "link_solutions": _slot("landing.nav", "link_solutions", text_value="Intelligence Lab"),
        "link_pricing": _slot("landing.nav", "link_pricing", text_value="Data Sources"),
    },
    "landing.hero": {
        "title_line1": _slot(
            "landing.hero", "title_line1",
            text_value="Discover, connect, and understand",
        ),
        "title_line2": _slot(
            "landing.hero", "title_line2",
            text_value="critical-mineral intelligence",
        ),
        "title_html": _slot(
            "landing.hero", "title_html", value_type="html",
            text_value="Discover, connect, and understand "
            "<span>critical-mineral intelligence</span>",
        ),
        "subtitle": _slot(
            "landing.hero", "subtitle",
            text_value="Evidence-backed intelligence connecting Indian patents, "
            "research papers, R&D projects, technologies, organisations, "
            "and mineral-sector data \u2014 with every insight traceable to its source.",
        ),
        "cta_primary": _slot("landing.hero", "cta_primary", text_value="Explore MineralIntel \u2192"),
        "video_url": _slot(
            "landing.hero", "video_url", text_value="/brand/main.mp4",
        ),
        "check_icon": _slot("landing.hero", "check_icon", text_value="✓"),
        # index.html hero slots (admin-editable; same layout/behaviour).
        "sticky": _slot(
            "landing.hero", "sticky",
            text_value="Research brief\nLithium extraction\n•  24 linked sources\n•  6 emerging techniques",
        ),
        "rem_title": _slot("landing.hero", "rem_title", text_value="Research brief"),
        "rem_meet_label": _slot("landing.hero", "rem_meet_label", text_value="Lithium extraction"),
        "rem_meet_title": _slot("landing.hero", "rem_meet_title", text_value="24 linked sources"),
        "rem_meet_sub": _slot("landing.hero", "rem_meet_sub", text_value="6 emerging techniques"),
        "rem_time_label": _slot("landing.hero", "rem_time_label", text_value="Updated"),
        "rem_time_pill": _slot("landing.hero", "rem_time_pill", text_value="Today, 13:24"),
        "pop_counter": _slot("landing.hero", "pop_counter", text_value="3 new today"),
        "pop_f1": _slot("landing.hero", "pop_f1", text_value="Patent WO2024/123456"),
        "pop_f2": _slot("landing.hero", "pop_f2", text_value="Research paper found"),
        "pop_f3": _slot("landing.hero", "pop_f3", text_value="CSIR project linked"),
        "pop_f4": _slot("landing.hero", "pop_f4", text_value="All sources synced"),
        "tasks_title": _slot("landing.hero", "tasks_title", text_value="New evidence"),
        "task1": _slot("landing.hero", "task1", text_value="Patent"),
        "task1_file1": _slot("landing.hero", "task1_file1", text_value="WO2024/123456"),
        "task1_file2": _slot("landing.hero", "task1_file2", text_value="New"),
        "task2": _slot("landing.hero", "task2", text_value="Research paper"),
        "task2_file1": _slot("landing.hero", "task2_file1", text_value="Lithium recovery technique"),
        "task2_file2": _slot("landing.hero", "task2_file2", text_value="New"),
        "task3": _slot("landing.hero", "task3", text_value="R&D project"),
        "task3_file1": _slot("landing.hero", "task3_file1", text_value="CSIR - Sustainable Li extraction"),
        "task3_file2": _slot("landing.hero", "task3_file2", text_value="New"),
        "integ_counter": _slot("landing.hero", "integ_counter", text_value="Evidence live"),
        "integ_f1": _slot("landing.hero", "integ_f1", text_value="Patent record synced"),
        "integ_f2": _slot("landing.hero", "integ_f2", text_value="Paper evidence linked"),
        "integ_f3": _slot("landing.hero", "integ_f3", text_value="R&D project tracked"),
        "integ_f4": _slot("landing.hero", "integ_f4", text_value="Sources auto-sync on"),
        "integ_title": _slot("landing.hero", "integ_title", text_value="Connected sources"),
    },
    "landing.marquee": {
        "avatars": _slot(
            "landing.marquee", "avatars", value_type="json",
            json_value={"images": [
                "./176133035424885377.jpg",
                "./27162403997614122.jpg",
                "./208435974.jpg",
                "./291855578.jpg",
                "./258561037.jpg",
                "./1263594624.jpg",
                "./830660158.jpg",
                "./1041071493.jpg",
                "./1467315970.jpg",
            ]},
        ),
        "heading_html": _slot(
            "landing.marquee", "heading_html", value_type="html",
            text_value="Get more done, beautifully. Loved by 1000+ top companies.",
        ),
    },
    "landing.showcase": {
        "heading": _slot("landing.showcase", "heading", text_value="See what's growing."),
        "subheading": _slot(
            "landing.showcase", "subheading",
            text_value="Track conversations, leads, content performance, "
            "and your Instagram growth in one place.",
        ),
        "step1_title": _slot(
            "landing.showcase", "step1_title",
            text_value="Connect your Instagram. Start in minutes.",
        ),
        "step1_body": _slot(
            "landing.showcase", "step1_body",
            text_value="Connect your professional Instagram account through Meta "
            "and bring your content, conversations and audience into MineralIntel.",
        ),
        "step2_title": _slot(
            "landing.showcase", "step2_title",
            text_value="Turn interactions into conversations.",
        ),
        "step2_body": _slot(
            "landing.showcase", "step2_body",
            text_value="Create powerful Instagram automations for comments, DMs "
            "and story replies without complicated workflows.",
        ),
        "step3_title": _slot(
            "landing.showcase", "step3_title", text_value="See what's growing.",
        ),
        "step3_body": _slot(
            "landing.showcase", "step3_body",
            text_value="Understand which content, conversations and automations "
            "are generating real engagement, leads and conversions.",
        ),
    },
    "landing.solutions": {
        "eyebrow": _slot("landing.solutions", "eyebrow", text_value="Solutions"),
        "heading_html": _slot(
            "landing.solutions", "heading_html", value_type="html",
            text_value="An all-in-one productivity app — your projects, goals, and calendars, "
            "beautifully organized in one place.",
        ),
        "chip_calendar": _slot("landing.solutions", "chip_calendar", text_value="Calendar"),
        "chip_subtasks": _slot("landing.solutions", "chip_subtasks", text_value="Subtasks"),
        "chip_recurring": _slot(
            "landing.solutions", "chip_recurring", text_value="Recurring"
        ),
        "chip_priorities": _slot(
            "landing.solutions", "chip_priorities", text_value="Priorities"
        ),
        "card1_tag": _slot("landing.solutions", "card1_tag", text_value="Tasks"),
        "card1_title": _slot(
            "landing.solutions", "card1_title",
            text_value="Keep every task on track, from kickoff to delivery.",
        ),
        "card1_link": _slot("landing.solutions", "card1_link", text_value="Try it out"),
        "card2_tag": _slot("landing.solutions", "card2_tag", text_value="Reminders"),
        "card2_title": _slot(
            "landing.solutions", "card2_title",
            text_value="Set it once — MineralIntel reminds you right on time.",
        ),
        "card2_link": _slot("landing.solutions", "card2_link", text_value="Try it out"),
        "card3_tag": _slot("landing.solutions", "card3_tag", text_value="Calendar"),
        "card3_title": _slot(
            "landing.solutions", "card3_title",
            text_value="See your day clearly — tasks, events and goals in one view.",
        ),
        "row2_title": _slot(
            "landing.solutions", "row2_title",
            text_value="You and your team in one place.",
        ),
        "row2_body": _slot(
            "landing.solutions", "row2_body",
            text_value="Collaborate with your team in real time and move projects forward "
            "faster — assign tasks, share updates, and hit every deadline together.",
        ),
        "row2_link": _slot("landing.solutions", "row2_link", text_value="Start free"),
        "row3_title": _slot(
            "landing.solutions", "row3_title",
            text_value="Bring your team into one shared workspace.",
        ),
        "row3_body": _slot(
            "landing.solutions", "row3_body",
            text_value="Invite members and collaborate instantly — assign tasks, share "
            "updates, and ship work together.",
        ),
        "row3_link": _slot(
            "landing.solutions", "row3_link", text_value="Invite your team"
        ),
        "row4_title": _slot(
            "landing.solutions", "row4_title",
            text_value="Kick off with ready-made templates.",
        ),
        "row4_body": _slot(
            "landing.solutions", "row4_body",
            text_value="Kick off with ready-made templates, set milestones, and watch "
            "progress roll in — no setup marathons.",
        ),
        "row4_link": _slot(
            "landing.solutions", "row4_link",
            text_value="Track, plan, and ship — together.",
        ),
        "band_kicker": _slot(
            "landing.solutions", "band_kicker", text_value="MineralIntel in action"
        ),
        "band_heading_html": _slot(
            "landing.solutions", "band_heading_html", value_type="html",
            text_value="Whiteboards you can draw, write, and react on — "
            "<span>in real time!</span>",
        ),
        "feat_card1_tag": _slot(
            "landing.solutions", "feat_card1_tag", text_value="Ideal for"
        ),
        "feat_card1_title": _slot(
            "landing.solutions", "feat_card1_title", text_value="Manage"
        ),
        "feat_card1_body": _slot(
            "landing.solutions", "feat_card1_body", text_value="Companies"
        ),
        "feat_card2_tag": _slot(
            "landing.solutions", "feat_card2_tag", text_value="Templates"
        ),
        "feat_card2_title": _slot(
            "landing.solutions", "feat_card2_title",
            text_value="Templates that do the heavy lifting.",
        ),
        "feat_card2_body": _slot(
            "landing.solutions", "feat_card2_body",
            text_value="Start from beautiful templates or build your own.",
        ),
        "band_body": _slot(
            "landing.solutions", "band_body",
            text_value="Plan visually — ideate on a shared canvas, turn sticky notes into "
            "tasks, and keep every brainstorm beautifully organized.",
        ),
        "feat_kicker": _slot(
            "landing.solutions", "feat_kicker", text_value="Productivity"
        ),
        "feat_heading_html": _slot(
            "landing.solutions", "feat_heading_html", value_type="html",
            text_value="Tasks that practically <span>manage themselves.</span>",
        ),
        "feat_body": _slot(
            "landing.solutions", "feat_body",
            text_value="MineralIntel keeps every task perfectly organized with powerful "
            "automation — priorities, reminders, and progress, all handled for you.",
        ),
        "feat_card3_tag": _slot(
            "landing.solutions", "feat_card3_tag", text_value="No paper"
        ),
        "feat_card3_title": _slot(
            "landing.solutions", "feat_card3_title", text_value="Organize anything"
        ),
        "feat_card3_body": _slot(
            "landing.solutions", "feat_card3_body",
            text_value="Tasks, docs, sprints, and more — customize your workflow with "
            "views that fit how your team works.",
        ),
        "feat_card4_tag": _slot(
            "landing.solutions", "feat_card4_tag", text_value="Automations"
        ),
        "feat_card4_title": _slot(
            "landing.solutions", "feat_card4_title",
            text_value="Automations that save the day.",
        ),
        "feat_card4_body": _slot(
            "landing.solutions", "feat_card4_body",
            text_value="Let rules handle the busywork — auto-assign, update statuses, and "
            "keep your boards fresh without lifting a finger.",
        ),
        "auto_heading_html": _slot(
            "landing.solutions", "auto_heading_html", value_type="html",
            text_value="Automate the busywork. <span>Keep the momentum.</span>",
        ),
        "auto_body": _slot(
            "landing.solutions", "auto_body",
            text_value="Let rules handle the busywork — auto-assign, update statuses, and "
            "keep your boards fresh without lifting a finger.",
        ),
        "auto_link1": _slot("landing.solutions", "auto_link1", text_value="Start free"),
        "auto_link2": _slot(
            "landing.solutions", "auto_link2", text_value="Automations"
        ),
        "intg_kicker": _slot(
            "landing.solutions", "intg_kicker", text_value="Integrations"
        ),
        "intg_heading_html": _slot(
            "landing.solutions", "intg_heading_html", value_type="html",
            text_value="Connect the tools <span>you already use</span>",
        ),
        "intg_note": _slot(
            "landing.solutions", "intg_note",
            text_value="Explore the full library — 100+ integrations ready to connect.",
        ),
    },
    "landing.logos": {
        "items": _slot(
            "landing.logos", "items", value_type="json",
            json_value={
                "logos": [
                    "/brand/google-scholar.jpg",
                    "/brand/google-patents.png",
                    "/brand/lens.png",
                    "/brand/derwent.jpg",
                    "/brand/openalex.png",
                    "/brand/pubmed.webp",
                    "/brand/cordis.jpg",
                    "/brand/shodhganga.jpg",
                ]
            },
        ),
    },
    "landing.integrations": {
        "chips": _slot(
            "landing.integrations", "chips", value_type="json",
            json_value={"chips": [
                "g.png Google",
                "dribbble.png Dribbble",
                "linear.png Linear",
            ]},
        ),
    },
    "landing.testimonials": {
        "kicker": _slot(
            "landing.testimonials", "kicker",
            text_value="What teams say about MineralIntel",
        ),
        "heading_html": _slot(
            "landing.testimonials", "heading_html", value_type="html",
            text_value="Real stories from teams <span>shipping faster with MineralIntel.</span>",
        ),
        "items": _slot(
            "landing.testimonials", "items", value_type="json",
            json_value={"items": [
                {
                    "quote": "MineralIntel keeps our content, conversations and growth in one "
                    "place. The automations alone save us hours every week.",
                    "avatar": "SM", "name": "Sarah Mitchell", "role": "Marketing Lead",
                },
                {
                    "quote": "Setup took minutes, and the pinned analytics finally show "
                    "which content drives real engagement.",
                    "avatar": "DK", "name": "David Kim", "role": "Growth Manager",
                },
                {
                    "quote": "From comments to DMs to story replies — every interaction "
                    "becomes a conversation without extra workflows.",
                    "avatar": "PL", "name": "Priya Sharma", "role": "Content Strategist",
                },
            ]},
        ),
        "logos": _slot(
            "landing.testimonials", "logos", value_type="json",
            json_value={"logos": [
                "Google", "Dribbble", "Linear", "Sana", "Krea",
            ]},
        ),
    },
    "landing.pricing": {
        "kicker": _slot("landing.pricing", "kicker", text_value="Pricing"),
        "heading": _slot(
            "landing.pricing", "heading", text_value="Simple, transparent pricing"
        ),
        "subheading": _slot(
            "landing.pricing", "subheading",
            text_value="Start free, upgrade when your team grows. No hidden fees.",
        ),
        "trial_note": _slot(
            "landing.pricing", "trial_note",
            text_value="Free 14-day trial · No credit card required",
        ),
        "plans": _slot(
            "landing.pricing", "plans", value_type="json",
            json_value={
                "plans": [
                    {
                        "name": "Starter", "price": "$9", "per": "/user/mo",
                        "cta": "Start free",
                        "features": [
                            "Up to 5 projects",
                            "Basic automations",
                            "1GB storage",
                        ],
                    },
                    {
                        "name": "Pro", "price": "$19", "per": "/user/mo",
                        "cta": "Try MineralIntel free",
                        "badge": "Most popular",
                        "features": [
                            "Unlimited projects",
                            "Advanced automations",
                            "Whiteboards + templates",
                            "10GB storage",
                        ],
                    },
                    {
                        "name": "Business", "price": "$49", "per": "/user/mo",
                        "cta": "Get demo",
                        "features": [
                            "Everything in Pro",
                            "SSO + audit logs",
                            "Dedicated support",
                            "Unlimited storage",
                        ],
                    },
                ]
            },
        ),
    },
    "landing.faq": {
        "kicker": _slot(
            "landing.faq", "kicker", text_value="Frequently asked questions"
        ),
        "heading": _slot(
            "landing.faq", "heading", text_value="Everything you need to know"
        ),
        "items": _slot(
            "landing.faq", "items", value_type="json",
            json_value={"items": [
                {
                    "q": "How does the free trial work?",
                    "a": "Every plan starts with a free 14-day trial — no credit card "
                    "required. Invite your team, connect your tools, and upgrade only "
                    "when you're ready.",
                },
                {
                    "q": "Can I change plans later?",
                    "a": "Yes. Upgrade, downgrade, or cancel at any time from billing "
                    "settings. Changes apply at the next billing cycle with no hidden fees.",
                },
                {
                    "q": "Is my data secure?",
                    "a": "Your data is encrypted in transit and at rest. Team workspaces "
                    "include role-based permissions, and Business plans add SSO and "
                    "audit logs.",
                },
                {
                    "q": "Do you offer discounts for startups or education?",
                    "a": "Yes — startups, nonprofits, and classrooms get discounted "
                    "pricing. Contact sales with your details and we'll set you up.",
                },
            ]},
        ),
    },
    "landing.cta": {
        "heading_html": _slot(
            "landing.cta", "heading_html", value_type="html",
            text_value="Bring your team. <span>We'll handle the busywork.</span>",
        ),
        "trial_badge": _slot(
            "landing.cta", "trial_badge", text_value="Free 14-day trial"
        ),
        "button": _slot("landing.cta", "button", text_value="Try MineralIntel free"),
        "alt_links": _slot(
            "landing.cta", "alt_links", value_type="json",
            json_value={"links": ["Changelog", "Pricing", "Status"]},
        ),
    },
    "landing.footer": {
        "tagline": _slot(
            "landing.footer", "tagline",
            text_value="MineralIntel keeps your whole crew moving — every task, reminder, "
            "and deadline in one calm place.",
        ),
        "socials": _slot(
            "landing.footer", "socials", value_type="json",
            json_value={"socials": [
                {"img": "facebook.png", "alt": "Facebook"},
                {"img": "x.png", "alt": "X"},
                {"img": "ig.png", "alt": "Instagram"},
                {"img": "tiktok.png", "alt": "TikTok"},
                {"img": "yt.png", "alt": "YouTube"},
            ]},
        ),
        "copyright": _slot(
            "landing.footer", "copyright",
            text_value="© 2025 MineralIntel · All rights reserved.",
        ),
        "contact_email": _slot(
            "landing.footer", "contact_email", text_value="contact@mineralintel.example"
        ),
        "contact_phone": _slot(
            "landing.footer", "contact_phone", text_value="+1 (555) 000-1111"
        ),
        "col_platform": _slot(
            "landing.footer", "col_platform", value_type="json",
            json_value={"title": "Platform", "links": [
                "Features", "Automations", "Integrations", "Changelog", "Pricing",
            ]},
        ),
        "col_company": _slot(
            "landing.footer", "col_company", value_type="json",
            json_value={"title": "Company", "links": [
                "About", "Careers", "Blog", "Press", "Contact",
            ]},
        ),
        "col_resources": _slot(
            "landing.footer", "col_resources", value_type="json",
            json_value={"title": "Resources", "links": [
                "Help Center", "Community", "Templates", "Webinars", "Status",
            ]},
        ),
        "col_legal": _slot(
            "landing.footer", "col_legal", value_type="json",
            json_value={"title": "Legal", "links": [
                "Privacy Policy", "Terms of Service", "Security", "DPA",
            ]},
        ),
    },
    "login.water": {
        "eyebrow": _slot("login.water", "eyebrow", text_value="MINERAL INTELLIGENCE PLATFORM"),
        "heading_html": _slot(
            "login.water", "heading_html", value_type="html",
            text_value="Research deeper. <span>Connect the evidence.</span>",
        ),
        "body": _slot(
            "login.water", "body",
            text_value="Access your MineralIntel workspace to explore evidence, research "
            "and connected intelligence.",
        ),
        "sign_html": _slot(
            "login.water", "sign_html", value_type="html",
            text_value="New to MineralIntel? <span>Explore the platform.</span>",
        ),
        "quote": _slot(
            "login.water", "quote",
            text_value="Every insight should lead back to evidence.",
        ),
        "quote_img": _slot(
            "login.water", "quote_img", value_type="image",
            image_url="./images.jpg",
        ),
        "pop1_up": _slot("login.water", "pop1_up", text_value="24K+ indexed records"),
        "pop1_b": _slot("login.water", "pop1_b", text_value="Research Papers"),
        "pop1_small": _slot("login.water", "pop1_small", text_value="Scientific literature"),
        "pop1_img": _slot(
            "login.water", "pop1_img", value_type="image", image_url="./g.png"
        ),
        "pop2_b": _slot("login.water", "pop2_b", text_value="Indian Patents"),
        "pop2_small": _slot(
            "login.water", "pop2_small", text_value="Patent intelligence"
        ),
        "pop2_img": _slot(
            "login.water", "pop2_img", value_type="image",
            image_url="./dribbble.png",
        ),
        "pop3_b": _slot("login.water", "pop3_b", text_value="Technologies"),
        "pop3_small": _slot(
            "login.water", "pop3_small", text_value="Connected technical knowledge"
        ),
        "pop3_img": _slot(
            "login.water", "pop3_img", value_type="image",
            image_url="./linear.png",
        ),
    },
    "login.form": {
        "signin_title": _slot(
            "login.form", "signin_title", text_value="Welcome back"
        ),
        "google_label": _slot(
            "login.form", "google_label", text_value="Continue with Google"
        ),
        "meta_label": _slot(
            "login.form", "meta_label", text_value="Account details"
        ),
        "or_label": _slot(
            "login.form", "or_label", text_value="or"
        ),
        "email_label": _slot("login.form", "email_label", text_value="Email address"),
        "email_ph": _slot(
            "login.form", "email_ph", text_value="you@example.com"
        ),
        "password_label": _slot(
            "login.form", "password_label", text_value="Password"
        ),
        "password_ph": _slot(
            "login.form", "password_ph", text_value="Enter your password"
        ),
        "forgot": _slot(
            "login.form", "forgot", text_value="Forgot password?"
        ),
        "signin_button": _slot(
            "login.form", "signin_button", text_value="Sign in"
        ),
        "remember": _slot(
            "login.form", "remember", text_value="Remember me"
        ),
        "new_label": _slot(
            "login.form", "new_label", text_value="New to MineralIntel?"
        ),
        "create": _slot(
            "login.form", "create", text_value="Create your workspace"
        ),
        "signup_title": _slot(
            "login.form", "signup_title", text_value="Create your MineralIntel account."
        ),
        "name_label": _slot(
            "login.form", "name_label", text_value="Full name"
        ),
        "name_ph": _slot(
            "login.form", "name_ph", text_value="Enter your full name"
        ),
        "signup_button": _slot(
            "login.form", "signup_button", text_value="Create account"
        ),
        "have_account": _slot(
            "login.form", "have_account", text_value="Already have an account?"
        ),
        "back_signin": _slot(
            "login.form", "back_signin", text_value="Back to sign in"
        ),
        "reset_title": _slot(
            "login.form", "reset_title", text_value="Reset your password"
        ),
        "reset_body": _slot(
            "login.form", "reset_body",
            text_value="Enter your email address and we will send you instructions to reset your password.",
        ),
        "reset_button": _slot(
            "login.form", "reset_button", text_value="Send reset link"
        ),
        "legal_html": _slot(
            "login.form", "legal_html", value_type="html",
            text_value="By continuing, you agree to our <span>Terms</span> and "
            "<span>Privacy Policy</span>.",
        ),
    },
    "landing.process": {
        "heading": _slot("landing.process", "heading", text_value="See what's growing."),
        "subheading": _slot(
            "landing.process", "subheading",
            text_value="Track conversations, leads, content performance, and your Instagram growth in one place.",
        ),
        "step1_pill": _slot("landing.process", "step1_pill", text_value="01 — Connect & Set Up"),
        "step1_title": _slot("landing.process", "step1_title", text_value="Connect your Instagram. Start in minutes."),
        "step1_body": _slot(
            "landing.process", "step1_body",
            text_value="Connect your professional Instagram account through Meta and bring your content, conversations and audience into MineralIntel.",
        ),
        "step1_stat_b": _slot("landing.process", "step1_stat_b", text_value="More than 25%"),
        "step1_stat": _slot(
            "landing.process", "step1_stat",
            text_value="of our early users see higher engagement within the first week of setup.",
        ),
        "step2_pill": _slot("landing.process", "step2_pill", text_value="02 — Automate Engagement"),
        "step2_title": _slot("landing.process", "step2_title", text_value="Turn interactions into conversations."),
        "step2_body": _slot(
            "landing.process", "step2_body",
            text_value="Create powerful Instagram automations for comments, DMs and story replies without complicated workflows.",
        ),
        "step2_stat_b": _slot("landing.process", "step2_stat_b", text_value="80%"),
        "step2_stat": _slot(
            "landing.process", "step2_stat",
            text_value="of our users automate their first workflow within 10 minutes.",
        ),
        "step3_pill": _slot("landing.process", "step3_pill", text_value="03 — Track Results"),
        "step3_title": _slot("landing.process", "step3_title", text_value="See what's growing."),
        "step3_body": _slot(
            "landing.process", "step3_body",
            text_value="Understand which content, conversations and automations are generating real engagement, leads and conversions.",
        ),
        "step3_stat_b": _slot("landing.process", "step3_stat_b", text_value="3x"),
        "step3_stat": _slot(
            "landing.process", "step3_stat",
            text_value="more qualified leads on average after using MineralIntel.",
        ),
        "card1_img": _slot("landing.process", "card1_img", value_type="image", image_url="/brand/1 im.png"),
        "card2_img": _slot("landing.process", "card2_img", value_type="image", image_url="/brand/2im.png"),
        "card3_img": _slot("landing.process", "card3_img", value_type="image", image_url="/brand/3im.png"),
    },
    "landing.features": {
        "kicker": _slot("landing.features", "kicker", text_value="Features"),
        "heading": _slot("landing.features", "heading", text_value="Keep everything in one place"),
        "subheading": _slot(
            "landing.features", "subheading",
            text_value="Manage your Instagram growth, automations, leads and analytics",
        ),
        "subheading2": _slot(
            "landing.features", "subheading2",
            text_value="all from a single, powerful dashboard.",
        ),
        "card1_title": _slot("landing.features", "card1_title", text_value="Manage Everything Easily"),
        "card1_body": _slot(
            "landing.features", "card1_body",
            text_value="Control your inbox, automations, contacts and campaigns all in one clean workspace.",
        ),
        "card2_title": _slot("landing.features", "card2_title", text_value="Automate Conversations"),
        "card2_body": _slot(
            "landing.features", "card2_body",
            text_value="Auto-reply to DMs, comments and story replies. Turn conversations into customers 24/7.",
        ),
        "track_title": _slot("landing.features", "track_title", text_value="Track Growth & Performance"),
        "track_body": _slot(
            "landing.features", "track_body",
            text_value="Get a complete view of your Instagram growth, leads and revenue.",
        ),
        "card4_title": _slot("landing.features", "card4_title", text_value="Customizable"),
        "card4_title2": _slot("landing.features", "card4_title2", text_value="Automations"),
        "card4_body": _slot(
            "landing.features", "card4_body",
            text_value="Use ready templates or build your own workflows. Tailor everything to your brand.",
        ),
        "more_note": _slot("landing.features", "more_note", text_value="and a lot more features..."),
    },
    "landing.integrations": {
        "kicker": _slot("landing.integrations", "kicker", text_value="Integrations"),
        "heading_html": _slot(
            "landing.integrations", "heading_html", value_type="html",
            text_value="Connect integrations<br>you use every day",
        ),
    },
    "landing.testimonials": {
        "kicker": _slot("landing.testimonials", "kicker", text_value="Testimonials"),
        "heading_html": _slot(
            "landing.testimonials", "heading_html", value_type="html",
            text_value='Creators and businesses<br>just like you are already using '
            '<span style="color:var(--blue)">MineralIntel</span>',
        ),
        "quote1": _slot(
            "landing.testimonials", "quote1",
            text_value="MineralIntel has completely changed how I manage my Instagram. "
            "My DMs, comments and leads are now automated, so I can focus on creating content.",
        ),
        "quote2": _slot(
            "landing.testimonials", "quote2",
            text_value="An essential tool for anyone looking to grow on Instagram. "
            "The automations save me hours every week.",
        ),
        "quote3": _slot(
            "landing.testimonials", "quote3",
            text_value="The lead capture and DM automation features are incredible. "
            "We've seen a 3x increase in qualified leads since using MineralIntel.",
        ),
        "quote4": _slot(
            "landing.testimonials", "quote4",
            text_value="I love how easy it is to set up automations. MineralIntel handles my DMs, "
            "story replies and follow-ups perfectly. Total game changer!",
        ),
        "quote5": _slot(
            "landing.testimonials", "quote5",
            text_value="The analytics give me a clear overview of what's working. "
            "I can track conversations, leads and sales all in one place. Highly recommend!",
        ),
    },
    "about": {
        "heading": _slot("about", "heading", text_value="About MineralIntel"),
        "body": _slot(
            "about", "body",
            text_value="MineralIntel is an evidence-backed intelligence platform designed "
            "to connect India's critical-mineral research, patents, R&D projects, "
            "technologies, organizations and related evidence into one searchable and "
            "traceable knowledge layer.\n\nThe platform is built around a simple "
            "principle: intelligence should remain connected to the evidence that "
            "supports it.\n\nMineralIntel is being developed to help researchers, "
            "institutions, industry and relevant stakeholders discover information, "
            "investigate relationships, analyse emerging research directions and "
            "understand the critical-mineral technology ecosystem from a common "
            "intelligence surface.",
        ),
        "hero_image": _slot(
            "about", "hero_image", value_type="image", image_url="/brand/minerals.jpg",
        ),
    },
}
