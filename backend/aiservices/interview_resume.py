"""Validated resume intake shared by every interview flow."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
import zipfile
from typing import Any, Dict

import pymupdf
from docx import Document
from flask import jsonify, request
import requests

from ats.parser import extract_resume_info, normalize_text
from full_interview.skills_extractor import extract_skill_profile

MAX_RESUME_BYTES = 5 * 1024 * 1024
ANALYSIS_TTL_SECONDS = 60 * 60
resume_analyses: Dict[str, Dict[str, Any]] = {}
FORMAT_ERROR = "Invalid file format. Please upload your resume in PDF, DOC, or DOCX format only."
READ_ERROR = "Unable to read this document. Please upload a valid, non-corrupted resume."


def _ai_resume_profile(text: str, extracted: Dict[str, Any]) -> Dict[str, Any]:
    """Use the configured interview provider to structure resume-grounded details."""
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not openrouter_key and not gemini_key:
        return {"analysis_source": "resume-parser", "projects": [], "experience": [], "education": [], "certifications": [], "strengths": [], "assessment_areas": []}

    prompt = f"""Analyze this resume and return ONLY JSON with fields skills, programming_languages, frameworks, databases, tools, projects, experience, education, certifications, strengths, assessment_areas. Use arrays of strings except projects and experience, which may be arrays of concise objects with name/title, technologies, and contributions. Never add skills, employers, projects, dates, or accomplishments that are not explicitly supported by the resume. If a field is not present, use an empty array. The parser already found these technical skills: {json.dumps(extracted.get('skills', []))}.\n\nRESUME:\n{text[:40000]}"""
    try:
        if openrouter_key:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json"},
                json={"model": "meta-llama/llama-3.3-70b-instruct", "messages": [{"role": "user", "content": prompt}], "temperature": 0.1, "max_tokens": 1800},
                timeout=25,
            )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"].strip()
        else:
            response = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}},
                timeout=25,
            )
            response.raise_for_status()
            raw = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        profile = json.loads(raw)
        if not isinstance(profile, dict):
            raise ValueError("Invalid profile response")
        profile["analysis_source"] = "ai"
        # Keep skill evidence tied to the extracted resume and avoid provider additions.
        profile["skills"] = extracted.get("skills", [])
        profile["skill_profile"] = extracted.get("skill_profile", {})
        return profile
    except Exception as exc:
        raise RuntimeError("Resume AI analysis is temporarily unavailable. Please try again.") from exc


def _extract_doc(data: bytes) -> str:
    antiword = shutil.which("antiword")
    if not antiword:
        raise ValueError(READ_ERROR)
    with tempfile.NamedTemporaryFile(suffix=".doc", delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        result = subprocess.run([antiword, path], capture_output=True, text=True, timeout=15, check=True)
        return result.stdout
    finally:
        os.unlink(path)


def _parse_resume(filename: str, mimetype: str, data: bytes) -> str:
    ext = os.path.splitext(filename.lower())[1]
    allowed = {".pdf", ".doc", ".docx"}
    if ext not in allowed:
        raise ValueError(FORMAT_ERROR)
    if not data:
        raise ValueError(READ_ERROR)
    if len(data) > MAX_RESUME_BYTES:
        raise OverflowError("File size exceeds the allowed limit. Please upload a smaller resume.")

    mime = (mimetype or "").lower()
    if ext == ".pdf":
        if not data.startswith(b"%PDF-") or mime not in ("application/pdf", "application/octet-stream", ""):
            raise ValueError(FORMAT_ERROR)
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
            if doc.is_encrypted:
                raise ValueError(READ_ERROR)
            text = "\n".join(page.get_text("text") for page in doc)
            doc.close()
        except Exception as exc:
            raise ValueError(READ_ERROR) from exc
    elif ext == ".docx":
        if not data.startswith(b"PK\x03\x04") or mime not in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/octet-stream", "", "application/zip",
        ):
            raise ValueError(FORMAT_ERROR)
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                infos = archive.infolist()
                if sum(info.file_size for info in infos) > 25 * 1024 * 1024:
                    raise ValueError(READ_ERROR)
                if "[Content_Types].xml" not in archive.namelist() or "word/document.xml" not in archive.namelist():
                    raise ValueError(FORMAT_ERROR)
            document = Document(io.BytesIO(data))
            parts = [p.text for p in document.paragraphs if p.text.strip()]
            parts.extend(" ".join(c.text for c in row.cells) for table in document.tables for row in table.rows)
            text = "\n".join(parts)
        except Exception as exc:
            if isinstance(exc, ValueError):
                raise
            raise ValueError(READ_ERROR) from exc
    else:
        if not data.startswith(bytes.fromhex("D0CF11E0A1B11AE1")) or mime not in ("application/msword", "application/octet-stream", ""):
            raise ValueError(FORMAT_ERROR)
        text = _extract_doc(data)

    text = normalize_text(text)
    if len("".join(ch for ch in text if ch.isalnum())) < 40:
        raise ValueError(READ_ERROR)
    return text


def analyze_uploaded_resume():
    if request.content_length and request.content_length > MAX_RESUME_BYTES + 128 * 1024:
        return jsonify({"status": "error", "message": "File size exceeds the allowed limit. Please upload a smaller resume."}), 413
    resume = request.files.get("resume")
    if resume is None or not resume.filename:
        return jsonify({"status": "error", "message": FORMAT_ERROR}), 400
    try:
        data = resume.read(MAX_RESUME_BYTES + 1)
        text = _parse_resume(resume.filename, resume.mimetype, data)
        parsed = extract_resume_info(text)
        skill_profile = extract_skill_profile({}, text)
        profile = {
            **parsed,
            "skill_profile": skill_profile,
            "programming_languages": skill_profile["categories"].get("language", []),
            "frameworks": skill_profile["categories"].get("frontend", []) + skill_profile["categories"].get("backend", []),
            "databases": skill_profile["categories"].get("database", []),
            "tools": skill_profile["categories"].get("cloud", []) + skill_profile["categories"].get("devops", []),
        }
        profile.update(_ai_resume_profile(text, profile))
        analysis_id = str(uuid.uuid4())
        now = time.time()
        for key in [k for k, value in resume_analyses.items() if value["created_at"] < now - ANALYSIS_TTL_SECONDS]:
            resume_analyses.pop(key, None)
        resume_analyses[analysis_id] = {"created_at": now, "resume_text": text, "candidate_profile": profile}
        return jsonify({"status": "success", "analysis_id": analysis_id, "resume_analysis": profile, "filename": os.path.basename(resume.filename)})
    except OverflowError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 413
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except Exception:
        return jsonify({"status": "error", "message": READ_ERROR}), 400


def get_resume_analysis(analysis_id: str):
    if not analysis_id:
        return None
    value = resume_analyses.get(str(analysis_id))
    if not value or value["created_at"] < time.time() - ANALYSIS_TTL_SECONDS:
        resume_analyses.pop(str(analysis_id), None)
        return None
    return value
