from dotenv import load_dotenv
load_dotenv() 

from flask import Flask, request, jsonify
from flask_cors import CORS
import uuid
import os
import sys
from datetime import datetime, timezone
from dotenv import load_dotenv


BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_ROOT)

load_dotenv()

from ats.parser import (
    extract_text_from_pdf,
    extract_text_from_docx,
    extract_resume_info,
    analyze_job_description
)

from ats.scorer import (
    calculate_ats_score
)

from ats.recommendations import (
    generate_recommendations
)

from oa.session_store import (
    create_oa_session,
    get_oa_session,
    start_oa_session,
    oa_sessions
)
from oa.gemini_generator import generate_dsa_questions
from oa.code_runner import run_candidate_code
from oa.scoring_engine import (
    calculate_oa_objective_score,
    generate_gemini_oa_feedback
)
from interview_resume import analyze_uploaded_resume, get_resume_analysis


# =========================
# FLASK APP
# =========================

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024 + 128 * 1024

default_frontend_origins = "http://localhost:5173,http://localhost:5174,http://localhost:5175"
CORS(app, origins=[origin.strip() for origin in os.getenv("FRONTEND_ORIGINS", default_frontend_origins).split(",") if origin.strip()])


@app.route("/api/interview/resume-analysis", methods=["POST"])
def interview_resume_analysis():
    return analyze_uploaded_resume()


# =========================
# HOME
# =========================

@app.route("/")
def home():

    return jsonify({

        "status": "success",

        "message":
            "Vireza ATS API is running"

    })


# =========================
# AI SERVICE HEALTH CHECK
# =========================

@app.route("/api/health/ai-services", methods=["GET"])
def check_ai_services_health():
    """Check if AI services are accessible and properly configured."""
    import requests
    
    health_status = {
        "overall_status": "healthy",
        "services": {},
        "configuration": {},
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    # Check API configuration
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    
    health_status["configuration"] = {
        "openrouter_configured": bool(openrouter_key),
        "gemini_configured": bool(gemini_key),
        "any_api_configured": bool(openrouter_key or gemini_key)
    }
    
    # Test OpenRouter connectivity
    if openrouter_key:
        try:
            test_response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {openrouter_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "meta-llama/llama-3.3-70b-instruct",
                    "messages": [{"role": "user", "content": "health check"}],
                    "max_tokens": 10
                },
                timeout=10
            )
            health_status["services"]["openrouter"] = {
                "status": "healthy" if test_response.status_code == 200 else "unhealthy",
                "status_code": test_response.status_code,
                "response_time_ms": test_response.elapsed.total_seconds() * 1000
            }
        except Exception as e:
            health_status["services"]["openrouter"] = {
                "status": "error",
                "error": str(e)
            }
            health_status["overall_status"] = "degraded"
    else:
        health_status["services"]["openrouter"] = {
            "status": "not_configured"
        }
    
    # Test Gemini connectivity
    if gemini_key:
        try:
            test_response = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                headers={"Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": "health check"}]}],
                    "generationConfig": {"responseMimeType": "application/json"}
                },
                timeout=10
            )
            health_status["services"]["gemini"] = {
                "status": "healthy" if test_response.status_code == 200 else "unhealthy",
                "status_code": test_response.status_code,
                "response_time_ms": test_response.elapsed.total_seconds() * 1000
            }
        except Exception as e:
            health_status["services"]["gemini"] = {
                "status": "error",
                "error": str(e)
            }
            health_status["overall_status"] = "degraded"
    else:
        health_status["services"]["gemini"] = {
            "status": "not_configured"
        }
    
    # If no AI services are configured, mark as degraded
    if not health_status["configuration"]["any_api_configured"]:
        health_status["overall_status"] = "degraded"
    
    return jsonify(health_status)


# =========================
# ATS ENDPOINT
# =========================

