from app.agents.base import BaseAgent


class MarketAnalystAgent(BaseAgent):
    agent_name = "market_analyst"
    prompt_file = "market_analyst.md"
    default_provider = "gemini"
