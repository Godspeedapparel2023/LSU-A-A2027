import json

from app import db
from app.models import (
    Candidate,
    CandidateActivityScore,
    CompetitionComponent,
    ComponentWeight,
    JudgeAssignment,
    QualifyingActivity,
    QualifyingGroupWeight,
    ScoringCriterion,
    ScoreEntry,
    ScoreSubmission,
    TopThreeTieDecision,
)


# =========================================================
# CONSTANTS
# =========================================================

TOP_THREE_WEIGHT = 40.0
FINAL_QA_WEIGHT = 60.0

FINAL_QA_COMPONENT_NAME = "Final Q&A"

HEU_COLLEGES = {
    "College of Arts and Sciences",
    "College of Business and Accountancy",
    "College of Computer Science Engineering and Architecture",
    "College of Criminal Justice Education",
    "College of Nursing",
    "College of Teacher Education",
    "College of Tourism and Hospitality Management",
}

BEU_COLLEGES = {
    "Ben",
    "Jai",
    "Migz",
    "Myu",
    "Rafi",
    "Rech",
    "Scubi",
    "Sol",
}


def get_candidate_educational_unit(candidate):
    if candidate.college in HEU_COLLEGES:
        return "HEU"
    if candidate.college in BEU_COLLEGES:
        return "BEU"
    return None


REQUIRED_DIVISIONS = [
    "Ambassador",
    "Ambassadress",
]


# =========================================================
# BASIC HELPERS
# =========================================================

def round_score(value):
    return round(float(value), 4)


def get_active_candidates(division=None):
    query = Candidate.query.filter_by(is_archived=False)

    if division:
        query = query.filter_by(division=division)

    return query.order_by(
        Candidate.division,
        Candidate.college,
        Candidate.full_name
    ).all()


def get_group_weight(group_name):
    record = QualifyingGroupWeight.query.filter_by(
        group_name=group_name
    ).first()

    return record.weight_percent if record else 0.0


def get_tie_candidate_ids(tie_decision):
    """
    Safely reads the candidate IDs stored in a tie decision.
    """

    if not tie_decision or not tie_decision.tied_candidate_ids:
        return []

    try:
        candidate_ids = json.loads(
            tie_decision.tied_candidate_ids
        )

        return sorted(int(candidate_id) for candidate_id in candidate_ids)

    except (ValueError, TypeError, json.JSONDecodeError):
        return []


def get_matching_tie_decision(division, qualifying_score, candidate_ids):
    """
    Finds a tie decision matching the current third-place tie.

    A decision is only applicable when the division, qualifying
    score, and complete set of tied candidates match.
    """

    candidate_ids = sorted(int(value) for value in candidate_ids)

    decisions = TopThreeTieDecision.query.filter_by(
        division=division,
        qualifying_score=qualifying_score
    ).order_by(
        TopThreeTieDecision.created_at.desc(),
        TopThreeTieDecision.id.desc()
    ).all()

    for decision in decisions:

        if get_tie_candidate_ids(decision) == candidate_ids:
            return decision

    return None


# =========================================================
# ACTIVITY SCORE CALCULATION
# =========================================================

def get_activity_score(candidate_id, activity):
    """
    Returns the approved score for one qualifying activity.

    Draft, submitted, and rejected activity scores are excluded.
    """

    record = CandidateActivityScore.query.filter_by(
        candidate_id=candidate_id,
        activity_id=activity.id,
        status="approved"
    ).first()

    if not record:
        return None

    return float(record.score)