@app.route(
    "/ats",
    methods=["POST"]
)
def ats():

    try:

        # =========================
        # RESUME
        # =========================

        text = ""

        if "resume" in request.files:

            resume = request.files[
                "resume"
            ]

            if resume.filename == "":

                return jsonify({

                    "status": "error",

                    "message":
                        "No file selected"

                }), 400

            filename = (
                resume.filename.lower()
            )

            if filename.endswith(".pdf"):

                text = (
                    extract_text_from_pdf(
                        resume
                    )
                )

            elif filename.endswith(".docx"):

                text = (
                    extract_text_from_docx(
                        resume
                    )
                )

            else:

                return jsonify({

                    "status": "error",

                    "message":
                        "Only PDF and DOCX files are supported"

                }), 400

        elif "resume_text" in request.form:

            text = request.form[
                "resume_text"
            ]

        else:

            return jsonify({

                "status": "error",

                "message":
                    "Please provide a resume file or resume_text"

            }), 400


        # =========================
        # VALIDATE RESUME
        # =========================

        if not text.strip():

            return jsonify({

                "status": "error",

                "message":
                    "Could not extract text from resume"

            }), 400


        # =========================
        # JOB DESCRIPTION
        # =========================

        job_description = (
            request.form.get(
                "job_description",
                ""
            )
        )

        if not job_description.strip():

            return jsonify({

                "status": "error",

                "message":
                    "Please provide a job_description"

            }), 400


        # =========================
        # RESUME ANALYSIS
        # =========================

        resume_info = (
            extract_resume_info(
                text
            )
        )


        # =========================
        # JOB ANALYSIS
        # =========================

        job_info = (
            analyze_job_description(
                job_description
            )
        )


        # =========================
        # ATS SCORE
        # =========================

        result = calculate_ats_score(

            resume_info,

            job_info,

            text,

            job_description

        )


        # =========================
        # RECOMMENDATIONS
        # =========================

        recommendations = (
            generate_recommendations(

                resume_info,

                job_info,

                result[
                    "semantic_matches"
                ]

            )
        )


        # =========================
        # FINAL RESPONSE
        # =========================

        return jsonify({

            "status":
                "success",

            "ats_score":
                result[
                    "ats_score"
                ],

            "score_breakdown":
                result[
                    "score_breakdown"
                ],

            "matched_skills":
                result[
                    "matched_skills"
                ],

            "missing_skills":
                result[
                    "missing_skills"
                ],

            "semantic_matches":
                result[
                    "semantic_matches"
                ],

            "recommendations":
                recommendations,

            "resume_analysis": {

                "skills":
                    resume_info[
                        "skills"
                    ],

                "experience_years":
                    resume_info[
                        "experience_years"
                    ],

                "sections":
                    resume_info[
                        "sections"
                    ]

            },

            "job_analysis": {

                "required_skills":
                    job_info[
                        "required_skills"
                    ],

                "required_experience":
                    job_info[
                        "required_experience"
                    ]

            }

        })


    except Exception as e:

        return jsonify({

            "status":
                "error",

            "message":
                str(e)

        }), 500



# =========================================================
# ROUND 1 — DSA ONLINE ASSESSMENT (OA) API ENDPOINTS
# =========================================================

@app.route("/api/oa/start", methods=["POST"])
def oa_start():
    try:
        body = request.get_json(silent=True) or {}
        analysis = get_resume_analysis(body.get("analysis_id"))
        if not analysis:
            return jsonify({"status": "error", "message": "Upload and analyze a valid resume before starting an interview."}), 400
        candidate_profile = analysis["candidate_profile"]
        candidate_profile["resume_text"] = analysis["resume_text"]

        # Generate 3 DSA Questions via AI with retry mechanism
        try:
            questions = generate_dsa_questions(candidate_profile)
        except ValueError as e:
            # API configuration error
            return jsonify({
                "status": "error",
                "error_type": "API_CONFIGURATION_ERROR",
                "message": str(e),
                "suggested_actions": [
                    "Check that your API key is properly configured in the environment",
                    "Set OPENROUTER_API_KEY or GEMINI_API_KEY in your .env file",
                    "Restart the server after updating environment variables"
                ]
            }), 500
        except RuntimeError as e:
            # AI generation failed
            error_message = str(e)
            error_type = "AI_GENERATION_FAILED"
            suggested_actions = [
                "Check your internet connection",
                "Verify AI service status (OpenRouter/Gemini)",
                "Check API key validity and permissions"
            ]
            
            # Check if this is a payment/credits issue
            if "402" in error_message or "Payment Required" in error_message:
                error_type = "API_CREDITS_ERROR"
                suggested_actions = [
                    "Check your OpenRouter account balance at https://openrouter.ai/credits",
                    "Ensure your API key has sufficient credits for the models being used",
                    "Verify your API key has access to the specific models (meta-llama/llama-3.3-70b-instruct, qwen/qwen-2.5-coder-32b-instruct)",
                    "Add credits to your OpenRouter account if needed"
                ]
            
            return jsonify({
                "status": "error",
                "error_type": error_type,
                "message": error_message,
                "suggested_actions": suggested_actions
            }), 500
        except Exception as e:
            # Unexpected error
            return jsonify({
                "status": "error",
                "error_type": "UNEXPECTED_ERROR",
                "message": f"Unexpected error during question generation: {str(e)}",
                "suggested_actions": [
                    "Check server logs for detailed error information",
                    "Contact support if the issue persists"
                ]
            }), 500

        # Initialize Session
        session_id = str(uuid.uuid4())
        session = create_oa_session(session_id, candidate_profile, questions)

        return jsonify({
            "status": "success",
            "sessionId": session_id,
            "session": session
        })
    except Exception as e:
        print("[OA API Start Error]", str(e))
        return jsonify({
            "status": "error",
            "error_type": "SESSION_INIT_ERROR",
            "message": f"Failed to initialize OA session: {str(e)}",
            "suggested_actions": [
                "Check server logs for detailed error information",
                "Verify all required services are running"
            ]
        }), 500


