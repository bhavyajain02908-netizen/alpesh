from sqlalchemy.orm import Session
from sqlalchemy import func, case
from collections import defaultdict

from app.models.activity_log import InternalActivityLog
from app.models.knowledge import KnowledgeBase


# --- Activity Type Categories ---
# Maps activity types to skill areas for gap detection
SKILL_MAP = {
    "task_completed": "execution",
    "task_missed": "execution",
    "task_late": "time_management",
    "leave_taken": "attendance",
    "clock_in_late": "punctuality",
    "clock_out_early": "punctuality",
    "exam_passed": "learning",
    "exam_failed": "learning",
    "module_completed": "learning",
    "ticket_resolved": "customer_service",
    "ticket_escalated": "customer_service",
    "sales_lead_converted": "sales",
    "sales_lead_lost": "sales",
    "order_processed": "operations",
    "order_delayed": "operations",
}


def log_activity(db: Session, staff_id: int, activity_type: str, description: str | None = None) -> InternalActivityLog:
    """Log a staff activity event."""
    entry = InternalActivityLog(
        staff_id=staff_id,
        activity_type=activity_type,
        description=description,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def analyze_staff_activity(db: Session, staff_id: int, days: int = 30) -> dict:
    """Analyze a staff member's activity over the last N days.

    Returns summary with counts per activity type and performance scores.
    """
    from datetime import datetime, timedelta

    since = datetime.now() - timedelta(days=days)

    logs = db.query(
        InternalActivityLog.activity_type,
        func.count(InternalActivityLog.id).label("count"),
    ).filter(
        InternalActivityLog.staff_id == staff_id,
        InternalActivityLog.created_at >= since,
    ).group_by(InternalActivityLog.activity_type).all()

    activity_counts = {row.activity_type: row.count for row in logs}
    total_activities = sum(activity_counts.values())

    # Calculate performance scores per skill area
    skill_scores = _calculate_skill_scores(activity_counts)

    return {
        "staff_id": staff_id,
        "period_days": days,
        "total_activities": total_activities,
        "activity_breakdown": activity_counts,
        "skill_scores": skill_scores,
    }


def detect_skill_gap(db: Session, staff_id: int, days: int = 30) -> list[dict]:
    """Detect skill gaps based on activity patterns.

    A skill gap is detected when negative activities outweigh positive ones
    in a skill area, or when a skill area has zero positive activities.
    """
    analysis = analyze_staff_activity(db, staff_id, days)
    skill_scores = analysis["skill_scores"]
    gaps = []

    for skill, score in skill_scores.items():
        if score < 50:
            severity = "critical" if score < 25 else "moderate"
            gaps.append({
                "skill_area": skill,
                "score": score,
                "severity": severity,
            })

    # Sort by score ascending (worst gaps first)
    gaps.sort(key=lambda x: x["score"])
    return gaps


def generate_training_recommendation(db: Session, staff_id: int, days: int = 30) -> list[dict]:
    """Generate training recommendations based on detected skill gaps.

    Matches skill gaps to available knowledge base content.
    """
    gaps = detect_skill_gap(db, staff_id, days)
    recommendations = []

    for gap in gaps:
        skill = gap["skill_area"]

        # Search knowledge base for matching content
        matching_modules = db.query(KnowledgeBase).filter(
            KnowledgeBase.content.ilike(f"%{skill}%")
            | KnowledgeBase.title.ilike(f"%{skill}%")
        ).limit(5).all()

        rec = {
            "skill_area": skill,
            "gap_severity": gap["severity"],
            "gap_score": gap["score"],
            "suggested_modules": [
                {"id": m.id, "title": m.title, "source_type": m.source_type}
                for m in matching_modules
            ],
            "recommendation": _get_recommendation_text(skill, gap["severity"]),
        }
        recommendations.append(rec)

    return recommendations


# --- Internal Helpers ---

def _calculate_skill_scores(activity_counts: dict) -> dict:
    """Calculate a 0-100 score per skill area based on positive/negative activity ratio."""
    positive_types = {
        "task_completed", "exam_passed", "module_completed",
        "ticket_resolved", "sales_lead_converted", "order_processed",
    }
    negative_types = {
        "task_missed", "task_late", "clock_in_late", "clock_out_early",
        "exam_failed", "ticket_escalated", "sales_lead_lost", "order_delayed",
    }

    skill_pos = defaultdict(int)
    skill_neg = defaultdict(int)

    for activity, count in activity_counts.items():
        skill = SKILL_MAP.get(activity)
        if not skill:
            continue
        if activity in positive_types:
            skill_pos[skill] += count
        elif activity in negative_types:
            skill_neg[skill] += count

    # All skill areas that appeared
    all_skills = set(skill_pos.keys()) | set(skill_neg.keys())
    scores = {}

    for skill in all_skills:
        pos = skill_pos[skill]
        neg = skill_neg[skill]
        total = pos + neg
        if total == 0:
            scores[skill] = 50  # neutral
        else:
            scores[skill] = round((pos / total) * 100)

    return scores


def _get_recommendation_text(skill: str, severity: str) -> str:
    """Generate human-readable recommendation for a skill gap."""
    recommendations = {
        "execution": {
            "critical": "Staff needs immediate task management training. Consider assigning a mentor.",
            "moderate": "Review task completion patterns. Suggest time management module.",
        },
        "time_management": {
            "critical": "Repeated late submissions detected. Mandatory time management training recommended.",
            "moderate": "Some delays observed. Suggest productivity improvement resources.",
        },
        "punctuality": {
            "critical": "Frequent late arrivals. HR review recommended alongside attendance training.",
            "moderate": "Occasional punctuality issues. Share attendance policy reminder.",
        },
        "learning": {
            "critical": "Multiple exam failures. Assign prerequisite reading materials first.",
            "moderate": "Some learning gaps. Recommend review of failed exam topics.",
        },
        "customer_service": {
            "critical": "High ticket escalation rate. Customer service training is urgent.",
            "moderate": "Some escalations noted. Suggest customer handling best practices module.",
        },
        "sales": {
            "critical": "Low lead conversion. Intensive sales training program recommended.",
            "moderate": "Conversion rate can improve. Suggest sales techniques module.",
        },
        "operations": {
            "critical": "Multiple order delays. Operations workflow training needed.",
            "moderate": "Some order processing issues. Review process documentation.",
        },
    }

    skill_recs = recommendations.get(skill, {})
    return skill_recs.get(severity, f"Training recommended for {skill} improvement.")
