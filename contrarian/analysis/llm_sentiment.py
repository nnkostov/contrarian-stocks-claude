"""LLM-powered news sentiment analysis using Claude."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Literal

logger = logging.getLogger(__name__)


@dataclass
class NewsSentiment:
    """Sentiment analysis result from news headlines."""

    sentiment: Literal["bullish", "bearish", "neutral", "mixed"]
    narrative: str
    has_shift: bool
    shift_explanation: str | None = None


def analyze_news_sentiment(
    ticker: str,
    headlines: list[str],
) -> NewsSentiment | None:
    """Analyze news sentiment using Claude.

    Args:
        ticker: Stock ticker symbol
        headlines: List of recent news headlines

    Returns:
        NewsSentiment object with analysis results, or None if analysis fails
    """
    # Check for API key
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        logger.warning("ANTHROPIC_API_KEY not set, skipping news sentiment analysis")
        return None

    if not headlines:
        logger.info(f"No headlines to analyze for {ticker}")
        return None

    try:
        # Import here to avoid requiring anthropic package if not used
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)

        # Format headlines for the prompt
        headlines_text = "\n".join(f"- {h}" for h in headlines[:10])

        prompt = f"""Analyze these recent news headlines about {ticker} stock and provide:
1. Overall sentiment: bullish / bearish / neutral / mixed
2. Dominant narrative in 10 words or less
3. Any narrative shift detected (yes/no and brief explanation if yes)

Headlines:
{headlines_text}

Respond in this exact JSON format:
{{
    "sentiment": "bullish" or "bearish" or "neutral" or "mixed",
    "narrative": "brief narrative summary",
    "has_shift": true or false,
    "shift_explanation": "explanation if has_shift is true, null otherwise"
}}"""

        message = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
        )

        # Parse the response
        response_text = message.content[0].text.strip()

        # Extract JSON from response (handle potential markdown formatting)
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0].strip()

        # Try to find JSON object in response
        start_idx = response_text.find("{")
        end_idx = response_text.rfind("}") + 1
        if start_idx != -1 and end_idx > start_idx:
            response_text = response_text[start_idx:end_idx]

        result = json.loads(response_text)

        return NewsSentiment(
            sentiment=result["sentiment"],
            narrative=result["narrative"],
            has_shift=result.get("has_shift", False),
            shift_explanation=result.get("shift_explanation"),
        )

    except ImportError:
        logger.warning("anthropic package not installed, skipping news sentiment analysis")
        return None
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse Claude response: {e}")
        return None
    except Exception as e:
        logger.warning(f"Failed to analyze news sentiment for {ticker}: {e}")
        return None
