"""The only file that talks to the AI provider.

To switch provider later, change the three settings below.
"""
import os
import time

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

BASE_URL = "https://api.groq.com/openai/v1"
KEY_NAME = "GROQ_API_KEY"
MODEL = "openai/gpt-oss-120b"

load_dotenv()


class AIError(Exception):
    """A problem we can explain to the user in plain words."""


def ask(messages):
    """Send messages to the model and return its reply as text."""
    key = os.getenv(KEY_NAME)
    if not key:
        raise AIError(f"{KEY_NAME} is missing from the .env file.")
    client = OpenAI(api_key=key, base_url=BASE_URL, max_retries=0, timeout=60)

    for attempt in (1, 2):
        try:
            reply = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=0.2,             # low = stick to the facts
                max_completion_tokens=1500,  # includes the model's thinking
                reasoning_effort="low",      # less thinking, fewer tokens
            )
            text = reply.choices[0].message.content
            if not text:
                raise AIError("The model sent back an empty answer.")
            return text.strip()
        except RateLimitError as error:
            wait = float(error.response.headers.get("retry-after", 30))
            if attempt == 1 and wait <= 60:
                print(f"(Free limit reached, waiting {wait:.0f} seconds...)")
                time.sleep(wait + 1)
                continue
            raise AIError("The free limit is used up. Please try again later.")
        except APIConnectionError:
            raise AIError("Could not reach the AI. Check your internet.")
        except APIStatusError as error:
            raise AIError(f"The AI service returned an error: {error.message}")
