
import re
import streamlit as st

from modules.profile import get_user_profile


# ==========================================================
# SKILL DICTIONARY
# ==========================================================

SKILL_ALIASES = {
    "Python": ["python", "python programming"],
    "SQL": ["sql", "structured query language"],
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "Excel": ["excel", "microsoft excel", "ms excel"],
    "Advanced Excel": ["advanced excel"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Looker": ["looker"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Matplotlib": ["matplotlib"],
    "Seaborn": ["seaborn"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "Statistics": ["statistics", "statistical analysis"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Data Visualization": ["data visualization"],
    "R": ["r programming", "r language"],
    "Java": ["java"],
    "C++": ["c++"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "Google Cloud": ["google cloud", "gcp"],
    "Git": ["git"],
    "GitHub": ["github"],
    "Docker": ["docker"],
    "TensorFlow": ["tensorflow"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "NLP": ["nlp", "natural language processing"],
    "Artificial Intelligence": ["artificial intelligence"],
    "ETL": ["etl"],
    "Data Engineering": ["data engineering"],
    "Big Data": ["big data"],
}


# ==========================================================
# ROLE CATEGORIES
# ==========================================================

ROLE_ALIASES = {
    "Data Analyst": [
        "data analyst",
        "data analytics analyst",
        "analytics analyst",
        "junior data analyst"
    ],
    "Business Analyst": [
        "business analyst",
        "business analytics analyst"
    ],
    "Data Scientist": [
        "data scientist",
        "junior data scientist"
    ],
    "Data Engineer": [
        "data engineer",
        "junior data engineer"
    ],
    "Business Intelligence": [
        "business intelligence",
        "bi analyst",
        "bi developer"
    ],
    "Machine Learning Engineer": [
        "machine learning engineer",
        "ml engineer"
    ],
    "Software Developer": [
        "software developer",
        "software engineer",
        "application developer"
    ],
    "Python Developer": [
        "python developer",
        "python programmer"
    ],
    "Web Developer": [
        "web developer",
        "frontend developer",
        "backend developer",
        "full stack developer"
    ]
}


RELATED_ROLES = {
    frozenset(["Data Analyst", "Business Analyst"]): 65,
    frozenset(["Data Analyst", "Business Intelligence"]): 70,
    frozenset(["Data Analyst", "Data Scientist"]): 55,
    frozenset(["Data Scientist", "Machine Learning Engineer"]): 65,
    frozenset(["Data Engineer", "Data Scientist"]): 50,
    frozenset(["Python Developer", "Software Developer"]): 70,
}


# ==========================================================
# TEXT HELPERS
# ==========================================================

def clean_text(value):

    if value is None:
        return ""

    if isinstance(value, (list, tuple, set)):
        return ", ".join(
            str(item).strip()
            for item in value
            if item is not None
        )

    return str(value).strip()


def normalize_text(value):

    value = clean_text(value).lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)

    return " ".join(value.split())


def contains_phrase(text, phrase):

    text = clean_text(text).lower()
    phrase = clean_text(phrase).lower()

    if not text or not phrase:
        return False

    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(phrase)
        + r"(?![a-z0-9])"
    )

    return bool(re.search(pattern, text))


def get_value(data, *keys, default=""):

    if not isinstance(data, dict):
        return default

    for key in keys:

        value = data.get(key)

        if value is not None and clean_text(value):
            return value

    return default


# ==========================================================
# SKILL NORMALIZATION
# ==========================================================

def canonical_skill(value):

    normalized = normalize_text(value)

    for skill, aliases in SKILL_ALIASES.items():

        if normalized == normalize_text(skill):
            return skill

        for alias in aliases:

            if normalized == normalize_text(alias):
                return skill

    return clean_text(value)


def extract_known_skills(text):

    text = clean_text(text)

    found = []

    for skill, aliases in SKILL_ALIASES.items():

        search_terms = [skill] + aliases

        for term in search_terms:

            if contains_phrase(text, term):

                found.append(skill)
                break

    return found


def parse_skill_list(raw_skills):

    if isinstance(raw_skills, (list, tuple, set)):

        parts = list(raw_skills)

    else:

        raw_skills = clean_text(raw_skills)

        if not raw_skills:
            return []

        parts = re.split(r"[,;\n|]+", raw_skills)

    skills = []

    for part in parts:

        part = clean_text(part)

        if not part:
            continue

        detected = extract_known_skills(part)

        if detected:
            skills.extend(detected)
        else:
            skills.append(canonical_skill(part))

    unique = {}

    for skill in skills:

        key = normalize_text(skill)

        if key:
            unique[key] = skill

    return sorted(
        unique.values(),
        key=str.lower
    )


def parse_user_skills(raw_skills):

    return parse_skill_list(raw_skills)


# ==========================================================
# JOB REQUIRED SKILLS
# ==========================================================

def get_job_required_skills(opportunity):

    required_text = get_value(
        opportunity,
        "required_skills",
        "skills",
        "job_skills"
    )

    description = get_value(
        opportunity,
        "job_description",
        "description"
    )

    if required_text:

        return {
            "skills": parse_skill_list(required_text),
            "source": "Explicitly provided skills"
        }

    if description:

        inferred = extract_known_skills(description)

        return {
            "skills": sorted(
                set(inferred),
                key=str.lower
            ),
            "source": "Inferred from job description"
        }

    return {
        "skills": [],
        "source": "Not available"
    }


# ==========================================================
# SKILL MATCHING
# ==========================================================

def calculate_skill_match(user_skills, job_skills):

    user_map = {
        normalize_text(skill): skill
        for skill in user_skills
    }

    job_map = {
        normalize_text(skill): skill
        for skill in job_skills
    }

    if not job_map:
        return None, [], []

    matched_keys = set(user_map).intersection(job_map)
    missing_keys = set(job_map).difference(user_map)

    percentage = (
        len(matched_keys) / len(job_map)
    ) * 100

    matched = [
        job_map[key]
        for key in sorted(matched_keys)
    ]

    missing = [
        job_map[key]
        for key in sorted(missing_keys)
    ]

    return round(percentage, 2), matched, missing


# ==========================================================
# ROLE DETECTION
# ==========================================================

def detect_role_family(role_text):

    role_text = clean_text(role_text)

    if not role_text:
        return None

    matches = []

    for family, aliases in ROLE_ALIASES.items():

        for alias in aliases:

            if contains_phrase(role_text, alias):
                matches.append((len(alias), family))

    if matches:

        matches.sort(reverse=True)

        return matches[0][1]

    return None


# ==========================================================
# ROLE MATCHING
# ==========================================================

def calculate_role_match(target_role, job_title):

    target_role = clean_text(target_role)
    job_title = clean_text(job_title)

    if not target_role or not job_title:
        return None

    target_family = detect_role_family(target_role)
    job_family = detect_role_family(job_title)

    if target_family and job_family:

        if target_family == job_family:
            return 100.0

        related_score = RELATED_ROLES.get(
            frozenset([target_family, job_family])
        )

        return float(related_score or 0)

    if target_family or job_family:
        return 0.0

    ignored_words = {
        "junior", "senior", "intern",
        "internship", "trainee", "entry",
        "level", "associate", "fresher",
        "remote", "hybrid", "full", "time"
    }

    target_words = set(normalize_text(target_role).split())
    job_words = set(normalize_text(job_title).split())

    target_words -= ignored_words
    job_words -= ignored_words

    if not target_words or not job_words:
        return None

    overlap = target_words.intersection(job_words)

    score = (
        len(overlap) / len(target_words)
    ) * 100

    return round(score, 2)


# ==========================================================
# LOCATION MATCHING
# ==========================================================

def calculate_location_match(
    preferred_location,
    job_location,
    job_type
):

    preferred_location = normalize_text(preferred_location)
    job_location = normalize_text(job_location)
    job_type = normalize_text(job_type)

    if not preferred_location:
        return None

    if preferred_location == "remote":

        return 100.0 if job_type == "remote" else 0.0

    if job_type == "remote":
        return 100.0

    if not job_location:
        return None

    if preferred_location == job_location:
        return 100.0

    if (
        preferred_location in job_location
        or job_location in preferred_location
    ):
        return 100.0

    # Handle multiple preferred locations.
    preferred_parts = [
        item.strip()
        for item in preferred_location.split(",")
        if item.strip()
    ]

    if any(
        part in job_location
        for part in preferred_parts
    ):
        return 100.0

    return 0.0


# ==========================================================
# JOB TYPE MATCHING
# ==========================================================

def calculate_job_type_match(
    preferred_job_type,
    actual_job_type
):

    preferred = normalize_text(preferred_job_type)
    actual = normalize_text(actual_job_type)

    if not preferred or preferred == "any":
        return None

    if not actual:
        return None

    aliases = {
        "internship": ["internship", "intern"],
        "full time": ["full time", "fulltime"],
        "part time": ["part time", "parttime"],
        "remote": ["remote"],
        "contract": ["contract", "contractual"]
    }

    preferred_terms = aliases.get(
        preferred,
        [preferred]
    )

    actual_terms = aliases.get(
        actual,
        [actual]
    )

    for term in preferred_terms:

        if term in actual_terms:
            return 100.0

    return 0.0


# ==========================================================
# MATCH CONFIDENCE
# ==========================================================

def calculate_match_confidence(
    skill_source,
    job_skills,
    role_score,
    location_score,
    job_type_score
):

    if not job_skills:
        return {
            "level": "Insufficient",
            "score": 0,
            "reason": "Job skill information is unavailable."
        }

    confidence = 60

    if skill_source == "Explicitly provided skills":
        confidence += 25

    elif skill_source == "Inferred from job description":
        confidence += 10

    if role_score is not None:
        confidence += 5

    if location_score is not None:
        confidence += 5

    if job_type_score is not None:
        confidence += 5

    confidence = min(confidence, 100)

    if confidence >= 85:
        level = "High"

    elif confidence >= 65:
        level = "Medium"

    else:
        level = "Low"

    return {
        "level": level,
        "score": confidence,
        "reason": (
            "Based on the availability and quality "
            "of job information."
        )
    }


# ==========================================================
# MATCH REASONS
# ==========================================================

def generate_match_reasons(result):

    reasons = []

    skill_score = result["skill_score"]
    role_score = result["role_score"]
    location_score = result["location_score"]
    job_type_score = result["job_type_score"]

    if skill_score is not None:

        if skill_score >= 75:
            reasons.append(
                "Most recognized job skills match your profile."
            )

        elif skill_score >= 40:
            reasons.append(
                "Some important job skills match your profile."
            )

        else:
            reasons.append(
                "Several required skills may need improvement."
            )

    if role_score is not None:

        if role_score >= 80:
            reasons.append(
                "The job role closely matches your target role."
            )

        elif role_score >= 50:
            reasons.append(
                "The job belongs to a related career category."
            )

        else:
            reasons.append(
                "The job title differs from your target role."
            )

    if location_score == 100:
        reasons.append(
            "The job location matches your preference."
        )

    elif location_score == 0:
        reasons.append(
            "The job location does not match your preference."
        )

    if job_type_score == 100:
        reasons.append(
            "The job type matches your preference."
        )

    elif job_type_score == 0:
        reasons.append(
            "The job type differs from your preference."
        )

    if not reasons:
        reasons.append(
            "Not enough information to generate detailed reasons."
        )

    return reasons


# ==========================================================
# FINAL MATCH SCORE
# ==========================================================

def calculate_job_match(
    profile,
    opportunity,
    preferred_location="",
    preferred_job_type="Any"
):

    user_skills = parse_user_skills(
        profile.get("skills")
    )

    job_skill_data = get_job_required_skills(
        opportunity
    )

    job_skills = job_skill_data["skills"]

    skill_score, matched, missing = calculate_skill_match(
        user_skills,
        job_skills
    )

    role_score = calculate_role_match(
        get_value(profile, "target_role"),
        get_value(
            opportunity,
            "job_title",
            "title",
            "role"
        )
    )

    location_score = calculate_location_match(
        preferred_location,
        get_value(opportunity, "location"),
        get_value(opportunity, "job_type")
    )

    job_type_score = calculate_job_type_match(
        preferred_job_type,
        get_value(opportunity, "job_type")
    )

    # Weighted scoring.
    # Skills: 65%
    # Role: 20%
    # Location: 10%
    # Job Type: 5%

    components = []

    if skill_score is not None:
        components.append((skill_score, 65))

    if role_score is not None:
        components.append((role_score, 20))

    if location_score is not None:
        components.append((location_score, 10))

    if job_type_score is not None:
        components.append((job_type_score, 5))

    if skill_score is None:

        final_score = None

    else:

        available_weight = sum(
            weight for _, weight in components
        )

        final_score = sum(
            score * weight
            for score, weight in components
        ) / available_weight

        final_score = round(final_score, 2)

    confidence = calculate_match_confidence(
        job_skill_data["source"],
        job_skills,
        role_score,
        location_score,
        job_type_score
    )

    result = {
        "score": final_score,
        "skill_score": skill_score,
        "role_score": role_score,
        "location_score": location_score,
        "job_type_score": job_type_score,
        "matched_skills": matched,
        "missing_skills": missing,
        "user_skills": user_skills,
        "job_skills": job_skills,
        "skill_source": job_skill_data["source"],
        "confidence": confidence,
    }

    result["match_reasons"] = generate_match_reasons(
        result
    )

    return result


# ==========================================================
# MATCH CATEGORY
# ==========================================================

def get_match_category(score):

    if score is None:
        return "Insufficient Data"

    if score >= 75:
        return "Strong Match"

    if score >= 50:
        return "Moderate Match"

    return "Low Match"


# ==========================================================
# MATCH ANALYSIS DISPLAY
# ==========================================================

def render_match_details(result):

    score = result["score"]

    if score is None:

        st.warning(
            "Match score unavailable. This job does not "
            "contain enough recognizable skill information."
        )

        st.write(
            "Add recognizable required skills to the job "
            "listing to calculate a meaningful score."
        )

    else:

        category = get_match_category(score)

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Overall Match",
                f"{score:.1f}%"
            )

        with col2:
            st.metric(
                "Match Category",
                category
            )

        st.progress(
            max(0.0, min(1.0, score / 100))
        )

    st.divider()

    st.write("**Matching Breakdown**")

    breakdown = [
        ("Skills", result["skill_score"]),
        ("Target Role", result["role_score"]),
        ("Preferred Location", result["location_score"]),
        ("Job Type", result["job_type_score"])
    ]

    for label, value in breakdown:

        if value is None:
            st.write(f"**{label}:** Not included")

        else:
            st.write(f"**{label}:** {value:.1f}%")

    st.divider()

    st.write("**Why this job matches**")

    for reason in result["match_reasons"]:
        st.write(f"- {reason}")

    st.divider()

    confidence = result["confidence"]

    st.write("**Match Data Confidence**")

    st.metric(
        "Confidence Level",
        confidence["level"],
        f"{confidence['score']} / 100"
    )

    st.caption(confidence["reason"])

    st.divider()

    st.write("**Matched Skills**")

    if result["matched_skills"]:

        st.success(
            ", ".join(result["matched_skills"])
        )

    else:

        st.info("No matching skills found.")

    st.write("**Missing Skills**")

    if result["missing_skills"]:

        st.warning(
            ", ".join(result["missing_skills"])
        )

    else:

        st.success(
            "All recognized job skills are matched."
        )

    st.caption(
        f"Job skill data: {result['skill_source']}"
    )

    if result["skill_source"] == "Inferred from job description":

        st.info(
            "These skills were detected as mentions in the "
            "description. They may not all be mandatory requirements."
        )


# ==========================================================
# MAIN JOB MATCHING SECTION
# ==========================================================

def render_job_match_analysis(user_id, opportunities):

    st.subheader("🎯 Smart Job Matching V3")

    st.caption(
        "Find relevant opportunities through skill, role, "
        "location and job-type compatibility analysis."
    )

    profile = get_user_profile(user_id)

    if not profile:

        st.error(
            "Unable to load your professional profile."
        )
        return

    user_skills = parse_user_skills(
        profile.get("skills")
    )

    if not user_skills:

        st.warning(
            "Please add your technical skills in "
            "My Professional Profile before using Job Matching."
        )
        return

    if not opportunities:

        st.info(
            "No job opportunities available for matching. "
            "Add or import job listings first."
        )
        return

    # ------------------------------------------------------
    # USER PREFERENCES
    # ------------------------------------------------------

    st.markdown("### Matching Preferences")

    st.caption(
        "These preferences are used for this analysis. "
        "They do not change your saved profile."
    )

    col1, col2 = st.columns(2)

    with col1:

        preferred_location = st.text_input(
            "Preferred Job Location",
            placeholder="Example: Faridabad, Delhi, Remote",
            key="matching_preferred_location"
        )

    with col2:

        preferred_job_type = st.selectbox(
            "Preferred Job Type",
            [
                "Any",
                "Internship",
                "Full-time",
                "Part-time",
                "Remote",
                "Contract"
            ],
            key="matching_preferred_job_type"
        )

    st.divider()

    # ------------------------------------------------------
    # CALCULATE MATCHES
    # ------------------------------------------------------

    results = []

    for opportunity in opportunities:

        match = calculate_job_match(
            profile,
            opportunity,
            preferred_location,
            preferred_job_type
        )

        results.append({
            "opportunity": opportunity,
            "match": match
        })

    results.sort(
        key=lambda item: (
            item["match"]["score"] is not None,
            item["match"]["score"]
            if item["match"]["score"] is not None
            else -1,
            item["match"]["skill_score"]
            if item["match"]["skill_score"] is not None
            else -1,
            item["match"]["confidence"]["score"]
        ),
        reverse=True
    )

    scored_results = [
        item for item in results
        if item["match"]["score"] is not None
    ]

    # ------------------------------------------------------
    # SUMMARY METRICS
    # ------------------------------------------------------

    strong_matches = sum(
        item["match"]["score"] >= 75
        for item in scored_results
    )

    moderate_matches = sum(
        50 <= item["match"]["score"] < 75
        for item in scored_results
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Jobs Analyzed",
        len(results)
    )

    col2.metric(
        "Jobs With Scores",
        len(scored_results)
    )

    col3.metric(
        "Strong Matches",
        strong_matches
    )

    col4.metric(
        "Moderate Matches",
        moderate_matches
    )

    st.divider()

    # ------------------------------------------------------
    # ADVANCED FILTERS
    # ------------------------------------------------------

    st.markdown("### Filter Recommendations")

    col1, col2 = st.columns(2)

    with col1:

        category_filter = st.selectbox(
            "Match Category",
            [
                "All",
                "Strong Match",
                "Moderate Match",
                "Low Match"
            ],
            key="matching_category_filter"
        )

    with col2:

        minimum_score = st.slider(
            "Minimum Match Score",
            min_value=0,
            max_value=100,
            value=0,
            step=5,
            key="matching_minimum_score"
        )

    filtered_results = []

    for item in scored_results:

        score = item["match"]["score"]
        category = get_match_category(score)

        if category_filter != "All":
            if category != category_filter:
                continue

        if score < minimum_score:
            continue

        filtered_results.append(item)

    st.caption(
        f"Showing {len(filtered_results)} of "
        f"{len(scored_results)} scored opportunities."
    )

    st.divider()

    # ------------------------------------------------------
    # RECOMMENDED OPPORTUNITIES
    # ------------------------------------------------------

    st.markdown("### Recommended Opportunities")

    if not filtered_results:

        st.info(
            "No opportunities match the selected filters. "
            "Try changing the category or minimum score."
        )

    else:

        for index, item in enumerate(
            filtered_results[:15],
            start=1
        ):

            opportunity = item["opportunity"]
            match = item["match"]

            job_title = get_value(
                opportunity,
                "job_title",
                "title",
                "role",
                default="Unknown Role"
            )

            company = get_value(
                opportunity,
                "company_name",
                "company",
                default="Unknown Company"
            )

            location = get_value(
                opportunity,
                "location",
                default="Location not specified"
            )

            job_type = get_value(
                opportunity,
                "job_type",
                default="Not specified"
            )

            with st.container(border=True):

                col1, col2 = st.columns([4, 1])

                with col1:

                    st.write(
                        f"**#{index} {job_title}**"
                    )

                    st.caption(
                        f"{company} • {location}"
                    )

                    st.caption(
                        f"Job Type: {job_type}"
                    )

                with col2:

                    st.metric(
                        "Match",
                        f"{match['score']:.1f}%"
                    )

                st.progress(
                    max(
                        0.0,
                        min(1.0, match["score"] / 100)
                    )
                )

                category = get_match_category(
                    match["score"]
                )

                st.write(
                    f"**{category}** · "
                    f"Confidence: {match['confidence']['level']}"
                )

                with st.expander(
                    "View Detailed Match Analysis"
                ):

                    render_match_details(match)

                job_url = get_value(
                    opportunity,
                    "job_url",
                    "url"
                )

                if job_url and str(job_url).startswith(
                    ("https://", "http://")
                ):

                    st.link_button(
                        "Open Job Posting",
                        job_url
                    )

    # ------------------------------------------------------
    # INSUFFICIENT DATA
    # ------------------------------------------------------

    insufficient = len(results) - len(scored_results)

    if insufficient:

        st.info(
            f"{insufficient} job(s) could not be scored "
            "because recognizable skill information was unavailable."
        )

    # ------------------------------------------------------
    # SCORING EXPLANATION
    # ------------------------------------------------------

    with st.expander(
        "How does Smart Job Matching V3 work?"
    ):

        st.write(
            "**Skills: 65%** — Compares your technical skills "
            "with the skills mentioned in the job."
        )

        st.write(
            "**Target Role: 20%** — Compares your target role "
            "with the job title and related role categories."
        )

        st.write(
            "**Preferred Location: 10%** — Checks whether "
            "the job location matches your preference."
        )

        st.write(
            "**Job Type: 5%** — Checks whether the job type "
            "matches your selected preference."
        )

        st.write(
            "**Match Confidence** — Indicates the quality "
            "and availability of information used in the analysis."
        )

        st.caption(
            "Unavailable scoring components are excluded and "
            "the remaining weights are proportionally adjusted. "
            "This is a transparent rule-based system, not an "
            "ML prediction or a guarantee of selection."
        )