def calculate_activity_group(candidate_id, group_name):
    """
    Calculates the weighted score for MCC or Main Activities.

    Workshop sessions use submitted judge score sheets.
    Other activities use approved CandidateActivityScore records.
    """

    activities = QualifyingActivity.query.filter_by(
        group_name=group_name,
        is_active=True
    ).order_by(
        QualifyingActivity.sort_order
    ).all()

    if not activities:
        return {
            "complete": False,
            "score": None,
            "activities": [],
            "reason": "No active activities are configured."
        }

    total_weight = sum(
        float(activity.weight_percent)
        for activity in activities
    )

    if abs(total_weight - 100.0) > 0.01:
        return {
            "complete": False,
            "score": None,
            "activities": [],
            "reason": (
                f"{group_name.upper()} activity weights must total 100%. "
                f"Current total: {total_weight:.2f}%."
            )
        }

    weighted_total = 0.0
    activity_results = []

    for activity in activities:

        score = None
        score_reason = None

        # Workshop 1–4: use actual judge score sheets.
        if (
            group_name == "main"
            and activity.activity_type == "session"
        ):
            workshop_label = activity.name.partition("–")[0].strip()
            workshop_number = workshop_label.replace(
                "Workshop", ""
            ).strip()

            components = CompetitionComponent.query.filter_by(
                group_name="workshop",
                is_active=True
             ).all()

            component = next(
                (
                    item for item in components
                    if item.name.startswith(
                        f"Workshop Session {workshop_number}:"
                    )
                ),
                 None
            )
            
            if not component:
                score_reason = (
                    f"No active scoring component found for "
                    f"{activity.name}."
                )
            else:
                result = calculate_component_score(
                    candidate_id,
                    component
                )

                if result["complete"]:
                    score = result["score"]
                else:
                    score_reason = result["reason"]

        # All other activities retain the approved-score workflow.
        else:
            score = get_activity_score(
                candidate_id,
                activity
            )

            if score is None:
                score_reason = (
                    f"Missing approved score for {activity.name}."
                )

        activity_results.append({
            "activity": activity.name,
            "weight": activity.weight_percent,
            "score": score,
        })

        if score is None:
            return {
                "complete": False,
                "score": None,
                "activities": activity_results,
                "reason": score_reason
            }

        weighted_total += (
            score * float(activity.weight_percent) / 100.0
        )

    return {
        "complete": True,
        "score": round_score(weighted_total),
        "activities": activity_results,
        "reason": None
    }



# =========================================================
# JUDGE SCORE SHEET VALIDATION
# =========================================================

def calculate_one_judge_component_score(submission):
    """
    Calculates one judge's score for one candidate/component.

    Criterion scores are normalized using each criterion's
    configured maximum score, then multiplied by its weight.
    """

    criteria = ScoringCriterion.query.filter_by(
        component_id=submission.component_id,
        is_active=True
    ).order_by(
        ScoringCriterion.sort_order
    ).all()

    if not criteria:
        return None

    total_weight = sum(
        criterion.weight_percent
        for criterion in criteria
    )

    if abs(total_weight - 100.0) > 0.01:
        return None

    entries = {
        entry.criterion_id: entry
        for entry in submission.scores
    }

    weighted_score = 0.0

    for criterion in criteria:

        entry = entries.get(criterion.id)

        if not entry:
            return None

        if criterion.max_score <= 0:
            return None

        if entry.score < 0 or entry.score > criterion.max_score:
            return None

        normalized_score = (
            float(entry.score) / float(criterion.max_score)
        ) * 100.0

        weighted_score += (
            normalized_score
            * criterion.weight_percent
            / 100.0
        )

    return round_score(weighted_score)


# =========================================================
# COMPONENT SCORE CALCULATION
# =========================================================

def calculate_component_score(candidate_id, component):
    """
    Calculates the average score from active judges applicable
    to this candidate and component.

    For workshops, HEU/BEU-scoped assignments only apply to
    candidates in the matching educational unit. Legacy shared
    assignments continue to apply to all candidates.
    """

    candidate = db.session.get(Candidate, candidate_id)

    if not candidate:
        return {
            "complete": False,
            "score": None,
            "submitted_judges": 0,
            "required_judges": 0,
            "reason": "Candidate record not found."
        }

    assignments = JudgeAssignment.query.filter_by(
        component_id=component.id
    ).all()

    if component.group_name == "workshop":
        candidate_scope = get_candidate_educational_unit(candidate)

        applicable_assignments = [
            assignment
            for assignment in assignments
            if (
                assignment.division_scope is None
                or assignment.division_scope == candidate_scope
            )
        ]
    else:
        applicable_assignments = assignments

    active_assignments = [
        assignment
        for assignment in applicable_assignments
        if assignment.judge and assignment.judge.is_active
    ]

    if not active_assignments:
        return {
            "complete": False,
            "score": None,
            "submitted_judges": 0,
            "required_judges": 0,
            "reason": "No active judges are assigned to this candidate."
        }

    judge_scores = []

    for assignment in active_assignments:

        submission = ScoreSubmission.query.filter_by(
            judge_id=assignment.judge_id,
            candidate_id=candidate_id,
            component_id=component.id,
            status="submitted"
        ).first()

        if not submission:
            return {
                "complete": False,
                "score": None,
                "submitted_judges": len(judge_scores),
                "required_judges": len(active_assignments),
                "reason": (
                    f"Waiting for {assignment.judge.name}'s "
                    "submitted score sheet."
                )
            }

        judge_score = calculate_one_judge_component_score(
            submission
        )

        if judge_score is None:
            return {
                "complete": False,
                "score": None,
                "submitted_judges": len(judge_scores),
                "required_judges": len(active_assignments),
                "reason": (
                    f"{assignment.judge.name}'s score sheet "
                    "is incomplete or has invalid criterion weights."
                )
            }

        judge_scores.append(judge_score)

    average_score = sum(judge_scores) / len(judge_scores)

    return {
        "complete": True,
        "score": round_score(average_score),
        "submitted_judges": len(judge_scores),
        "required_judges": len(active_assignments),
        "reason": None
    }


