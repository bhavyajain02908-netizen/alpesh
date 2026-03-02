"""
Staff Mobile Service - Lightweight aggregated data for mobile app.

Combines data from learning, training, and knowledge services
into compact responses optimized for mobile consumption.
"""

from sqlalchemy.orm import Session

from app.services.internal_learning_service import (
    analyze_staff_activity,
    detect_skill_gap,
    generate_training_recommendation,
)
from app.services.training_service import get_assigned_training
from app.models.training_assignment import TrainingAssignment


def get_dashboard(db: Session, staff_id: int, days: int = 30) -> dict:
    """Staff dashboard - quick overview for mobile home screen."""
    analysis = analyze_staff_activity(db, staff_id, days)
    gaps = detect_skill_gap(db, staff_id, days)

    # Training counts
    all_assignments = get_assigned_training(db, staff_id)
    assigned_count = sum(1 for a in all_assignments if a.status == "assigned")
    completed_count = sum(1 for a in all_assignments if a.status == "completed")

    # Top skills (sorted by score desc)
    scores = analysis.get("skill_scores", {})
    top_skills = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:3]

    # Critical gaps count
    critical_gaps = [g for g in gaps if g["severity"] == "critical"]

    return {
        "staff_id": staff_id,
        "period_days": days,
        "summary": {
            "total_activities": analysis.get("total_activities", 0),
            "training_assigned": assigned_count,
            "training_completed": completed_count,
            "skill_gaps": len(gaps),
            "critical_gaps": len(critical_gaps),
        },
        "top_skills": [
            {"skill": name, "score": score} for name, score in top_skills
        ],
        "urgent_actions": [
            f"Improve {g['skill_area']}" for g in critical_gaps
        ],
    }


def get_training_list(db: Session, staff_id: int) -> dict:
    """Staff training list - assigned & completed trainings for mobile."""
    all_assignments = get_assigned_training(db, staff_id)

    assigned = []
    completed = []

    for a in all_assignments:
        item = {
            "id": a.id,
            "training_id": a.training_id,
            "assigned_at": a.assigned_at.isoformat() if a.assigned_at else None,
        }
        if a.status == "completed":
            item["completed_at"] = a.completed_at.isoformat() if a.completed_at else None
            completed.append(item)
        else:
            assigned.append(item)

    return {
        "staff_id": staff_id,
        "pending": assigned,
        "completed": completed,
        "stats": {
            "total": len(all_assignments),
            "pending_count": len(assigned),
            "completed_count": len(completed),
        },
    }


def get_progress(db: Session, staff_id: int, days: int = 30) -> dict:
    """Staff progress - skill scores and growth tracking for mobile."""
    analysis = analyze_staff_activity(db, staff_id, days)
    gaps = detect_skill_gap(db, staff_id, days)
    recommendations = generate_training_recommendation(db, staff_id, days)

    scores = analysis.get("skill_scores", {})

    # Overall progress score (avg of all skills)
    if scores:
        overall_score = round(sum(scores.values()) / len(scores))
    else:
        overall_score = 0

    # Skill breakdown for mobile chart
    skills = [
        {"skill": name, "score": score, "status": "good" if score >= 70 else "needs_work" if score >= 40 else "critical"}
        for name, score in sorted(scores.items(), key=lambda x: x[1], reverse=True)
    ]

    # Next steps from recommendations
    next_steps = []
    for rec in recommendations[:3]:
        next_steps.append({
            "skill_area": rec.get("skill_area", ""),
            "severity": rec.get("gap_severity", "medium"),
            "recommendation": rec.get("recommendation", ""),
        })

    return {
        "staff_id": staff_id,
        "period_days": days,
        "overall_score": overall_score,
        "total_activities": analysis.get("total_activities", 0),
        "skills": skills,
        "gaps": [
            {"skill": g["skill_area"], "severity": g["severity"], "score": g["score"]}
            for g in gaps
        ],
        "next_steps": next_steps,
    }
