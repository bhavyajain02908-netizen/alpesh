"""
Skill Matrix & Scoring Engine - Weighted skill calculation, auto-update, department index.

Features:
  - Weighted scoring from activity logs + training completions
  - AI confidence score integration placeholder
  - Auto-update after training completion
  - Department-wide learning index generation
  - Skill gap detection trigger
"""

import logging
from datetime import datetime, timezone

from sqlalchemy import func, distinct
from sqlalchemy.orm import Session

from app.models.skill_matrix import StaffSkillMatrix
from app.models.activity_log import InternalActivityLog
from app.models.training_assignment import TrainingAssignment
from app.models.staff import Staff
from app.services.internal_learning_service import (
    analyze_staff_activity,
    detect_skill_gap,
    SKILL_MAP,
)

logger = logging.getLogger(__name__)


# --- Skill Weight Configuration ---
# Weights determine how much each factor contributes to the final score

SKILL_WEIGHTS = {
    "activity_score": 0.40,       # 40% from activity log analysis
    "training_completion": 0.30,  # 30% from training completions
    "consistency_bonus": 0.15,    # 15% from regular activity (consistency)
    "ai_confidence": 0.15,        # 15% placeholder for AI confidence score
}

# Training impact: how much a completed training boosts a skill
TRAINING_SKILL_BOOST = 10.0  # points per completed training (capped)

# AI confidence placeholder default
DEFAULT_AI_CONFIDENCE = 50.0  # neutral confidence when AI not available


def calculate_skill_score(db: Session, staff_id: int, days: int = 90) -> dict:
    """Calculate comprehensive skill scores for a staff member.

    Combines:
      - Activity-based scores (from internal_learning_service)
      - Training completion bonuses
      - Consistency bonus (regular activity pattern)
      - AI confidence placeholder

    Returns dict with per-skill breakdown and overall score.
    """
    # 1. Activity-based scores (0-100 per skill)
    analysis = analyze_staff_activity(db, staff_id, days)
    activity_scores = analysis.get("skill_scores", {})
    total_activities = analysis.get("total_activities", 0)

    # 2. Training completion count
    completed_trainings = (
        db.query(func.count(TrainingAssignment.id))
        .filter(
            TrainingAssignment.staff_id == staff_id,
            TrainingAssignment.status == "completed",
        )
        .scalar() or 0
    )
    total_trainings = (
        db.query(func.count(TrainingAssignment.id))
        .filter(TrainingAssignment.staff_id == staff_id)
        .scalar() or 0
    )
    training_rate = (completed_trainings / total_trainings * 100) if total_trainings > 0 else 0.0

    # 3. Consistency bonus: more activities = more consistent
    # Scale: 0-20 activities = 0-100 consistency
    consistency = min(total_activities * 5, 100)

    # 4. AI confidence placeholder
    ai_confidence = _get_ai_confidence(staff_id)

    # Calculate weighted score per skill
    skill_results = {}
    all_skills = set(activity_scores.keys()) | set(SKILL_MAP.values())

    for skill in all_skills:
        base_score = activity_scores.get(skill, 50.0)  # default neutral

        # Weighted calculation
        weighted = (
            base_score * SKILL_WEIGHTS["activity_score"]
            + training_rate * SKILL_WEIGHTS["training_completion"]
            + consistency * SKILL_WEIGHTS["consistency_bonus"]
            + ai_confidence * SKILL_WEIGHTS["ai_confidence"]
        )
        final_score = round(min(max(weighted, 0), 100), 1)

        skill_results[skill] = {
            "score": final_score,
            "components": {
                "activity_score": round(base_score, 1),
                "training_rate": round(training_rate, 1),
                "consistency": round(consistency, 1),
                "ai_confidence": round(ai_confidence, 1),
            },
        }

    # Overall score
    if skill_results:
        overall = round(sum(s["score"] for s in skill_results.values()) / len(skill_results), 1)
    else:
        overall = 0.0

    # Persist to skill matrix table
    _persist_skill_scores(db, staff_id, skill_results)

    # Detect gaps
    gaps = detect_skill_gap(db, staff_id, days)

    return {
        "staff_id": staff_id,
        "period_days": days,
        "overall_score": overall,
        "total_activities": total_activities,
        "completed_trainings": completed_trainings,
        "skills": skill_results,
        "gaps": gaps,
        "weights_used": SKILL_WEIGHTS,
    }