@app.route("/api/oa/<session_id>", methods=["GET"])
def oa_get_session(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404
    return jsonify({"status": "success", "session": session})


@app.route("/api/oa/<session_id>/start-timer", methods=["POST"])
def oa_start_timer(session_id):
    session = start_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    return jsonify({
        "status": "success",
        "startedAt": session["startedAt"],
        "endsAt": session["endsAt"],
        "session": session
    })


@app.route("/api/oa/<session_id>/autosave", methods=["POST"])
def oa_autosave(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    body = request.get_json() or {}
    q_id = body.get("questionId")
    lang = body.get("language", "python").lower()
    code = body.get("code", "")

    if q_id and q_id in session["codeByQuestion"]:
        session["codeByQuestion"][q_id][lang] = code

    return jsonify({"status": "success"})


@app.route("/api/oa/<session_id>/run", methods=["POST"])
def oa_run_code(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    body = request.get_json() or {}
    q_id = body.get("questionId")
    lang = body.get("language", "python")
    code = body.get("code", "")

    question = next((q for q in session["questions"] if q["id"] == q_id), None)
    if not question:
        return jsonify({"status": "error", "message": "Question not found"}), 404

    public_tests = question["testCases"]["public"]
    run_res = run_candidate_code(lang, code, public_tests, question)

    session["runResults"][q_id] = run_res
    return jsonify({"status": "success", "runResult": run_res})


@app.route("/api/oa/<session_id>/submit", methods=["POST"])
def oa_submit_code(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    body = request.get_json() or {}
    q_id = body.get("questionId")
    lang = body.get("language", "python")
    code = body.get("code", "")

    question = next((q for q in session["questions"] if q["id"] == q_id), None)
    if not question:
        return jsonify({"status": "error", "message": "Question not found"}), 404

    # Run combined Public + Hidden test cases for official submission
    all_tests = question["testCases"]["public"] + question["testCases"]["hidden"]
    sub_res = run_candidate_code(lang, code, all_tests, question)
    sub_res["publicCount"] = len(question["testCases"]["public"])
    sub_res["hiddenCount"] = len(question["testCases"]["hidden"])

    session["submissions"][q_id] = sub_res
    session["codeByQuestion"][q_id][lang] = code

    return jsonify({"status": "success", "submissionResult": sub_res})


@app.route("/api/oa/<session_id>/integrity", methods=["POST"])
def oa_integrity(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    body = request.get_json() or {}
    evt = {
        "type": body.get("type", "UNKNOWN"),
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "details": body.get("details", "")
    }
    session["integrityEvents"].append(evt)
    return jsonify({"status": "success", "totalEvents": len(session["integrityEvents"])})


@app.route("/api/oa/<session_id>/finish", methods=["POST"])
def oa_finish(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    # Objective performance scoring
    objective_res = calculate_oa_objective_score(session)

    # Gemini qualitative feedback
    gemini_feedback = generate_gemini_oa_feedback(objective_res, session["candidateProfile"])

    final_result = {
        "round": "OA",
        "score": objective_res["overallScore"],
        "qualified": objective_res["qualified"],
        "passingThreshold": objective_res["passingThreshold"],
        "questionResults": objective_res["questionResults"],
        "performanceBreakdown": objective_res["performanceBreakdown"],
        "integrity": objective_res["integrity"],
        "aiFeedback": gemini_feedback
    }

    session["status"] = "COMPLETED"
    session["finalResult"] = final_result
    session["score"] = objective_res["overallScore"]
    session["qualified"] = objective_res["qualified"]

    return jsonify({"status": "success", "result": final_result})


@app.route("/api/oa/<session_id>/result", methods=["GET"])
def oa_get_result(session_id):
    session = get_oa_session(session_id)
    if not session:
        return jsonify({"status": "error", "message": "OA Session not found"}), 404

    if not session.get("finalResult"):
        objective_res = calculate_oa_objective_score(session)
        gemini_feedback = generate_gemini_oa_feedback(objective_res, session["candidateProfile"])
        session["finalResult"] = {
            "round": "OA",
            "score": objective_res["overallScore"],
            "qualified": objective_res["qualified"],
            "passingThreshold": objective_res["passingThreshold"],
            "questionResults": objective_res["questionResults"],
            "performanceBreakdown": objective_res["performanceBreakdown"],
            "integrity": objective_res["integrity"],
            "aiFeedback": gemini_feedback
        }

    return jsonify({"status": "success", "result": session["finalResult"]})


from technical_interview.routes import register_technical_interview_routes

register_technical_interview_routes(app)

from hr_interview.routes import register_hr_interview_routes

register_hr_interview_routes(app)

from full_interview.routes import register_full_interview_routes

register_full_interview_routes(app)


# =========================
# RUN SERVER
# =========================

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=False)
