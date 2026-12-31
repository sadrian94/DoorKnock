import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.tailor.compiler import compile_document
from app.tailor.naming import generate_document_filename
from pypdf import PdfReader


def test_resume_and_cover_letter_compilation(tmp_path: Path):
    candidate = {
        "name": "Jane Doe",
        "display_name": "Jane_Doe",
        "headline": "Operations Data Analyst",
        "location": "Sample City",
        "phone": "(555) 019-2834",
        "email": "jane.doe@example.com",
        "linkedin": "example.com/jane-doe",
        "github": "example.com/jane-code",
        "work_authorization": "Authorized to work in the United States",
    }

    resume_context = {
        "candidate": candidate,
        "resume": {
            "target_role": "OPERATIONS DATA ANALYST",
            "summary": (
                "Operations data analyst who builds clear reporting workflows and checks source data before it informs team decisions. "
                "Combines practical SQL and Python skills with experience documenting requirements, validating changes, and explaining results."
            ),
            "experiences": [
                {
                    "company": "Apex Logistics",
                    "location": "Sample City",
                    "title": "Data Operations Analyst",
                    "dates": "2024–2025",
                    "bullets": [
                        "Joined delivery, invoice, and service records with SQL to create a weekly exception report for operations review.",
                        "Built a Python check that flagged missing identifiers and duplicate rows before reports were shared.",
                        "Documented field definitions and review steps so teammates could repeat the reconciliation process.",
                    ],
                },
                {
                    "company": "Sample Services Group",
                    "location": "Sample City",
                    "title": "Project Coordinator",
                    "dates": "2021–2024",
                    "bullets": [
                        "Tracked project milestones and vendor questions in a shared log, escalating schedule risks with supporting notes.",
                        "Collected stakeholder requirements and converted them into acceptance checks for project handoffs.",
                        "Reviewed change requests against approved scope and recorded the decision for later reference.",
                    ],
                },
            ],
            "projects": [
                {
                    "name": "Route Data Quality Study",
                    "tech_stack": "Python | SQLite | Data Validation",
                    "bullets": [
                        "Built a small analysis pipeline that normalized sample route records and reported invalid or incomplete values.",
                        "Compared summary totals with source rows and documented the checks and limits of the sample dataset.",
                    ],
                }
            ],
            "skills": [
                {"category": "Data & Reporting", "items": "SQL, Python, Excel, Power BI, data validation, variance reporting"},
                {"category": "Business Analysis", "items": "Requirements gathering, process mapping, acceptance checks, stakeholder coordination"},
            ],
            "education": [
                {
                    "degree": "Sample Undergraduate Credential",
                    "institution": "Global Tech University",
                    "location": "Sample City",
                    "year": "2024",
                    "focus": "Reporting, statistics, and database fundamentals.",
                }
            ],
            "certifications": "Sample Process Improvement Certificate",
        },
    }

    resume_base = generate_document_filename("resume", "Northstar Sample Industries", candidate_name=candidate["display_name"])
    resume_result = compile_document("resume.typ.j2", resume_context, tmp_path, resume_base)

    assert resume_result["success"], f"Resume compilation failed: {resume_result.get('error')}"
    assert resume_result["is_single_page"], f"Resume exceeded 1 page! Page count: {resume_result['page_count']}"
    assert resume_result["text_chars"] > 1000, f"Resume text extracted was too small: {resume_result['text_chars']}"
    assert Path(resume_result["pdf_path"]).is_file()
    extracted_text = PdfReader(resume_result["pdf_path"]).pages[0].extract_text()
    assert candidate["work_authorization"] in extracted_text
    assert candidate["phone"] not in extracted_text
    assert "Sample City |" not in extracted_text
    summary_pos = extracted_text.index("SUMMARY")
    skills_pos = extracted_text.index("SKILLS")
    certs_pos = extracted_text.index("CERTIFICATIONS")
    exp_pos = extracted_text.index("EXPERIENCE")
    proj_pos = extracted_text.index("PROJECTS")
    edu_pos = extracted_text.index("EDUCATION")
    assert summary_pos < skills_pos < certs_pos < exp_pos < proj_pos < edu_pos

    resume_context["resume"]["section_order"] = ["skills"]
    reordered = compile_document("resume.typ.j2", resume_context, tmp_path, "skills-first")
    assert reordered["success"], reordered
    text = "\n".join(page.extract_text() for page in PdfReader(reordered["pdf_path"]).pages)
    headings = ["SKILLS", "SUMMARY", "CERTIFICATIONS", "EXPERIENCE", "PROJECTS", "EDUCATION"]
    assert all(text.count(heading) == 1 for heading in headings)
    positions = [text.index(heading) for heading in headings]
    assert positions == sorted(positions)
    assert "Apex Logistics" in text and "Global Tech University" in text

    for invalid in (["skillz"], ["skills", "skills"], "skills"):
        resume_context["resume"]["section_order"] = invalid
        rejected = compile_document("resume.typ.j2", resume_context, tmp_path, "invalid")
        assert not rejected["success"] and "section_order" in rejected["error"]
        assert not (tmp_path / "invalid.pdf").exists()

    letter_context = {
        "candidate": candidate,
        "letter": {
            "recipient_title": "Hiring Team",
            "company_name": "Northstar Sample Industries",
            "company_location": "Sample City",
            "date": "September 24, 2026",
            "subject_role": "Operations Data Analyst",
            "salutation": "Northstar Sample Industries Hiring Team",
            "paragraphs": [
                "I am applying for the Operations Data Analyst role because the work combines reporting, data checks, and clear handoffs. In a synthetic operations example, I used SQL to join delivery and invoice records, then built a weekly exception view for review. I would bring the same careful approach to understanding your reporting needs.",
                "I also wrote a small Python validation step to flag missing identifiers and duplicate rows before a report was shared. I documented the inputs and checks so another teammate could repeat the process. In project coordination work, I gathered requirements, tracked decisions, and translated handoff needs into acceptance checks.",
                "My portfolio study of route records gave me another chance to compare summary totals against source rows and describe the limits of a sample dataset. I would welcome a conversation about the reports this role owns and how your team checks data quality. Thank you for your consideration.",
            ],
        },
    }

    letter_base = generate_document_filename("cover_letter", "Northstar Sample Industries", candidate_name=candidate["display_name"])
    letter_result = compile_document("cover_letter.typ.j2", letter_context, tmp_path, letter_base)

    assert letter_result["success"], f"Cover letter compilation failed: {letter_result.get('error')}"
    assert letter_result["is_single_page"], f"Cover letter exceeded 1 page! Page count: {letter_result['page_count']}"
    assert letter_result["text_chars"] > 500, f"Cover letter text extracted was too small: {letter_result['text_chars']}"
    assert Path(letter_result["pdf_path"]).is_file()
    assert candidate["work_authorization"] not in PdfReader(letter_result["pdf_path"]).pages[0].extract_text()


