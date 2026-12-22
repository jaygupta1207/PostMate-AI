
import os
import time
import logging

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("Gemini API key .env file mein nahi mili!")

client = genai.Client(api_key=API_KEY)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Stable fallback model
MODEL = "gemini-3.5-flash-lite"


def generate_linkedin_post(idea, image_bytes=None, mime_type="image/jpeg"):

    prompt = f"""
You are PostMate AI, an expert LinkedIn content writer and advisor.

The user wants to create a LinkedIn post.

USER'S CONTEXT:
{idea}

YOUR TASK:

1. Carefully understand the user's context.
2. If an image is provided, examine it carefully.
3. Identify relevant details visible in the image.
4. Evaluate whether this is a good topic for LinkedIn.
5. Suggest an engaging angle for the post.
6. Write an impressive, natural and professional English LinkedIn post.

IMPORTANT RULES:

- Never invent certificates, achievements, dates,
  organizations or facts.
- Use only details clearly visible or provided by the user.
- If something is unclear, mention that it needs confirmation.
- Keep the post authentic, professional and human.
- Avoid exaggerated claims.
- Use a maximum of 3 relevant hashtags.

RETURN YOUR RESPONSE IN THIS FORMAT:

IDEA REVIEW:
Explain whether this is a good LinkedIn post idea and why.

SUGGESTED ANGLE:
Suggest how the user can present this achievement or experience.

LINKEDIN POST:
Write the complete professional English LinkedIn post.
"""

    contents = [prompt]

    if image_bytes:
        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type
        )
        contents.append(image_part)

    for attempt in range(3):

        try:
            logger.info(
                "Generating LinkedIn content using %s...",
                MODEL
            )

            response = client.models.generate_content(
                model=MODEL,
                contents=contents
            )

            if response.text:
                return response.text.strip()

            return "AI ne empty response diya. Please dobara try karo."

        except Exception as e:

            logger.error("Gemini Error: %s", e)

            error = str(e)

            temporary_error = any(
                code in error
                for code in [
                    "503",
                    "429",
                    "500",
                    "502",
                    "504",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED"
                ]
            )

            if temporary_error and attempt < 2:
                logger.warning(
                    "Gemini temporarily unavailable. Retrying..."
                )
                time.sleep(5)
                continue

            return (
                "Post generate karte waqt error aaya. "
                "Thodi der baad dobara try karo."
            )

    return "Gemini server busy hai. Please thodi der baad try karo."
