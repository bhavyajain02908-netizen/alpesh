"""
AI Service - Multi-provider LLM integration for SmartTeam AI.

Supported providers:
  - openai    : OpenAI, Azure OpenAI, Ollama, LM Studio (any OpenAI-compatible API)
  - anthropic : Anthropic Claude (claude-sonnet, claude-haiku, etc.)

When no API key is set, falls back to rule-based logic automatically.
Switch provider via AI_PROVIDER in .env
"""

import httpx
import json
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.internal_learning_service import (
    analyze_staff_activity,
    detect_skill_gap,
)
from app.services.knowledge_service import search_knowledge


# --- LLM Client (Multi-Provider) ---

async def _call_llm(system_prompt: str, user_prompt: str) -> str:
    """Route to the correct LLM provider based on config."""
    settings = get_settings()

    if not settings.ai_enabled:
        return ""

    provider = settings.AI_PROVIDER.lower()

    if provider == "anthropic":
        return await _call_anthropic(system_prompt, user_prompt)
    else:
        return await _call_openai(system_prompt, user_prompt)


async def _call_openai(system_prompt: str, user_prompt: str) -> str:
    """Call OpenAI-compatible chat completion API.

    Works with: OpenAI, Azure OpenAI, Ollama, LM Studio, Groq, Together AI, etc.
    """
    settings = get_settings()

    headers = {
        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": settings.AI_MAX_TOKENS,
        "temperature": settings.AI_TEMPERATURE,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{settings.OPENAI_BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


async def _call_anthropic(system_prompt: str, user_prompt: str) -> str:
    """Call Anthropic Messages API (Claude).

    Works with: Claude Sonnet, Claude Haiku, Claude Opus, etc.
    """
    settings = get_settings()

    headers = {
        "x-api-key": settings.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }

    payload = {
        "model": settings.ANTHROPIC_MODEL,
        "max_tokens": settings.AI_MAX_TOKENS,
        "temperature": settings.AI_TEMPERATURE,
        "system": system_prompt,
        "messages": [
            {"role": "user", "content": user_prompt},
        ],
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{settings.ANTHROPIC_BASE_URL}/v1/messages",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data["content"][0]["text"]


def get_ai_info() -> dict:
    """Return current AI provider info for status API."""
    settings = get_settings()
    provider = settings.AI_PROVIDER.lower()

    if provider == "anthropic":
        return {
            "ai_enabled": settings.ai_enabled,
            "provider": "anthropic",
            "model": settings.ANTHROPIC_MODEL,
            "base_url": settings.ANTHROPIC_BASE_URL,
        }
    else:
        return {
            "ai_enabled": settings.ai_enabled,
            "provider": "openai",
            "model": settings.OPENAI_MODEL,
            "base_url": settings.OPENAI_BASE_URL,
        }


# --- Public Functions ---

async def generate_training_content(
    topic: str,
    department: str | None = None,
    difficulty: str = "beginner",
) -> dict:
    """Generate training content for a given topic using AI.

    Falls back to structured template when AI is not configured.
    """
    settings = get_settings()

    if settings.ai_enabled:
        system_prompt = (
            "You are a corporate training content creator. "
            "Create structured, practical training material for office staff. "
            "Output JSON with keys: title, summary, sections (list of {heading, content}), quiz (list of {question, options, answer})."
        )
        user_prompt = (
            f"Create a training module on: {topic}\n"
            f"Department: {department or 'General'}\n"
            f"Difficulty: {difficulty}\n"
            "Include 3-5 sections and 3 quiz questions. Return valid JSON only."
        )

        try:
            ai_response = await _call_llm(system_prompt, user_prompt)
            return {
                "source": "ai",
                "topic": topic,
                "department": department,
                "difficulty": difficulty,
                "content": json.loads(ai_response),
            }
        except Exception as e:
            # Fall through to rule-based
            pass

    # Fallback: rule-based template
    return {
        "source": "template",
        "topic": topic,
        "department": department,
        "difficulty": difficulty,
        "content": _generate_template_content(topic, department, difficulty),
    }


async def analyze_staff_performance(db: Session, staff_id: int, days: int = 30) -> dict:
    """Analyze staff performance using activity data + AI insights.

    Falls back to rule-based analysis when AI is not configured.
    """
    settings = get_settings()

    # Get raw analysis from internal learning service
    analysis = analyze_staff_activity(db, staff_id, days)
    gaps = detect_skill_gap(db, staff_id, days)

    if settings.ai_enabled and analysis["total_activities"] > 0:
        system_prompt = (
            "You are an HR performance analyst. "
            "Analyze the staff activity data and provide actionable insights. "
            "Output JSON with keys: overall_rating (1-10), strengths (list), weaknesses (list), action_plan (list of steps)."
        )
        user_prompt = (
            f"Staff ID: {staff_id}\n"
            f"Period: {days} days\n"
            f"Total Activities: {analysis['total_activities']}\n"
            f"Activity Breakdown: {json.dumps(analysis['activity_breakdown'])}\n"
            f"Skill Scores: {json.dumps(analysis['skill_scores'])}\n"
            f"Skill Gaps: {json.dumps([g for g in gaps])}\n"
            "Provide performance analysis. Return valid JSON only."
        )

        try:
            ai_response = await _call_llm(system_prompt, user_prompt)
            return {
                "source": "ai",
                "staff_id": staff_id,
                "raw_analysis": analysis,
                "skill_gaps": gaps,
                "ai_insights": json.loads(ai_response),
            }
        except Exception:
            pass

    # Fallback: rule-based performance analysis
    return {
        "source": "rule_based",
        "staff_id": staff_id,
        "raw_analysis": analysis,
        "skill_gaps": gaps,
        "insights": _generate_rule_based_performance(analysis, gaps),
    }


async def recommend_training(db: Session, staff_id: int, days: int = 30) -> dict:
    """Recommend personalized training using AI + knowledge base.

    Falls back to rule-based recommendations when AI is not configured.
    """
    settings = get_settings()

    analysis = analyze_staff_activity(db, staff_id, days)
    gaps = detect_skill_gap(db, staff_id, days)

    # Search knowledge base for relevant content
    kb_results = []
    for gap in gaps:
        modules = search_knowledge(db, query=gap["skill_area"], limit=3)
        for m in modules:
            kb_results.append({
                "id": m.id,
                "title": m.title,
                "department": m.department,
                "source_type": m.source_type,
                "matched_skill": gap["skill_area"],
            })

    if settings.ai_enabled and gaps:
        system_prompt = (
            "You are a training recommendation engine. "
            "Based on skill gaps and available training modules, create a personalized learning path. "
            "Output JSON with keys: learning_path (ordered list of {step, topic, priority, estimated_hours}), immediate_actions (list), long_term_goals (list)."
        )
        user_prompt = (
            f"Staff ID: {staff_id}\n"
            f"Skill Gaps: {json.dumps(gaps)}\n"
            f"Available Modules: {json.dumps(kb_results)}\n"
            f"Activity Summary: {json.dumps(analysis['activity_breakdown'])}\n"
            "Create a personalized training plan. Return valid JSON only."
        )

        try:
            ai_response = await _call_llm(system_prompt, user_prompt)
            return {
                "source": "ai",
                "staff_id": staff_id,
                "skill_gaps": gaps,
                "available_modules": kb_results,
                "ai_plan": json.loads(ai_response),
            }
        except Exception:
            pass

    # Fallback: rule-based recommendations
    return {
        "source": "rule_based",
        "staff_id": staff_id,
        "skill_gaps": gaps,
        "available_modules": kb_results,
        "plan": _generate_rule_based_plan(gaps, kb_results),
    }


# --- Fallback Helpers ---

def _generate_template_content(topic: str, department: str | None, difficulty: str) -> dict:
    """Generate structured training template without AI."""
    return {
        "title": f"Training: {topic}",
        "summary": f"A {difficulty}-level training module on {topic} for {department or 'all departments'}.",
        "sections": [
            {"heading": "Introduction", "content": f"Overview of {topic} and why it matters in your daily work."},
            {"heading": "Key Concepts", "content": f"Core principles and best practices for {topic}."},
            {"heading": "Practical Application", "content": f"How to apply {topic} knowledge in real scenarios."},
        ],
        "quiz": [
            {
                "question": f"What is the main purpose of {topic}?",
                "options": ["Improve efficiency", "Reduce errors", "Better teamwork", "All of the above"],
                "answer": "All of the above",
            },
        ],
    }


def _generate_rule_based_performance(analysis: dict, gaps: list) -> dict:
    """Generate performance insights without AI."""
    scores = analysis.get("skill_scores", {})
    total = analysis.get("total_activities", 0)

    # Calculate overall rating
    if not scores:
        overall = 5
    else:
        overall = round(sum(scores.values()) / len(scores) / 10)
        overall = max(1, min(10, overall))

    strengths = [skill for skill, score in scores.items() if score >= 70]
    weaknesses = [skill for skill, score in scores.items() if score < 50]

    action_plan = []
    for gap in gaps:
        if gap["severity"] == "critical":
            action_plan.append(f"URGENT: Enroll in {gap['skill_area']} training immediately")
        else:
            action_plan.append(f"Recommended: Review {gap['skill_area']} improvement resources")

    if not action_plan:
        action_plan.append("Continue current performance. Consider advanced training modules.")

    return {
        "overall_rating": overall,
        "total_activities": total,
        "strengths": strengths if strengths else ["No strong areas identified yet"],
        "weaknesses": weaknesses if weaknesses else ["No major weaknesses detected"],
        "action_plan": action_plan,
    }


def _generate_rule_based_plan(gaps: list, kb_results: list) -> dict:
    """Generate training plan without AI."""
    learning_path = []
    step = 1

    for gap in gaps:
        priority = "high" if gap["severity"] == "critical" else "medium"
        hours = 4 if gap["severity"] == "critical" else 2

        learning_path.append({
            "step": step,
            "topic": gap["skill_area"].replace("_", " ").title(),
            "priority": priority,
            "estimated_hours": hours,
        })
        step += 1

    immediate = [f"Focus on {g['skill_area']}" for g in gaps if g["severity"] == "critical"]
    long_term = [f"Improve {g['skill_area']} score above 70%" for g in gaps]

    if not immediate:
        immediate = ["No urgent training needed. Continue current learning path."]
    if not long_term:
        long_term = ["Maintain performance. Explore advanced modules."]

    return {
        "learning_path": learning_path,
        "immediate_actions": immediate,
        "long_term_goals": long_term,
    }