def test_resume_compilation_without_projects(tmp_path: Path):
    candidate = {
        "name": "Jane Doe",
        "display_name": "Jane_Doe",
        "location": "Sample City",
        "phone": "(555) 019-2834",
        "email": "jane.doe@example.com",
        "work_authorization": "Authorized to work in the United States",
    }
    resume_context = {
        "candidate": candidate,
        "resume": {
            "target_role": "OPERATIONS DATA ANALYST",
            "summary": "Operations data analyst experienced in SQL reconciliation and stakeholder reporting.",
            "experiences": [
                {
                    "company": "Apex Logistics",
                    "location": "Sample City",
                    "title": "Data Operations Analyst",
                    "dates": "2024–2025",
                    "bullets": ["Joined delivery and invoice records with SQL to flag billing discrepancies."],
                },
            ],
            "projects": [],
            "skills": [{"category": "Analytics", "items": "SQL, Excel, Python"}],
            "education": [{"institution": "State University", "degree": "B.S., Sample Analytics", "year": "2024", "location": "Sample City"}],
            "certifications": "Sample Analytics Credential",
        },
    }
    resume_base = generate_document_filename("resume", "Apex Logistics", candidate_name=candidate["display_name"])
    result = compile_document("resume.typ.j2", resume_context, tmp_path, resume_base)
    assert result["success"], f"Compilation failed without projects: {result.get('error')}"
    assert result["text_complete"]
    extracted = PdfReader(result["pdf_path"]).pages[0].extract_text()
    assert "PROJECTS" not in extracted.upper()


