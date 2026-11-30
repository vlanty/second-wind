"""AI models the installer can set up. A module has TITLE, SECRET, HELP and check_key(key, http).
The keys are the vendor names of the bot and of Terraform (`llm_vendors`)."""

from . import claude, openai

MODELS = {"claude": claude, "openai": openai}