# =========================================================
# FINAL NIGHT CALCULATION
# =========================================================

def calculate_final_night(candidate_id):
    """
    Calculates the weighted Final Night score.

    Production Number       15%
    Professional Attire     15%
    Evening Gown and Suit   25%
    Preliminary Q&A         45%

    Final Q&A is excluded here.
    """

    components = CompetitionComponent.query.filter(
        CompetitionComponent.group_name == "final_night",
        CompetitionComponent.is_active.is_(True),
        CompetitionComponent.name != FINAL_QA_COMPONENT_NAME
    ).all()

    if not components:
        return {
            "complete": False,
            "score": None,
            "components": [],
            "reason": "No active Final Night components found."
        }

    component_results = []
    weighted_total = 0.0
    total_weight = 0.0

    for component in components:

        weight_record = ComponentWeight.query.filter_by(
            component_id=component.id
        ).first()

        if not weight_record:
            return {
                "complete": False,
                "score": None,
                "components": component_results,
                "reason": (
                    f"Missing weight for {component.name}."
                )
            }

        weight = float(weight_record.weight_percent)

        result = calculate_component_score(
            candidate_id,
            component
        )

        component_results.append({
            "component": component.name,
            "weight": weight,
            "score": result["score"],
            "complete": result["complete"],
            "reason": result["reason"],
        })

        if not result["complete"]:
            return {
                "complete": False,
                "score": None,
                "components": component_results,
                "reason": result["reason"]
            }

        weighted_total += result["score"] * weight / 100.0
        total_weight += weight

    if abs(total_weight - 100.0) > 0.01:
        return {
            "complete": False,
            "score": None,
            "components": component_results,
            "reason": (
                "Final Night component weights must total 100%. "
                f"Current total: {total_weight:.2f}%."
            )
        }

    return {
        "complete": True,
        "score": round_score(weighted_total),
        "components": component_results,
        "reason": None
    }


# =========================================================
# FINAL Q&A CALCULATION
# =========================================================

def calculate_final_qa(candidate_id):
    """
    Calculates the average judge score for Final Q&A.
    This is used only for Top 3 candidates.
    """

    component = CompetitionComponent.query.filter_by(
        name=FINAL_QA_COMPONENT_NAME,
        is_active=True
    ).first()

    if not component:
        return {
            "complete": False,
            "score": None,
            "reason": "Final Q&A component is not configured."
        }

    return calculate_component_score(
        candidate_id,
        component
    )


# =========================================================
# QUALIFYING SCORE
# =========================================================

def calculate_qualifying_score(candidate_id):
    """
    Calculates the qualifying score used to select the Top 3.

    MCC:         30%
    Main:        30%
    Final Night: 40%
    """

    mcc = calculate_activity_group(
        candidate_id,
        "mcc"
    )

    main = calculate_activity_group(
        candidate_id,
        "main"
    )

    final_night = calculate_final_night(
        candidate_id
    )

    details = {
        "mcc": mcc,
        "main": main,
        "final_night": final_night,
    }

    if not mcc["complete"]:
        return {
            "complete": False,
            "score": None,
            "details": details,
            "reason": mcc["reason"]
        }

    if not main["complete"]:
        return {
            "complete": False,
            "score": None,
            "details": details,
            "reason": main["reason"]
        }

    if not final_night["complete"]:
        return {
            "complete": False,
            "score": None,
            "details": details,
            "reason": final_night["reason"]
        }

    mcc_weight = get_group_weight("mcc")
    main_weight = get_group_weight("main")
    final_weight = get_group_weight("final_night")

    total_group_weight = (
        mcc_weight + main_weight + final_weight
    )

    if abs(total_group_weight - 100.0) > 0.01:
        return {
            "complete": False,
            "score": None,
            "details": details,
            "reason": (
                "Qualifying group weights must total 100%. "
                f"Current total: {total_group_weight:.2f}%."
            )
        }

    qualifying_score = (
        mcc["score"] * mcc_weight / 100.0
        + main["score"] * main_weight / 100.0
        + final_night["score"] * final_weight / 100.0
    )

    return {
        "complete": True,
        "score": round_score(qualifying_score),
        "details": details,
        "reason": None
    }


# =========================================================
# FINAL RANKING HELPER
# =========================================================