def update_skill_after_training(db: Session, staff_id: int, training_id: int) -> dict:
    """Auto-update skill scores after a training is completed.

    Called after training completion to boost relevant skills.
    Returns updated skill profile.
    """
    # Verify training is completed
    assignment = (
        db.query(TrainingAssignment)
        .filter(
            TrainingAssignment.staff_id == staff_id,
            TrainingAssignment.training_id == training_id,
            TrainingAssignment.status == "completed",
        )
        .first()
    )

    if not assignment:
        return {"status": "no_completed_training_found", "staff_id": staff_id}

    # Get current skill matrix entries
    existing_skills = (
        db.query(StaffSkillMatrix)
        .filter(StaffSkillMatrix.staff_id == staff_id)
        .all()
    )

    boost_applied = []

    if existing_skills:
        # Boost each existing skill by TRAINING_SKILL_BOOST (capped at 100)
        for skill_entry in existing_skills:
            old_level = skill_entry.skill_level
            new_level = min(skill_entry.skill_level + TRAINING_SKILL_BOOST, 100.0)
            skill_entry.skill_level = round(new_level, 1)
            skill_entry.last_updated = datetime.now(timezone.utc)
            boost_applied.append({
                "skill": skill_entry.skill_name,
                "old_level": round(old_level, 1),
                "new_level": round(new_level, 1),
            })
        db.commit()
    else:
        # No existing skills: recalculate from scratch
        result = calculate_skill_score(db, staff_id)
        return {
            "status": "recalculated",
            "staff_id": staff_id,
            "training_id": training_id,
            "result": result,
        }

    # Trigger gap detection
    gaps = detect_skill_gap(db, staff_id, days=90)
    critical_gaps = [g for g in gaps if g["severity"] == "critical"]

    logger.info(
        f"Skills updated for staff {staff_id} after training {training_id}: "
        f"{len(boost_applied)} skills boosted"
    )

    return {
        "status": "updated",
        "staff_id": staff_id,
        "training_id": training_id,
        "boosts": boost_applied,
        "remaining_critical_gaps": len(critical_gaps),
    }


def generate_department_learning_index(db: Session, department: str | None = None) -> dict:
    """Generate learning index for one or all departments.

    Learning index = weighted average of:
      - Avg skill scores across staff
      - Training completion rate
      - Activity engagement rate
      - Skill gap severity
    """
    # Get departments to process
    if department:
        departments = [department]
    else:
        dept_rows = (
            db.query(distinct(Staff.department))
            .filter(Staff.is_active == True, Staff.department.isnot(None))
            .all()
        )
        departments = [d[0] for d in dept_rows]

    if not departments:
        # No departments from staff table, aggregate from activity logs
        return _generate_index_from_activities(db)

    dept_indices = {}

    for dept in departments:
        # Staff in this department
        staff_count = (
            db.query(func.count(Staff.id))
            .filter(Staff.department == dept, Staff.is_active == True)
            .scalar() or 0
        )

        # Avg skill level from skill_matrix for staff in this department
        # Since skill_matrix uses int staff_id, get avg across all entries
        avg_skill = (
            db.query(func.avg(StaffSkillMatrix.skill_level))
            .scalar()
        )
        avg_skill = round(avg_skill or 0.0, 1)

        # Training stats for all staff
        total_assignments = db.query(func.count(TrainingAssignment.id)).scalar() or 0
        completed_assignments = (
            db.query(func.count(TrainingAssignment.id))
            .filter(TrainingAssignment.status == "completed")
            .scalar() or 0
        )
        training_completion_rate = round(
            (completed_assignments / total_assignments * 100) if total_assignments > 0 else 0.0, 1
        )

        # Activity engagement: total activities in last 30 days
        from datetime import timedelta
        since = datetime.now(timezone.utc) - timedelta(days=30)
        recent_activities = (
            db.query(func.count(InternalActivityLog.id))
            .filter(InternalActivityLog.created_at >= since)
            .scalar() or 0
        )
        engagement_rate = min(round(recent_activities / max(staff_count, 1) * 10, 1), 100.0)

        # Skill gap severity across staff with activities
        active_staff_ids = (
            db.query(distinct(InternalActivityLog.staff_id))
            .limit(50)
            .all()
        )
        total_gaps = 0
        critical_gaps = 0
        for (sid,) in active_staff_ids:
            gaps = detect_skill_gap(db, sid, days=30)
            total_gaps += len(gaps)
            critical_gaps += sum(1 for g in gaps if g["severity"] == "critical")

        gap_severity_index = round(
            (1 - critical_gaps / max(total_gaps, 1)) * 100, 1
        ) if total_gaps > 0 else 100.0

        # Composite learning index (0-100)
        learning_index = round(
            avg_skill * 0.30
            + training_completion_rate * 0.25
            + engagement_rate * 0.25
            + gap_severity_index * 0.20,
            1,
        )

        dept_indices[dept] = {
            "department": dept,
            "staff_count": staff_count,
            "learning_index": learning_index,
            "avg_skill_score": avg_skill,
            "training_completion_rate": training_completion_rate,
            "engagement_rate": engagement_rate,
            "gap_severity_index": gap_severity_index,
            "total_skill_gaps": total_gaps,
            "critical_skill_gaps": critical_gaps,
        }

    # Overall index
    if dept_indices:
        overall_index = round(
            sum(d["learning_index"] for d in dept_indices.values()) / len(dept_indices), 1
        )
    else:
        overall_index = 0.0

    return {
        "overall_learning_index": overall_index,
        "department_count": len(dept_indices),
        "departments": dept_indices,
    }


