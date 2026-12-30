from app.agents.base import BaseAgent


class TechnicalAgent(BaseAgent):
    agent_name = "technical"
    prompt_file = "technical.md"
    default_provider = "openai"
