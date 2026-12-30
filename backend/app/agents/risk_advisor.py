from app.agents.base import BaseAgent


class RiskAdvisorAgent(BaseAgent):
    agent_name = "risk_advisor"
    prompt_file = "risk_advisor.md"
    default_provider = "anthropic"
