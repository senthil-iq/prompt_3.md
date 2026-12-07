from pathlib import Path

import pandas as pd
import streamlit as st


DATA_PATH = Path(__file__).with_name("placements.csv.csv")
REQUIRED_COLUMNS = {
    "student_id",
    "branch",
    "cgpa",
    "aptitude_score",
    "coding_score",
    "skills",
    "target_role",
}

ROLE_SKILLS = {
    "Cloud Engineer": ["Linux", "Networking", "AWS", "Docker", "Python"],
    "Data Analyst": ["SQL", "Python", "Statistics", "Excel", "Power BI", "Tableau"],
    "Data Scientist": ["Python", "SQL", "Statistics", "Machine Learning", "Pandas"],
    "Embedded Engineer": ["C", "Embedded C", "Microcontrollers", "RTOS", "Circuit Design"],
    "Astronaut": ["Physics", "Mathematics", "Teamwork", "Communication", "Python"],
    "Software Developer": ["Python", "Java", "DSA", "Git", "SQL"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "React", "Git"],
}


def parse_skills(value):
    if pd.isna(value):
        return []
    return [skill.strip() for skill in str(value).split(";") if skill.strip()]


def required_skills_for(role):
    normalized_role = str(role).strip().casefold()
    for role_name, skills in ROLE_SKILLS.items():
        if role_name.casefold() == normalized_role:
            return skills
    return []


def analyze_student(row):
    required_skills = required_skills_for(row["target_role"])
    student_skills = parse_skills(row["skills"])
    student_skill_lookup = {skill.casefold() for skill in student_skills}
    matched_skills = [
        skill for skill in required_skills if skill.casefold() in student_skill_lookup
    ]
    missing_skills = [
        skill for skill in required_skills if skill.casefold() not in student_skill_lookup
    ]
    readiness_score = round(100 * len(matched_skills) / len(required_skills)) if required_skills else 0

    if missing_skills:
        gaps = ", ".join(missing_skills[:4])
        report = (
            f"You have a {readiness_score}% skills match for {row['target_role']}. "
            f"Your experience with {', '.join(matched_skills[:3]) or 'your current skills'} "
            f"is a useful starting point. Focus next on {gaps}"
            f"{' and other role skills' if len(missing_skills) > 4 else ''}. "
            "Steady practice and small projects can help you close these gaps."
        )
    else:
        report = (
            f"You have a 100% skills match for {row['target_role']}. "
            "Your listed skills cover this role's key requirements. Keep building "
            "confidence through practical projects and interview practice; your "
            "consistent effort puts you in a strong position to take the next step."
        )

    return {
        "readiness_score": readiness_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "readiness_report": report,
    }


def resource_type_for(skill):
    if skill in {"DSA", "Statistics", "Mathematics", "Physics"}:
        return "practice exercises"
    if skill in {"Git", "Linux", "Networking", "RTOS", "Microcontrollers"}:
        return "hands-on lab"
    if skill in {"AWS", "Docker", "React", "Power BI", "Tableau", "Pandas"}:
        return "guided project"
    return "online course"


def learning_path(analysis, role):
    practice_skills = analysis["missing_skills"][:]
    if len(practice_skills) < 3:
        practice_skills.extend(
            skill
            for skill in required_skills_for(role)
            if skill not in practice_skills
        )
    return [
        {
            "step": step,
            "skill": skill,
            "resource_type": resource_type_for(skill),
        }
        for step, skill in enumerate(practice_skills[:3], start=1)
    ]


def load_placements():
    if not DATA_PATH.is_file():
        st.error(f"Could not find the placements dataset: {DATA_PATH.name}")
        st.stop()

    try:
        data = pd.read_csv(DATA_PATH)
    except (OSError, pd.errors.ParserError, UnicodeDecodeError) as error:
        st.error(f"Could not read the placements dataset: {error}")
        st.stop()

    missing_columns = REQUIRED_COLUMNS.difference(data.columns)
    if missing_columns:
        st.error(f"The placements dataset is missing columns: {', '.join(sorted(missing_columns))}")
        st.stop()
    if data.empty:
        st.error("The placements dataset contains no student records.")
        st.stop()
    return data


st.set_page_config(page_title="Career Readiness", page_icon="🎯", layout="wide")
st.title("🎯 Career Readiness Dashboard")
st.caption("Explore role-specific skill matches, readiness reports, and practical next steps.")

placements = load_placements()
analysis_by_id = {
    row["student_id"]: analyze_student(row)
    for _, row in placements.iterrows()
}

leaderboard = placements.copy()
leaderboard["readiness_score"] = leaderboard["student_id"].map(
    lambda student_id: analysis_by_id[student_id]["readiness_score"]
)
leaderboard = leaderboard.sort_values(
    ["readiness_score", "student_id"], ascending=[False, True]
).reset_index(drop=True)
leaderboard.insert(0, "rank", range(1, len(leaderboard) + 1))

leaderboard_tab, report_tab = st.tabs(["Leaderboard", "Individual report"])

with leaderboard_tab:
    st.subheader("Readiness leaderboard")
    st.caption("Scores reflect the percentage of defined target-role skills listed by each student.")
    st.dataframe(
        leaderboard[
            ["rank", "student_id", "branch", "target_role", "readiness_score"]
        ],
        hide_index=True,
        use_container_width=True,
    )

    export = leaderboard.copy()
    export["matched_skills"] = export["student_id"].map(
        lambda student_id: "; ".join(analysis_by_id[student_id]["matched_skills"])
    )
    export["missing_skills"] = export["student_id"].map(
        lambda student_id: "; ".join(analysis_by_id[student_id]["missing_skills"])
    )
    export["readiness_report"] = export["student_id"].map(
        lambda student_id: analysis_by_id[student_id]["readiness_report"]
    )
    st.download_button(
        "Export batch summary as CSV",
        data=export.to_csv(index=False).encode("utf-8"),
        file_name="career_readiness_summary.csv",
        mime="text/csv",
    )

with report_tab:
    student_ids = placements["student_id"].astype(str).tolist()
    selected_id = st.selectbox("Choose a student", student_ids)
    student = placements.loc[placements["student_id"].astype(str) == selected_id].iloc[0]
    analysis = analysis_by_id[student["student_id"]]

    st.subheader(f"Readiness report: {selected_id}")
    metric, role, branch = st.columns(3)
    metric.metric("Readiness score", f"{analysis['readiness_score']}%")
    role.metric("Target role", student["target_role"])
    branch.metric("Branch", student["branch"])

    st.write(analysis["readiness_report"])
    st.caption(f"Report: {len(analysis['readiness_report'].split())} words (maximum 120).")

    matched_column, missing_column = st.columns(2)
    with matched_column:
        st.markdown("**Skills already listed**")
        if analysis["matched_skills"]:
            st.write(", ".join(analysis["matched_skills"]))
        else:
            st.write("No required role skills listed yet.")
    with missing_column:
        st.markdown("**Skills to build**")
        if analysis["missing_skills"]:
            st.write(", ".join(analysis["missing_skills"]))
        else:
            st.write("No gaps against the defined role skills.")

    st.markdown("**3-step learning path (JSON)**")
    path_json = learning_path(analysis, student["target_role"])
    st.json(path_json)
