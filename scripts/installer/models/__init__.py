"""AI models the installer can set up. A module has TITLE, SECRET, GUIDE, HELP and check_key(key, http).
A platform may reach some of them without a key (its KEYLESS_MODELS).
The keys are the vendor names of the bot and of Terraform (`llm_vendors`)."""

from . import claude, gemini, openai

MODELS = {"claude": claude, "openai": openai, "gemini": gemini}
