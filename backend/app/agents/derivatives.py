from app.agents.base import BaseAgent


class DerivativesAgent(BaseAgent):
    agent_name = "derivatives"
    prompt_file = "derivatives.md"
    default_provider = "deepseek"
