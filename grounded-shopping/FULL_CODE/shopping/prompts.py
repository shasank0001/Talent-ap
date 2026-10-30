"""Prompts live in reviewable text files. Examples come from dev or invented products only."""

from pathlib import Path

TEMPLATES = Path(__file__).with_name("prompt_templates")
PARSER_SYSTEM = (TEMPLATES / "parser_system.txt").read_text()
POLICY_SYSTEM = (TEMPLATES / "policy_system.txt").read_text()
REPLY_SYSTEM = (TEMPLATES / "reply_system.txt").read_text()
DIALOGUE_SYSTEM = (TEMPLATES / "dialogue_system.txt").read_text()
