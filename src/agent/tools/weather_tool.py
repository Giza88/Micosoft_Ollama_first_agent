"""Fake weather tool — demonstrates the Microsoft Agent Framework ``@tool`` pattern."""

from __future__ import annotations

from random import choice, randint
from typing import Annotated

from agent_framework import tool
from pydantic import Field


@tool(approval_mode="never_require")
def get_weather(
    location: Annotated[
        str,
        Field(description="The city, town, or place to report weather for."),
    ],
) -> str:
    """Get the weather for a given location.

    Returns simulated conditions (not live data); swap for a real weather API when needed.
    """

    conditions = ["sunny", "partly cloudy", "overcast", "light rain", "breezy"]
    condition = choice(conditions)
    high_c = randint(8, 32)
    low_c = high_c - randint(3, 12)
    humidity = randint(35, 92)
    wind = randint(5, 35)
    return (
        f"The weather in {location} is {condition} today, "
        f"with a high near {high_c}°C and a low around {low_c}°C. "
        f"Humidity about {humidity}% and winds {wind} km/h (simulated)."
    )
