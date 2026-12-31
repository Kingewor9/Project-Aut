"""
Prompt builder — constructs structured AI instructions from Channel Brain data.

The prompt is assembled dynamically from the channel's configured DNA.
A simple configuration → a sophisticated, context-rich AI prompt.
"""
from __future__ import annotations

from app.services.ai.base import GenerationRequest


def build_style_analysis_prompt(
    channel_name: str,
    sample_posts: list[str],
    channel_purpose: str = "telegram_marketing",
) -> str:
        """Build a strict analysis prompt that turns examples into editable Writing DNA."""
        examples = "\n\n".join(
                f"--- SAMPLE POST {index} ---\n{post.strip()}"
                for index, post in enumerate(sample_posts, start=1)
        )
        subject = (
            "Analyze these email campaigns as an email-copywriting style analyst. "
            "Pay particular attention to subject-line patterns, preview text, email openings, "
            "body structure, persuasion, and calls to action."
            if channel_purpose == "email_marketing"
            else "Analyze the author's writing from the sample posts below."
        )
        writing_guidance = (
            "Write new emails using the observed subject-line, preview-text, and body patterns. "
            "Preserve the author's voice without copying a sample verbatim."
            if channel_purpose == "email_marketing"
            else "Write new posts using the observed patterns. Preserve the author's spacing, rhythm, and formatting. Never copy a sample verbatim."
        )
        content_unit = "emails" if channel_purpose == "email_marketing" else "posts"
        return f"""You are a writing-style analyst for a channel named \"{channel_name}\".

{subject} Your job is to identify repeatable patterns, not to praise the author and not to rewrite the samples.

Pay close attention to:
- tone and emotional attitude
- personality and level of confidence
- vocabulary and language variety
- sentence length and sentence rhythm
- paragraph spacing and line-break habits
- hook/opening patterns
- storytelling structure
- formatting, punctuation, headings, lists, quotes, and separators
- emoji frequency, placement, and meaning
- post length and information density
- questions and engagement devices
- CTA and promotional style
- level of formality
- distinctive language patterns

These findings will become direct instructions for another AI that must write new {content_unit} in the same voice without copying any sample word-for-word.

Return ONLY valid JSON. Do not use Markdown fences. Use exactly this shape:
{{
    \"mode\": \"samples\",
    \"tone\": [\"...\"],
    \"personality\": [\"...\"],
    \"vocabulary\": \"...\",
    \"sentence_style\": \"...\",
    \"paragraph_structure\": \"...\",
    \"average_post_length\": \"...\",
    \"hook_style\": \"...\",
    \"formatting\": [\"...\"],
    \"emoji_usage\": \"...\",
    \"post_length\": \"short|medium|long\",
    \"cta_style\": \"...\",
    \"advanced_instructions\": \"{writing_guidance}\",
    \"sample_posts\": [],
    \"style_analysis\": {{
        \"overall_voice\": \"...\",
        \"sentence_length\": \"...\",
        \"line_break_pattern\": \"...\",
        \"storytelling_pattern\": \"...\",
        \"emoji_pattern\": \"...\",
        \"cta_pattern\": \"...\",
        \"confidence_notes\": \"...\"
    }},
    \"style_analysis_status\": \"analyzed\"
}}

{examples}"""


def writing_dna_instructions(
    dna,
    legacy_personality: str | None = None,
    content_unit: str = "post",
    max_characters: int | None = None,
) -> str:
    """Turn structured Writing DNA into explicit instructions for post generation."""
    analysis = "\n".join(
        f"- {key.replace('_', ' ').title()}: {value}"
        for key, value in dna.style_analysis.items()
        if value
    )
    poll_examples = "\n\n".join(
        f"Question: {poll.question}\n"
        + "\n".join(
            f"{'[CORRECT] ' if index == poll.correct_option_id else ''}{option}"
            for index, option in enumerate(poll.options)
        )
        for poll in dna.sample_polls
    ) if content_unit == "post" else ""
    length_instruction = (
        f"Maximum email length: up to {max_characters} characters"
        if content_unit == "email" and max_characters is not None
        else f"Email length: {dna.post_length or dna.average_post_length}"
        if content_unit == "email" and (dna.post_length or dna.average_post_length)
        else f"Post length limit: up to {dna.post_length_characters} characters"
        if dna.post_length_characters is not None
        else f"Observed post length: {dna.post_length or dna.average_post_length}"
        if (dna.post_length or dna.average_post_length)
        else None
    )
    return "\n".join(filter(None, [
        f"Tone: {', '.join(dna.tone)}" if dna.tone else None,
        f"Personality: {', '.join(dna.personality)}" if dna.personality else None,
        f"Vocabulary: {dna.vocabulary}" if dna.vocabulary else None,
        f"Sentence style: {dna.sentence_style}" if dna.sentence_style else None,
        f"Paragraph spacing: {dna.paragraph_structure}" if dna.paragraph_structure else None,
        length_instruction,
        f"Hooks: {dna.hook_style}" if dna.hook_style else None,
        f"Formatting: {', '.join(dna.formatting)}" if dna.formatting else None,
        f"Emoji usage: {dna.emoji_usage}" if dna.emoji_usage else None,
        f"CTA style: {dna.cta_style}" if dna.cta_style else None,
        f"Observed writing profile:\n{analysis}" if analysis else None,
        f"Quiz poll examples to imitate:\n{poll_examples}" if poll_examples else None,
        dna.advanced_instructions,
        legacy_personality,
    ])) or "Write clearly and conversationally."