def get_skill_profile(db: Session, staff_id: int) -> dict:
    """Get skill profile for a staff member from the skill matrix.

    If no matrix entries exist, calculates fresh scores.
    """
    # Check existing matrix entries
    entries = (
        db.query(StaffSkillMatrix)
        .filter(StaffSkillMatrix.staff_id == staff_id)
        .order_by(StaffSkillMatrix.skill_level.desc())
        .all()
    )

    if entries:
        skills = [
            {
                "skill_name": e.skill_name,
                "skill_level": round(e.skill_level, 1),
                "last_updated": e.last_updated.isoformat() if e.last_updated else None,
            }
            for e in entries
        ]
        overall = round(sum(e.skill_level for e in entries) / len(entries), 1)

        # Classify strengths and weaknesses
        strengths = [s for s in skills if s["skill_level"] >= 70]
        weaknesses = [s for s in skills if s["skill_level"] < 40]

        return {
            "staff_id": staff_id,
            "source": "skill_matrix",
            "overall_score": overall,
            "skills": skills,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "total_skills_tracked": len(skills),
        }

    # No matrix data: calculate fresh
    calculated = calculate_skill_score(db, staff_id)

    skills = [
        {"skill_name": name, "skill_level": data["score"], "last_updated": None}
        for name, data in calculated.get("skills", {}).items()
    ]
    strengths = [s for s in skills if s["skill_level"] >= 70]
    weaknesses = [s for s in skills if s["skill_level"] < 40]

    return {
        "staff_id": staff_id,
        "source": "calculated",
        "overall_score": calculated.get("overall_score", 0),
        "skills": skills,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "total_skills_tracked": len(skills),
    }


# --- Internal Helpers ---

def _persist_skill_scores(db: Session, staff_id: int, skill_results: dict) -> None:
    """Save/update skill scores to the staff_skill_matrix table."""
    for skill_name, data in skill_results.items():
        existing = (
            db.query(StaffSkillMatrix)
            .filter(
                StaffSkillMatrix.staff_id == staff_id,
                StaffSkillMatrix.skill_name == skill_name,
            )
            .first()
        )

        if existing:
            existing.skill_level = data["score"]
            existing.last_updated = datetime.now(timezone.utc)
        else:
            entry = StaffSkillMatrix(
                staff_id=staff_id,
                skill_name=skill_name,
                skill_level=data["score"],
            )
            db.add(entry)

    db.commit()


def _get_ai_confidence(staff_id: int) -> float:
    """Placeholder for AI confidence score integration.

    When AI provider is configured, this will call the LLM to assess
    confidence in the staff member's skill profile based on activity patterns.

    Returns a score 0-100. Currently returns neutral default.
    """
    # TODO: Integrate with ai_service when AI provider is configured
    # Example future implementation:
    #   analysis_text = ai_service.analyze_staff_confidence(staff_id)
    #   return parse_confidence(analysis_text)
    return DEFAULT_AI_CONFIDENCE


def _generate_index_from_activities(db: Session) -> dict:
    """Fallback: generate learning index from activity logs when no departments exist."""
    staff_ids = (
        db.query(distinct(InternalActivityLog.staff_id))
        .limit(100)
        .all()
    )

    total_staff = len(staff_ids)
    total_gaps = 0
    critical_gaps = 0
    total_score = 0.0

    for (sid,) in staff_ids:
        analysis = analyze_staff_activity(db, sid, days=30)
        scores = analysis.get("skill_scores", {})
        if scores:
            total_score += sum(scores.values()) / len(scores)
        gaps = detect_skill_gap(db, sid, days=30)
        total_gaps += len(gaps)
        critical_gaps += sum(1 for g in gaps if g["severity"] == "critical")

    avg_score = round(total_score / max(total_staff, 1), 1)
    gap_index = round((1 - critical_gaps / max(total_gaps, 1)) * 100, 1) if total_gaps > 0 else 100.0

    return {
        "overall_learning_index": round((avg_score + gap_index) / 2, 1),
        "department_count": 0,
        "departments": {},
        "summary": {
            "tracked_staff": total_staff,
            "avg_skill_score": avg_score,
            "total_gaps": total_gaps,
            "critical_gaps": critical_gaps,
        },
    }
