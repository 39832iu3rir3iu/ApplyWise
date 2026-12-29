
import re
from pathlib import Path
from collections import Counter
from pypdf import PdfReader

import pandas as pd
import streamlit as st

from config import RESUME_DIR
from modules.resumes import get_resumes


# Skill dictionary with common variations
SKILL_ALIASES = {
    "Python": ["python", "python programming"],
    "SQL": ["sql", "structured query language"],
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "Excel": ["excel", "microsoft excel", "ms excel"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Matplotlib": ["matplotlib"],
    "Seaborn": ["seaborn"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "Statistics": ["statistics", "statistical analysis"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Data Visualization": ["data visualization", "visualization"],
    "ETL": ["etl", "extract transform load"],
    "Data Cleaning": ["data cleaning", "data preprocessing"],
    "Data Mining": ["data mining"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Git": ["git"],
    "GitHub": ["github"],
    "Jupyter Notebook": ["jupyter notebook", "jupyter"],
    "C++": ["c++"],
    "Java": ["java"],
    "JavaScript": ["javascript"],
    "HTML": ["html"],
    "CSS": ["css"],
    "Streamlit": ["streamlit"],
    "Flask": ["flask"],
    "Django": ["django"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "Google Cloud": ["google cloud", "gcp"],
    "PowerPoint": ["powerpoint", "ms powerpoint"],
    "Communication": ["communication skills"],
    "Problem Solving": ["problem solving", "problem-solving"],
    "Teamwork": ["teamwork", "team work"],
    "Analytical Thinking": ["analytical thinking"],
    "Time Management": ["time management"]
}


STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from",
    "are", "you", "your", "will", "have", "has", "had",
    "our", "their", "they", "them", "who", "what", "when",
    "where", "which", "while", "into", "about", "must",
    "should", "would", "could", "can", "may", "able",
    "work", "working", "experience", "years", "year",
    "using", "used", "use", "knowledge", "ability",
    "skills", "skill", "role", "team", "job", "candidate",
    "required", "preferred", "responsibilities", "requirements",
    "including", "such", "also", "good", "strong",
    "excellent", "understanding", "looking", "seeking",
    "support", "provide", "develop", "manage"
}


def extract_pdf_text(file_path):

    path = Path(file_path).resolve()
    allowed_dir = Path(RESUME_DIR).resolve()

    if allowed_dir not in path.parents:
        raise ValueError("Invalid resume file location.")

    if not path.is_file() or path.suffix.lower() != ".pdf":
        raise ValueError("Resume PDF file not found.")

    reader = PdfReader(str(path))

    if reader.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported.")

    if len(reader.pages) > 30:
        raise ValueError("Resume exceeds the 30-page analysis limit.")

    text = []

    for page in reader.pages:
        text.append(page.extract_text() or "")

    extracted_text = "\n".join(text).strip()

    if not extracted_text:
        raise ValueError(
            "No readable text found. Scanned PDFs need OCR support."
        )

    return extracted_text


def contains_phrase(text, phrase):

    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"

    return bool(re.search(pattern, text, re.IGNORECASE))


def extract_skills(text):

    found_skills = []

    for skill, aliases in SKILL_ALIASES.items():

        for alias in aliases:

            if contains_phrase(text, alias):
                found_skills.append(skill)
                break

    return sorted(set(found_skills))


def extract_keywords(text):

    words = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{1,}", text.lower())

    keywords = [
        word for word in words
        if word not in STOPWORDS and len(word) > 2
    ]

    return Counter(keywords)


def analyze_resume(resume_text, job_description):

    resume_skills = extract_skills(resume_text)

    jd_skills = extract_skills(job_description)

    matched_skills = sorted(
        set(resume_skills).intersection(jd_skills)
    )

    missing_skills = sorted(
        set(jd_skills) - set(resume_skills)
    )

    if jd_skills:

        skill_match = (
            len(matched_skills) / len(jd_skills)
        ) * 100

    else:
        skill_match = None

    resume_keywords = extract_keywords(resume_text)
    jd_keywords = extract_keywords(job_description)

    # Most frequent meaningful JD keywords
    important_keywords = [
        word for word, count in jd_keywords.most_common(20)
        if count >= 1
    ]

    keyword_results = []

    for keyword in important_keywords:

        present = keyword in resume_keywords

        keyword_results.append({
            "Keyword": keyword,
            "Resume Frequency": resume_keywords.get(keyword, 0),
            "Found": "Yes" if present else "No"
        })

    keyword_match = (
        sum(item["Found"] == "Yes" for item in keyword_results)
        / len(keyword_results) * 100
        if keyword_results else 0
    )

    return {
        "resume_skills": resume_skills,
        "jd_skills": jd_skills,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "skill_match": skill_match,
        "keyword_match": keyword_match,
        "keyword_results": keyword_results,
        "resume_keyword_count": len(resume_keywords),
        "jd_keyword_count": len(jd_keywords)
    }


def generate_suggestions(result):

    suggestions = []

    if result["missing_skills"]:

        suggestions.append(
            "Review the missing skills and identify which ones "
            "you genuinely know or can learn."
        )

        suggestions.append(
            "Add relevant projects demonstrating your experience "
            "with applicable skills."
        )

    if result["skill_match"] is not None:

        if result["skill_match"] < 40:
            suggestions.append(
                "Your detected skill overlap is limited. "
                "Review the job requirements and your relevant experience."
            )

        elif result["skill_match"] < 70:
            suggestions.append(
                "Improve alignment by highlighting relevant projects "
                "and practical experience."
            )

        else:
            suggestions.append(
                "Good detected skill overlap. Make sure your resume "
                "clearly demonstrates those skills."
            )

    if result["keyword_match"] < 50:

        suggestions.append(
            "Review important job-description terminology and use "
            "accurate keywords where they reflect your actual experience."
        )

    suggestions.append(
        "Keep your resume readable, concise and focused on measurable "
        "project contributions."
    )

    return suggestions


def render_resume_analyzer(user_id):

    st.title("🧠 Resume Analyzer")

    st.caption(
        "Analyze your resume against a job description "
        "and identify relevant skills and keywords."
    )

    resumes = get_resumes(user_id)

    if not resumes:

        st.warning(
            "Upload a resume in Resume Management before starting analysis."
        )

        return

    resume_options = {
        f"{item['resume_name']} — {item['target_role']}": item
        for item in resumes
    }

    selected_label = st.selectbox(
        "Select Resume",
        list(resume_options.keys())
    )

    selected_resume = resume_options[selected_label]

    job_description = st.text_area(
        "Paste Job Description",
        height=250,
        placeholder="Paste the complete Data Analyst or other job description here..."
    )

    if st.button(
        "Analyze Resume",
        type="primary",
        use_container_width=True
    ):

        if not job_description.strip():

            st.error("Please enter a job description.")

            return

        try:

            resume_text = extract_pdf_text(
                selected_resume["file_path"]
            )

            result = analyze_resume(
                resume_text,
                job_description
            )

            st.session_state.analysis_result = result
            st.session_state.analysis_resume_name = (
                selected_resume["resume_name"]
            )

        except Exception as error:

            st.error(f"Analysis failed: {error}")

            return

    result = st.session_state.get("analysis_result")

    if not result:
        return

    st.divider()

    st.subheader("Analysis Results")

    st.caption(
        f"Resume: {st.session_state.get('analysis_resume_name', '')}"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Resume Skills",
        len(result["resume_skills"])
    )

    col2.metric(
        "JD Skills",
        len(result["jd_skills"])
    )

    col3.metric(
        "Matched Skills",
        len(result["matched_skills"])
    )

    st.divider()

    st.subheader("Skill Match")

    if result["skill_match"] is not None:

        st.metric(
            "Detected Skill Coverage",
            f"{result['skill_match']:.1f}%"
        )

        st.progress(
            int(result["skill_match"])
        )

        st.caption(
            "This percentage measures detected overlap in the built-in "
            "skill dictionary. It is not an ATS score or a hiring probability."
        )

    else:

        st.warning(
            "No recognized skills were detected in the job description. "
            "Add relevant technical terms or use a different description."
        )

    st.subheader("Keyword Match")

    st.metric(
        "Important Keyword Coverage",
        f"{result['keyword_match']:.1f}%"
    )

    st.progress(
        int(result["keyword_match"])
    )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:

        st.subheader("✅ Matched Skills")

        if result["matched_skills"]:

            for skill in result["matched_skills"]:
                st.write(f"• {skill}")

        else:

            st.info("No matching skills detected.")

    with col2:

        st.subheader("📌 Missing Skills")

        if result["missing_skills"]:

            for skill in result["missing_skills"]:
                st.write(f"• {skill}")

        else:

            st.success("All recognized JD skills were found.")

    st.divider()

    st.subheader("Resume Skills")

    if result["resume_skills"]:

        st.write(", ".join(result["resume_skills"]))

    else:

        st.info("No skills from the built-in dictionary were detected.")

    st.divider()

    st.subheader("Keyword Analysis")

    keyword_df = pd.DataFrame(
        result["keyword_results"]
    )

    if not keyword_df.empty:

        st.dataframe(
            keyword_df,
            use_container_width=True,
            hide_index=True
        )

        csv_data = keyword_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "⬇️ Download Keyword Report",
            data=csv_data,
            file_name="applywise_keyword_analysis.csv",
            mime="text/csv"
        )

    st.divider()

    st.subheader("💡 Improvement Suggestions")

    for suggestion in generate_suggestions(result):

        st.info(suggestion)
