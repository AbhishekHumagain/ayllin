"""Pure, deterministic vacancy matching policy. No IO or framework dependencies."""

import re


def contains(text, phrase):
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text, re.I) is not None


def vacancy_email(subject, sender="", snippet=""):
    text = (subject + " " + snippet).lower()
    if re.search(
        r"thanks for applying|thank you for (your )?application|application (received|status|update)|verification code|security alert|reacted to|popular in your network|create account",
        subject,
        re.I,
    ):
        return False
    if re.search(r"friday flyday|flight|travel deals|cash back|gift card|credit card", text):
        return False
    if re.search(
        r"\b(jobs?|vacanc(?:y|ies)|hiring|recruiting|career opportunities)\b", subject, re.I
    ):
        return True
    # "Opportunity" alone is insufficient: require a role or explicit recruiting context.
    return bool(
        re.search(r"opportunit|role", subject, re.I)
        and re.search(r"engineer|developer|scientist|analyst|remote|hiring|recruit", text)
    )


def primary_text(email):
    if email.get("primary_excerpt"):
        return (email.get("role_title", "") + " " + email["primary_excerpt"]).lower()
    detail = email.get("detail") or email.get("snippet") or ""
    # Do not boost the primary role using a secondary job in a combined promotion.
    detail = re.split(
        r"Similar Opportunities:|Explore 100\+|Regards,|Unsubscribe", detail, flags=re.I
    )[0]
    if "Role Overview" not in detail:
        detail = detail[:1800]
    return (email["subject"] + " " + detail).lower()


def evaluate(email, profile):
    text = primary_text(email)
    subject = email["subject"].lower()
    score, reasons, gaps = 0, [], list(email.get("review_gaps", []))
    skills = [skill for skill in profile.get("skills", []) if contains(text, skill)]
    # A role family is one piece of evidence, not multiple overlapping keyword bonuses.
    families = [
        (
            r"data (analytics|analyst|engineer)|analytics engineer|business intelligence|power bi",
            30,
            "Data/analytics role aligns with your latest resume",
        ),
        (r"\.net|c#|asp\.net", 28, ".NET/C# aligns with your enterprise backend experience"),
        (
            r"back.?end|full.?stack",
            24,
            "Backend/full-stack work aligns with your software projects",
        ),
        (
            r"software engineer|software developer|\bswe\b",
            18,
            "Software engineering aligns with your documented experience",
        ),
        (
            r"technical lead|solution architect|integration architect",
            16,
            "Technical leadership relates to your team-lead background",
        ),
        (r"business analyst", 12, "Some overlap with analytics and stakeholder reporting"),
    ]
    for pattern, points, reason in families:
        if re.search(pattern, text):
            score += points
            reasons.append(reason)
            break
    if skills:
        score += min(24, len(skills) * 4)
        reasons.append("Documented skill overlap: " + ", ".join(skills[:8]))
    if (
        re.search(
            r"performance optim|debug|data model|databases|apis|pipelines|infrastructure", text
        )
        and score
    ):
        score += 8
        reasons.append("Overlap with API, data, debugging, or performance work in your resumes")
    if re.search(r"senior|\bsr\.|technical lead", text) and score:
        score += 5
        reasons.append("Senior/lead scope is consistent with your software experience")
    if "intern" in subject or re.search(r"\bjunior\b", subject):
        score -= 8
        gaps.append(
            "Intern/junior targeting may underuse your experience; desired level is unconfirmed"
        )
    digest = bool(
        re.search(r"jobs (in|posted)|latest .*jobs|new jobs|career opportunities", subject)
    )
    if digest:
        score = min(score, 28)
        gaps.append(
            "Mixed digest: matching a subject or one listed role does not match every vacancy"
        )
    for keyword, label in [
        ("cuda", "CUDA"),
        ("webgpu", "WebGPU"),
        ("glsl", "GLSL"),
        ("c++", "C++"),
        ("natural sweetener", "natural-product science"),
        ("preference data", "preference-data/rubric specialization"),
    ]:
        if contains(text, keyword) and not any(
            contains(skill, keyword) for skill in profile.get("skills", [])
        ):
            score -= 8
            gaps.append(label + " is requested but not documented in the supplied resumes")
    if re.search(r"principal|director|professor|mechanical design", text):
        score -= 5
        gaps.append("Specialized or higher-level requirements need individual review")
    if score <= 0:
        reasons.append("Little direct role or skill evidence in the available email text")
    score = max(0, min(80, score))
    evidence = "selected email body reviewed" if email.get("detail") else "subject/snippet only"
    return dict(
        email,
        relevance_score=score,
        match_band="Higher overlap"
        if score >= 40
        else ("Some overlap" if score >= 18 else "Low/unclear overlap"),
        reasons=reasons,
        gaps=gaps,
        evidence=evidence,
        caution="Relevance heuristic, not a qualification probability. Opening status, employer legitimacy, availability, and eligibility are unverified.",
    )
