# ApplyWise – Job Market Intelligence & Smart Job Search Platform

ApplyWise is a Python-based job search and application management platform built with Streamlit. It helps users organize job applications, discover opportunities, analyze job market trends, track follow-ups, and understand their job search performance through interactive analytics.

## Problem Statement

Managing multiple job applications can become difficult. Applicants often struggle to track application statuses, remember follow-up dates, identify relevant opportunities, and understand job market requirements.

ApplyWise aims to bring these activities together in one centralized platform.

## Key Features

### 1. Dashboard
- Application overview and performance metrics.
- Recent application activity.
- Smart insights and follow-up overview.

### 2. Job Application Management
- Add and manage job applications.
- Track application statuses.
- Maintain application status history.

### 3. Job Discovery
- Discover job opportunities through an external job-search API.
- Search opportunities using relevant criteria.
- Review job details and available information.

### 4. Smart Job Matching
- Evaluate job relevance using skills, role, location, and job type.
- Generate match scores and explanations.
- Categorize job opportunities by priority.

### 5. Job Market Intelligence
- Explore job market trends.
- Analyze in-demand skills.
- Identify potential skill gaps.

### 6. Smart Job Alerts
- Configure saved job searches.
- Track scheduled searches and alert history.
- Manage notification delivery and retry records.

### 7. Follow-up Tracker
- Organize application follow-ups.
- Monitor pending follow-up activities.

### 8. Productivity Tracker
- Track job-search productivity and goals.

### 9. Career Insights
- Review career-related insights and progress.

### 10. Resume Management
- Manage uploaded resumes.
- Analyze resume-related information.

### 11. Analytics & Reporting
- Application status distribution.
- Monthly application trends.
- Company and job-type analysis.
- Recruitment and follow-up analytics.
- Export reports in Excel and PDF formats.

### 12. Authentication & Profile
- User authentication.
- Individual user profiles.
- User-specific application records.

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Frontend | Streamlit |
| Data Processing | Pandas, NumPy |
| Visualization | Plotly |
| Database | SQLite |
| Authentication | Bcrypt |
| PDF Processing | pypdf |
| PDF Reporting | ReportLab |
| Excel Export | OpenPyXL |
| API Integration | Requests |
| Configuration | python-dotenv |

## Project Structure

```text
ApplyWise/
│
├── app.py
├── config.py
├── requirements.txt
├── README.md
│
├── modules/
│   ├── auth.py
│   ├── dashboard.py
│   ├── applications.py
│   ├── analytics.py
│   ├── opportunities.py
│   ├── job_discovery.py
│   ├── job_matcher.py
│   ├── job_alert_engine.py
│   ├── job_market_intelligence.py
│   ├── saved_searches.py
│   ├── followups.py
│   ├── productivity.py
│   ├── notifications.py
│   ├── resumes.py
│   ├── resume_analyzer.py
│   ├── career_insights.py
│   └── reports.py
│
├── database/
│   └── db_manager.py
│
└── utils/
```

## Installation & Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd ApplyWise
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Run the application

```bash
python -m streamlit run app.py
```

The application will open in your browser.

## Database

ApplyWise uses SQLite for storing application-related information, user records, saved searches, follow-ups, and other platform data.

The database is initialized by the application.

## External API Integration

The Job Discovery functionality uses an external job-search API. Its availability and returned opportunities depend on the external service.

## Privacy & Security

- User authentication is supported.
- Passwords are handled using bcrypt.
- Local database files and private user uploads should not be committed to a public repository.
- API credentials and environment secrets should be stored outside source code.

## Future Enhancements

- Integration with additional job-search providers.
- More advanced job recommendation techniques.
- Enhanced market trend analysis.
- Additional deployment and scalability improvements.
- Expanded data-driven career insights.

## Project Objective

The objective of ApplyWise is to combine job search organization, job market intelligence, application tracking, and data analytics into one practical platform built using Python and Streamlit.

---

**Developed as a portfolio project focused on Python, Data Analytics, and practical software development.**