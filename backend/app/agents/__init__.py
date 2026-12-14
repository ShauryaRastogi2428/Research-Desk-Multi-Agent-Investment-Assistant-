"""Specialist research agents."""

from app.agents.bear import BearAgent
from app.agents.bull import BullAgent
from app.agents.competitor import CompetitorAgent
from app.agents.confidence import ConfidenceScorer
from app.agents.contradiction import ContradictionAgent
from app.agents.earnings import EarningsIntelligenceAgent
from app.agents.evidence import EvidenceAgent
from app.agents.financial import FinancialAgent
from app.agents.judge import JudgeAgent
from app.agents.news import NewsAgent
from app.agents.risk import RiskAgent
from app.agents.technical import TechnicalAgent
from app.agents.thesis import ThesisAgent

__all__ = [
    "BearAgent",
    "BullAgent",
    "CompetitorAgent",
    "ConfidenceScorer",
    "ContradictionAgent",
    "EarningsIntelligenceAgent",
    "EvidenceAgent",
    "FinancialAgent",
    "JudgeAgent",
    "NewsAgent",
    "RiskAgent",
    "TechnicalAgent",
    "ThesisAgent",
]