def calculate_final_rankings(top_three):
    """
    Calculates Final Q&A and final scores for the selected Top 3.
    """

    for item in top_three:

        item["is_top_three"] = True

        final_qa = calculate_final_qa(
            item["candidate"].id
        )

        item["final_qa_complete"] = final_qa["complete"]
        item["final_qa_score"] = final_qa["score"]
        item["final_qa_reason"] = final_qa["reason"]

        if final_qa["complete"]:

            final_score = (
                item["qualifying_score"] * TOP_THREE_WEIGHT / 100.0
                + final_qa["score"] * FINAL_QA_WEIGHT / 100.0
            )

            item["final_score"] = round_score(final_score)

        else:
            item["final_score"] = None

        item["final_rank"] = None

    final_ranked = [
        item
        for item in top_three
        if item["final_score"] is not None
    ]

    final_ranked.sort(
        key=lambda item: item["final_score"],
        reverse=True
    )

    for rank, item in enumerate(final_ranked, start=1):
        item["final_rank"] = rank

    return final_ranked


# =========================================================
# TOP THREE SELECTION AND TIE DETECTION
# =========================================================

def calculate_division_results(division):
    """
    Calculates qualifying rankings for one division.

    If candidates are tied for the third qualifying position,
    automatic Top 3 selection is suspended.

    The Organizing Committee must record a separate decision
    before Final Q&A calculations can proceed for that division.
    """

    candidates = get_active_candidates(division)

    candidate_results = []

    for candidate in candidates:

        qualifying = calculate_qualifying_score(
            candidate.id
        )

        candidate_results.append({
            "candidate": candidate,
            "qualifying_complete": qualifying["complete"],
            "qualifying_score": qualifying["score"],
            "qualifying_details": qualifying["details"],
            "qualifying_reason": qualifying["reason"],
            "is_top_three": False,
            "final_qa_complete": False,
            "final_qa_score": None,
            "final_qa_reason": None,
            "final_score": None,
            "final_rank": None,
        })

    complete_candidates = [
        item
        for item in candidate_results
        if item["qualifying_complete"]
    ]

    complete_candidates.sort(
        key=lambda item: (
            -item["qualifying_score"],
            item["candidate"].full_name.lower()
        )
    )

    tie_pending = False
    tie_resolved = False
    tie_candidates = []
    tie_decision = None
    top_three = []

    # -----------------------------------------------------
    # CHECK FOR A TIE AT THE THIRD QUALIFYING POSITION
    # -----------------------------------------------------

    if len(complete_candidates) >= 3:

        third_place_score = complete_candidates[2]["qualifying_score"]

        tied_candidates = [
            item
            for item in complete_candidates
            if item["qualifying_score"] == third_place_score
        ]

        if len(tied_candidates) > 1:

            tie_candidate_ids = sorted(
                item["candidate"].id
                for item in tied_candidates
            )

            tie_candidates = tied_candidates

            tie_decision = get_matching_tie_decision(
                division,
                third_place_score,
                tie_candidate_ids
            )

            if (
                tie_decision
                and tie_decision.status == "resolved"
                and tie_decision.selected_candidate_id in tie_candidate_ids
            ):
                tie_resolved = True

                first_two = complete_candidates[:2]

                selected_candidate = next(
                    (
                        item
                        for item in tied_candidates
                        if item["candidate"].id
                        == tie_decision.selected_candidate_id
                    ),
                    None
                )

                if selected_candidate:
                    top_three = first_two + [selected_candidate]

            else:
                tie_pending = True
                top_three = []

        else:
            top_three = complete_candidates[:3]

    else:
        top_three = complete_candidates[:3]

    # -----------------------------------------------------
    # MARK THE SELECTED TOP THREE
    # -----------------------------------------------------

    for item in top_three:
        item["is_top_three"] = True

    # -----------------------------------------------------
    # FINAL Q&A AND FINAL RANKINGS
    # -----------------------------------------------------

    if tie_pending:
        final_ranked = []

    else:
        final_ranked = calculate_final_rankings(top_three)

    return {
        "division": division,
        "candidates": candidate_results,
        "top_three": top_three,
        "final_rankings": final_ranked,

        "tie_pending": tie_pending,
        "tie_resolved": tie_resolved,
        "tie_candidates": tie_candidates,
        "tie_decision": tie_decision,

        "tie_message": (
            "A tie exists for the third qualifying position. "
            "The Organizing Committee must record its decision "
            "before the Top 3 can be confirmed."
            if tie_pending else None
        ),
    }


# =========================================================
# ALL DIVISION RESULTS
# =========================================================

def calculate_all_results():
    """
    Returns separate Ambassador and Ambassadress results.
    """

    return {
        division: calculate_division_results(division)
        for division in REQUIRED_DIVISIONS
    }