def test_escape_typst_markup_preserves_tilde(tmp_path: Path):
    from app.tailor.compiler import escape_typst_markup

    assert escape_typst_markup("cut from ~120 to ~60 minutes (~50%)") == r"cut from \~120 to \~60 minutes (\~50%)"

    candidate = {
        "name": "Jane Doe",
        "display_name": "Jane_Doe",
        "location": "Sample City",
        "phone": "(555) 019-2834",
        "email": "jane.doe@example.com",
        "work_authorization": "Authorized to work in the United States",
    }
    resume_context = {
        "candidate": candidate,
        "resume": {
            "target_role": "OPERATIONS DATA ANALYST",
            "summary": "Reduced runtime from ~120 to ~60 minutes (~50%).",
            "experiences": [
                {
                    "company": "Apex Logistics",
                    "location": "Sample City",
                    "title": "Data Operations Analyst",
                    "dates": "2024–2025",
                    "bullets": ["Processed ~100 daily stops across ~15 weekly routes."],
                },
            ],
            "projects": [],
            "skills": [{"category": "Analytics", "items": "SQL, Excel, Python"}],
            "education": [{"institution": "State University", "degree": "B.S., Sample Analytics", "year": "2024", "location": "Sample City"}],
            "certifications": "Sample Analytics Credential",
        },
    }
    result = compile_document("resume.typ.j2", resume_context, tmp_path, "tilde_check")
    assert result["success"], result.get("error")
    extracted = PdfReader(result["pdf_path"]).pages[0].extract_text()
    assert "~120" in extracted
    assert "~60" in extracted
    assert "~50%" in extracted
    assert "~100" in extracted
    assert "~15" in extracted


def test_layout_spacing_fields_render_and_prefer_airy_profile(tmp_path: Path):
    from app.tailor.compiler import LAYOUT_PROFILES, render_typst_template

    candidate = {
        "name": "Jane Doe",
        "display_name": "Jane_Doe",
        "location": "Sample City",
        "phone": "(555) 019-2834",
        "email": "jane.doe@example.com",
        "work_authorization": "Authorized to work in the United States",
    }
    base_resume = {
        "target_role": "OPERATIONS DATA ANALYST",
        "summary": "Operations data analyst experienced in SQL reconciliation and stakeholder reporting.",
        "experiences": [
            {
                "company": "Apex Logistics",
                "location": "Sample City",
                "title": "Data Operations Analyst",
                "dates": "2024–2025",
                "bullets": ["Joined delivery and invoice records with SQL to flag billing discrepancies."],
            },
        ],
        "projects": [],
        "skills": [{"category": "Analytics", "items": "SQL, Excel, Python"}],
        "education": [{"institution": "State University", "degree": "B.S., Sample Analytics", "year": "2024", "location": "Sample City"}],
        "certifications": "Sample Analytics Credential",
    }

    # Short resume selects the roomiest airy profile and renders all spacing parameters.
    airy_result = compile_document("resume.typ.j2", {"candidate": candidate, "resume": base_resume}, tmp_path, "airy")
    assert airy_result["success"] and airy_result["is_single_page"]
    assert airy_result["applied_profile"] == LAYOUT_PROFILES[0]
    rendered = Path(airy_result["typ_path"]).read_text(encoding="utf-8")
    for field in ("list_spacing", "employer_gap", "section_gap_before", "section_gap_after", "skill_gap", "edu_gap"):
        assert LAYOUT_PROFILES[0][field] in rendered

    # Omitting layout falls back to the original compact spacing defaults.
    default_rendered = render_typst_template("resume.typ.j2", {"candidate": candidate, "resume": base_resume})
    for default_value in ("spacing: 2.6pt", "#v(4.0pt)", "#v(2.0pt)", "#v(2.5pt)", "#v(1pt)"):
        assert default_value in default_rendered

    # Denser content steps past the airy profiles to a compact profile while staying at or above 9.3pt.
    dense_resume = {
        **base_resume,
        "experiences": [
            {
                "company": f"Sample Corp {idx}",
                "location": "Sample City",
                "title": "Operations Analyst",
                "dates": f"{2020 + idx}–{2021 + idx}",
                "bullets": [
                    "Validated transaction records against manifests using SQL and Excel, documenting field-level checks, pricing exceptions, and reconciliation rules for cross-team review and leadership reporting."
                    for _ in range(5)
                ],
            }
            for idx in range(4)
        ],
    }
    dense_result = compile_document("resume.typ.j2", {"candidate": candidate, "resume": dense_resume}, tmp_path, "dense")
    assert dense_result["success"] and dense_result["is_single_page"]
    assert dense_result["applied_profile"] != LAYOUT_PROFILES[0]
    assert float(dense_result["applied_profile"]["font_size"].removesuffix("pt")) >= 9.3