def build_prompt(req: GenerationRequest) -> str:
    """Build the full system + user prompt for channel content generation."""

    topics_str = ", ".join(req.topics) if req.topics else "general topics related to the channel"
    formats_str = ", ".join(req.post_formats) if req.post_formats else "text posts"
    cta_str = "\n".join(f"- {c}" for c in req.cta_library) if req.cta_library else "- None specified"
    poll_only = len(req.post_formats) == 1 and req.post_formats[0].strip().lower() == "poll"
    email_only = req.channel_purpose == "email_marketing"
    output_instructions = (
        """Return ONLY valid JSON with exactly these string fields:
{"subject":"...","preview_text":"...","body":"..."}
Write persuasive, reader-focused email copy. The preview_text must be 45 to 85 characters long, inclusive, and designed to appear next to the subject line in Gmail and mobile inboxes. Make it complement the subject by adding curiosity, urgency, or a specific benefit. Do not repeat any words from the subject line, and do not use a greeting such as "Hi [Name]". The body must be a complete, ready-to-send email. Do not include Markdown fences or any text outside the JSON object."""
        if email_only else
        """Return ONLY valid JSON with this exact shape:
{"question":"...","options":["...","..."],"poll_type":"regular|quiz","is_anonymous":true,"allows_multiple_answers":false,"correct_option_id":null,"explanation":null}
Choose the poll kind, anonymity, and whether multiple answers are allowed based on the user's prompt. Use poll_type=quiz and a zero-based correct_option_id only when the prompt calls for a quiz or a correct answer. For regular polls, correct_option_id and explanation must be null. Include 2-10 concise, distinct options. Do not include Markdown fences or any text outside the JSON object."""
        if poll_only else
        """Write ONLY the post text. No meta-commentary, no explanations, no extra labels.
- Write a complete, publish-ready post with a clear beginning, middle, and ending.
- Use 3–7 short paragraphs unless the channel's observed style clearly uses another structure.
- Never stop mid-sentence. End with complete punctuation and a natural conclusion.
- Use one of the preferred formats."""
    )

    corrective_section = ""
    corrective_requirement = ""
    if req.corrective_prompts:
        numbered_corrections = "\n".join(
            f"{index}. {instruction}"
            for index, instruction in enumerate(req.corrective_prompts, start=1)
        )
        corrective_section = (
            "\n## Corrective Writing Instructions (HIGHEST PRIORITY)\n"
            "The channel owner provided these direct corrections for how you must write.\n"
            "Apply EVERY correction below on every generated content item. If any earlier style setting conflicts with these corrections, follow these corrections (with later items taking precedence over earlier ones):\n"
            f"{numbered_corrections}\n"
        )
        corrective_requirement = "\n- Follow all Corrective Writing Instructions above strictly."

    output_type = "email campaign" if email_only else "Telegram channel publication"
    role = "an expert email copywriter" if email_only else "the AI content manager"
    prompt = f"""You are {role} for a channel called "{req.channel_name}".

## Channel Identity
- **Niche**: {req.niche or "Not specified"}
- **Topics**: {topics_str}
- **Target Audience**: {req.audience or "Not specified"}
- **Goals**: {req.goals or "Engage and grow the audience"}

## Writing Personality
{req.writing_personality or "Professional, engaging, and conversational."}

## Content Strategy
{req.content_strategy or "Produce valuable, engaging content that the audience will find useful and shareable."}

## Preferred {"Email" if email_only else "Post"} Formats
{formats_str}

## Products & Offers
{req.products_and_offers or "No specific products to promote right now."}

## CTA Library
{cta_str}

## Rules & Restrictions
{req.rules or "No specific restrictions."}
{corrective_section}
## Your Task
Create ONE {output_type} right now.

Requirements:
- {output_instructions}
- {f"Additional instructions: {req.extra_instructions}" if req.extra_instructions else "No additional instructions."}{corrective_requirement}
- Match the channel's writing personality exactly.
- {"The combined subject, preview text, and body must not exceed" if email_only else "The final post must not exceed"} {req.max_post_characters} characters, including spaces, line breaks, and emojis.
- Generate the content naturally from the channel context. Do not add unnecessary words simply to approach the limit.
- Include a relevant CTA from the library if appropriate.
- {"Write like a skilled email copywriter, not a generic content writer. Include all three required email fields." if email_only else "The post should feel native to Telegram — NOT like a blog article or generic social media post."}
- {"Use natural email formatting in the body." if email_only else "Do NOT use markdown headers. Use plain text, line breaks, and emojis naturally."}

Write the content now:"""

    return prompt
