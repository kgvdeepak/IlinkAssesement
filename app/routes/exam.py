"""
Exam routes for students
SECURITY ENHANCED: Session validation for all exam operations
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from flask_wtf import CSRFProtect
from datetime import datetime, timedelta
from app import db
from app.models import Exam, Question, ExamAttempt, Answer, ExamActivity
from app.utils.decorators import authenticated_required, student_required
from app.utils.db_sync import commit_and_sync, enable_auto_sync
from app.utils.session_middleware import require_valid_session

exam_bp = Blueprint('exam', __name__)
csrf = CSRFProtect()


@exam_bp.route('/dashboard')
@login_required
@authenticated_required
def dashboard():
    """Exam dashboard - accessible by both students and admins"""
    # Check for expired incomplete attempts and auto-end them
    try:
        # Force database refresh to ensure we have latest data
        db.session.expire_all()
        
        incomplete_attempts = ExamAttempt.query.filter_by(
            user_id=current_user.id,
            is_completed=False
        ).all()
        
        expired_exams = []
        
        for attempt in incomplete_attempts:
            # Check if exam duration has expired
            elapsed_time = datetime.utcnow() - attempt.start_time
            time_remaining = timedelta(minutes=attempt.exam.duration_minutes) - elapsed_time
            
            if time_remaining.total_seconds() <= 0:
                # Auto-end the expired exam
                # Use the built-in score calculation method
                attempt.calculate_score()
                
                # Update attempt as completed
                attempt.end_time = datetime.utcnow()
                attempt.is_completed = True
                attempt.is_passed = attempt.score >= attempt.exam.passing_marks
                
                # Log the exam activity
                activity = ExamActivity(
                    user_id=current_user.id,
                    attempt_id=attempt.id,
                    activity_type='exam_auto_ended',
                    description=f'Exam automatically ended due to time expiry'
                )
                db.session.add(activity)
                
                expired_exams.append(attempt.exam.title)
          # Commit all changes at once
        if expired_exams:
            commit_and_sync("auto exam completion")
            for exam_title in expired_exams:
                flash(f'Your exam "{exam_title}" was automatically ended due to time expiry.', 'warning')
                
    except Exception as e:
        # Log the error and continue with dashboard rendering
        flash(f'Error in auto exam ending: {str(e)}', 'error')
        db.session.rollback()
    
    available_exams = Exam.query.filter_by(is_active=True).all()
    
    # Filter exams based on current IST time activation
    currently_active_exams = []
    for exam in available_exams:
        if exam.is_currently_active():
            currently_active_exams.append(exam)
    
    available_exams = currently_active_exams
    
    # Get filter parameters
    exam_filter = request.args.get('exam_filter', 'all')
    status_filter = request.args.get('status_filter', 'all')
    page = request.args.get('page', 1, type=int)
    
    # Query all user attempts and sort by date descending
    query = ExamAttempt.query.filter_by(user_id=current_user.id)
    
    # Apply filters
    if exam_filter and exam_filter != 'all':
        query = query.filter(ExamAttempt.exam_id == exam_filter)
    
    if status_filter == 'passed':
        query = query.filter(ExamAttempt.is_completed == True, ExamAttempt.is_passed == True)
    elif status_filter == 'failed':
        query = query.filter(ExamAttempt.is_completed == True, ExamAttempt.is_passed == False)
    elif status_filter == 'incomplete':
        query = query.filter(ExamAttempt.is_completed == False)
    
    # Order by most recent first with pagination
    user_attempts_paginated = query.order_by(ExamAttempt.start_time.desc()).paginate(
        page=page, per_page=15, error_out=False
    )
    user_attempts = user_attempts_paginated.items
    
    # Group attempts by exam title for better organization
    attempts_by_exam = {}
    for attempt in user_attempts:
        if attempt.exam.title not in attempts_by_exam:
            attempts_by_exam[attempt.exam.title] = []
        attempts_by_exam[attempt.exam.title].append(attempt)
      # Get exam status for each available exam (for individual button logic)
    exam_status = {}
    for exam in available_exams:
        # Get all attempts for this exam
        exam_attempts = [attempt for attempt in user_attempts if attempt.exam_id == exam.id]
        
        # Check for in-progress attempt
        in_progress_attempt = next((attempt for attempt in exam_attempts if not attempt.is_completed), None)
        
        # Check for completed attempts
        completed_attempts = [attempt for attempt in exam_attempts if attempt.is_completed]
        
        if in_progress_attempt:
            exam_status[exam.id] = {
                'status': 'in_progress',
                'attempt': in_progress_attempt,
                'completed_attempts': completed_attempts
            }
        elif completed_attempts:
            exam_status[exam.id] = {
                'status': 'completed',
                'attempt': completed_attempts[0],  # Most recent completed attempt
                'completed_attempts': completed_attempts
            }
        else:
            exam_status[exam.id] = {
                'status': 'not_attempted',
                'attempt': None,
                'completed_attempts': []
            }
    
    # Get exam IDs that have been completed (for backward compatibility)
    attempted_exam_ids = list(set([attempt.exam_id for attempt in user_attempts if attempt.is_completed]))
    
    # Calculate statistics for the user
    all_attempts = ExamAttempt.query.filter_by(user_id=current_user.id, is_completed=True).all()
    
    stats = {
        'total_attempts': len(all_attempts),
        'passed': sum(1 for a in all_attempts if a.is_passed),        'failed': sum(1 for a in all_attempts if not a.is_passed),
        'avg_score': 0,
        'best_score': 0,
        'best_exam': None
    }
    
    # Calculate average score and best performance
    if all_attempts:
        total_percentage = 0
        best_percentage = 0
        best_attempt = None
        
        # Get best attempt for each exam
        exams_best_attempts = {}
        for attempt in all_attempts:
            if attempt.total_marks > 0:
                percentage = (attempt.score / attempt.total_marks) * 100
                total_percentage += percentage
                
                exam_id = attempt.exam_id
                if exam_id not in exams_best_attempts or percentage > exams_best_attempts[exam_id]['percentage']:
                    exams_best_attempts[exam_id] = {
                        'percentage': percentage,
                        'attempt': attempt,
                        'is_passed': attempt.is_passed
                    }        # From all exams' best attempts, find the overall best (only from passed exams)
        passed_attempts = [data for data in exams_best_attempts.values() if data['is_passed']]
        if passed_attempts:
            best_data = max(passed_attempts, key=lambda x: x['percentage'])
            best_percentage = best_data['percentage']
            best_attempt = best_data['attempt']
        
        stats['avg_score'] = round(total_percentage / len(all_attempts), 1) if len(all_attempts) > 0 else 0
        stats['best_score'] = round(best_percentage, 1)
        stats['best_exam'] = best_attempt.exam.title if best_attempt else None
    
    return render_template('exam/dashboard.html', 
                         available_exams=available_exams,
                         attempted_exam_ids=attempted_exam_ids,
                         exam_status=exam_status,
                         user_attempts_paginated=user_attempts_paginated,
                         user_attempts=user_attempts,
                         attempts_by_exam=attempts_by_exam,
                         all_exams=Exam.query.all(),
                         exam_filter=exam_filter,
                         status_filter=status_filter,
                         stats=stats)


@exam_bp.route('/start/<int:exam_id>')
@login_required
@authenticated_required
@require_valid_session
def start_exam(exam_id):
    """Start an exam"""
    exam = Exam.query.get_or_404(exam_id)
    
    # Check if exam is active
    if not exam.is_active:
        flash('This exam is not currently available.', 'error')
        return redirect(url_for('exam.dashboard'))
    
    # Check for incomplete attempt (allow retaking completed exams)
    incomplete_attempt = ExamAttempt.query.filter_by(
        user_id=current_user.id,
        exam_id=exam_id,
        is_completed=False
    ).first()
    
    if incomplete_attempt:
        # Resume existing attempt
        return redirect(url_for('exam.take_exam', attempt_id=incomplete_attempt.id))
    
    # Create new attempt (users can retake exams)
    attempt = ExamAttempt(
        user_id=current_user.id,
        exam_id=exam_id,
        total_marks=exam.total_marks
    )
    db.session.add(attempt)
    commit_and_sync("exam attempt creation")
    
    return redirect(url_for('exam.take_exam', attempt_id=attempt.id))


@exam_bp.route('/take/<int:attempt_id>')
@login_required
@authenticated_required
@require_valid_session
def take_exam(attempt_id):
    """Take exam interface"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    
    # Verify ownership
    if attempt.user_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('exam.dashboard'))
      # Check if already completed
    if attempt.is_completed:
        flash('This exam has already been completed.', 'warning')
        return redirect(url_for('exam.result', attempt_id=attempt_id))
    
    # Check time limit
    elapsed_time = datetime.utcnow() - attempt.start_time
    time_remaining = timedelta(minutes=attempt.exam.duration_minutes) - elapsed_time
    
    if time_remaining.total_seconds() <= 0:
        # Time's up, auto-submit
        return redirect(url_for('exam.submit_exam', attempt_id=attempt_id))
    
    # Get random shuffled questions for this attempt
    from flask import session
    session_key = f'exam_questions_{attempt_id}'
      # If this is a new attempt or we don't have the questions stored, generate them
    if session_key not in session:
        # Get questions from the exam using the questions_to_show setting
        questions = attempt.exam.get_random_questions()
        # Store the question IDs for this attempt in the session
        question_ids = [q.id for q in questions]
        session[session_key] = question_ids
        
        # Also store in the database for persistence
        attempt.set_questions_shown(question_ids)
        db.session.commit()
    else:
        # Use stored question IDs to maintain consistency within this attempt
        question_ids = session[session_key]
        questions = [Question.query.get(qid) for qid in question_ids if Question.query.get(qid)]
        
        # If questions_shown is not set in DB, set it now
        if not attempt.questions_shown:
            attempt.set_questions_shown(question_ids)
            db.session.commit()
    
    user_answers = {answer.question_id: answer.selected_option 
                   for answer in attempt.answers}
    
    return render_template('exam/take_exam.html',
                         attempt=attempt,
                         questions=questions,
                         user_answers=user_answers,
                         time_remaining=int(time_remaining.total_seconds()))


@exam_bp.route('/save_answer', methods=['POST'])
@csrf.exempt
@login_required
@authenticated_required
@require_valid_session
def save_answer():
    """Save answer via AJAX"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No JSON data received'})
        
        attempt_id = data.get('attempt_id')
        question_id = data.get('question_id')
        selected_option = data.get('selected_option')
        
        if not all([attempt_id, question_id, selected_option]):
            return jsonify({'success': False, 'message': 'Missing required fields'})
        
        attempt = ExamAttempt.query.get_or_404(attempt_id)
        
        # Verify ownership
        if attempt.user_id != current_user.id:
            return jsonify({'success': False, 'message': 'Access denied'})
        
        # Check if already completed
        if attempt.is_completed:
            return jsonify({'success': False, 'message': 'Exam already completed'})
          # Find or create answer
        answer = Answer.query.filter_by(
            attempt_id=attempt_id,
            question_id=question_id
        ).first()
        
        if answer:
            answer.selected_option = selected_option
            answer.answered_at = datetime.utcnow()
        else:
            answer = Answer(
                attempt_id=attempt_id,
                question_id=question_id,
                selected_option=selected_option
            )
            db.session.add(answer)
        
        commit_and_sync("exam answer save")
        
        return jsonify({'success': True, 'message': 'Answer saved successfully'})
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@exam_bp.route('/submit/<int:attempt_id>')
@login_required
@authenticated_required
@require_valid_session
def submit_exam(attempt_id):
    """Submit exam"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    
    # Verify ownership
    if attempt.user_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('exam.dashboard'))
    
    # Check if already completed
    if attempt.is_completed:
        flash('This exam has already been submitted.', 'warning')
        return redirect(url_for('exam.result', attempt_id=attempt_id))
    
    # Mark as completed and calculate score
    attempt.end_time = datetime.utcnow()
    attempt.is_completed = True
    attempt.calculate_score()
    
    commit_and_sync("exam submission")
    
    flash('Exam submitted successfully!', 'success')
    return redirect(url_for('exam.result', attempt_id=attempt_id))


@exam_bp.route('/result/<int:attempt_id>')
@login_required
@authenticated_required
@require_valid_session
def result(attempt_id):
    """View exam result"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    
    # Verify ownership
    if attempt.user_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('exam.dashboard'))
    
    # Check if completed
    if not attempt.is_completed:
        flash('Exam not yet completed.', 'warning')
        return redirect(url_for('exam.take_exam', attempt_id=attempt_id))
    
    # Get the questions that were shown to this user 
    # First try session data, then database stored data, then fallback to random
    from flask import session
    session_key = f'exam_questions_{attempt_id}'
    questions = None
    
    if session_key in session:
        question_ids = session[session_key]
        questions = [Question.query.get(qid) for qid in question_ids if Question.query.get(qid)]
    
    # If session doesn't have the data, try the database
    if not questions:
        questions = attempt.get_shown_questions_objects()
    
    user_answers = {answer.question_id: answer.selected_option 
                   for answer in attempt.answers}
    
    total_questions = len(questions)
    correct_answers = sum(1 for q in questions 
                         if user_answers.get(q.id) == q.correct_option)
    incorrect_answers = sum(1 for q in questions 
                           if user_answers.get(q.id) and user_answers.get(q.id) != q.correct_option)
    unanswered = total_questions - len(user_answers)
      # Calculate duration taken
    if attempt.end_time and attempt.start_time:
        duration_delta = attempt.end_time - attempt.start_time
        hours, remainder = divmod(int(duration_delta.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours > 0:
            duration_taken = f"{hours}h {minutes}m {seconds}s"
        else:
            duration_taken = f"{minutes}m {seconds}s"
    else:
        duration_taken = "Unknown"
    
    return render_template('exam/result.html', 
                         attempt=attempt,
                         total_questions=total_questions,
                         correct_answers=correct_answers,
                         incorrect_answers=incorrect_answers,
                         unanswered=unanswered,
                         duration_taken=duration_taken)


@exam_bp.route('/review/<int:attempt_id>')
@login_required
@authenticated_required
def review(attempt_id):
    """Review exam answers"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    
    # Verify ownership
    if attempt.user_id != current_user.id:
        flash('Access denied.', 'error')
        return redirect(url_for('exam.dashboard'))
    
    # Check if completed
    if not attempt.is_completed:
        flash('Exam not yet completed.', 'warning')
        return redirect(url_for('exam.take_exam', attempt_id=attempt_id))
      # Get the questions that were shown to this user 
    # First try session data, then database stored data, then fallback to random
    from flask import session
    session_key = f'exam_questions_{attempt_id}'
    questions = None
    
    if session_key in session:
        question_ids = session[session_key]
        questions = [Question.query.get(qid) for qid in question_ids if Question.query.get(qid)]
    
    # If session doesn't have the data, try the database
    if not questions:
        questions = attempt.get_shown_questions_objects()
    
    user_answers = {answer.question_id: answer.selected_option 
                   for answer in attempt.answers}
    
    # Calculate statistics for review
    correct_count = sum(1 for q in questions 
                       if user_answers.get(q.id) == q.correct_option)
    incorrect_count = sum(1 for q in questions 
                         if user_answers.get(q.id) and user_answers.get(q.id) != q.correct_option)
    unanswered_count = len(questions) - len(user_answers)
    
    return render_template('exam/review.html',
                         attempt=attempt,
                         questions=questions,
                         user_answers=user_answers,
                         correct_count=correct_count,
                         incorrect_count=incorrect_count,
                         unanswered_count=unanswered_count,
                         set=set  # Pass set type for Jinja2
    )


@exam_bp.route('/log-activity', methods=['POST'])
@login_required
@authenticated_required
def log_activity():
    """Log exam activities like tab switches, window blur, etc."""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        attempt_id = data.get('attempt_id')
        activity_type = data.get('activity_type')
        description = data.get('description', '')
        
        if not attempt_id or not activity_type:
            return jsonify({'error': 'Missing required fields'}), 400
        
        # Verify the attempt belongs to the current user
        attempt = ExamAttempt.query.filter_by(
            id=attempt_id, 
            user_id=current_user.id,
            is_completed=False
        ).first()
        
        if not attempt:
            return jsonify({'error': 'Invalid attempt or exam already completed'}), 404
        
        # Get client information
        ip_address = request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR', ''))
        user_agent = request.headers.get('User-Agent', '')
        
        # Create activity record
        activity = ExamActivity(
            attempt_id=attempt_id,
            user_id=current_user.id,
            activity_type=activity_type,
            description=description,
            ip_address=ip_address,
            user_agent=user_agent,            timestamp=datetime.utcnow()
        )
        
        db.session.add(activity)
        commit_and_sync("exam activity logging")
        
        return jsonify({
            'status': 'success',
            'message': 'Activity logged successfully',
            'activity_id': activity.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@exam_bp.route('/get-activity-summary/<int:attempt_id>')
@login_required
@authenticated_required
def get_activity_summary(attempt_id):
    """Get activity summary for an exam attempt (for debugging purposes)"""
    try:
        # Verify the attempt belongs to the current user
        attempt = ExamAttempt.query.filter_by(
            id=attempt_id,
            user_id=current_user.id
        ).first()
        
        if not attempt:
            return jsonify({'error': 'Attempt not found'}), 404
        
        # Get activity counts
        activities = ExamActivity.query.filter_by(attempt_id=attempt_id).all()
        
        activity_summary = {}
        for activity in activities:
            activity_type = activity.activity_type
            if activity_type not in activity_summary:
                activity_summary[activity_type] = 0
            activity_summary[activity_type] += 1
        
        return jsonify({
            'attempt_id': attempt_id,
            'total_activities': len(activities),
            'activity_breakdown': activity_summary
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@exam_bp.route('/force-end-expired')
@login_required
@authenticated_required
def force_end_expired():
    """Manual endpoint to force end expired exams - for testing"""
    try:
        # Force database refresh to ensure we have latest data
        db.session.expire_all()
        
        incomplete_attempts = ExamAttempt.query.filter_by(
            user_id=current_user.id,
            is_completed=False
        ).all()
        
        expired_exams = []
        
        for attempt in incomplete_attempts:
            # Check if exam duration has expired
            elapsed_time = datetime.utcnow() - attempt.start_time
            time_remaining = timedelta(minutes=attempt.exam.duration_minutes) - elapsed_time
            
            if time_remaining.total_seconds() <= 0:
                # Auto-end the expired exam
                attempt.calculate_score()
                
                # Update attempt as completed
                attempt.end_time = datetime.utcnow()
                attempt.is_completed = True
                attempt.is_passed = attempt.score >= attempt.exam.passing_marks
                
                # Log the exam activity
                activity = ExamActivity(
                    user_id=current_user.id,
                    attempt_id=attempt.id,
                    activity_type='exam_force_ended',
                    description=f'Exam forcefully ended due to time expiry (manual trigger)'
                )
                db.session.add(activity)
                
                expired_exams.append(attempt.exam.title)
        
        # Commit all changes at once
        if expired_exams:
            commit_and_sync("force exam completion")
            flash(f'Forcefully ended {len(expired_exams)} expired exam(s): {", ".join(expired_exams)}', 'success')
        else:
            flash('No expired exams found to end.', 'info')
                
    except Exception as e:
        db.session.rollback()
        flash(f'Error ending exams: {str(e)}', 'error')
    
    return redirect(url_for('exam.dashboard'))


@exam_bp.route('/download-certificate/<int:attempt_id>')
@login_required
@authenticated_required
@require_valid_session
def download_certificate(attempt_id):
    """Download certificate for a passed exam attempt"""
    from flask import send_file, abort
    import platform
    import os
    
    try:
        from app.utils.certificate_generator import generate_certificate_for_attempt
    except ImportError as e:
        current_app.logger.error(f"Certificate generation import error: {e}")
        flash('Certificate generation feature is not available.', 'error')
        return redirect(url_for('exam.result', attempt_id=attempt_id))
    
    try:
        # Get the exam attempt
        attempt = ExamAttempt.query.get_or_404(attempt_id)
        
        # Verify ownership
        if attempt.user_id != current_user.id:
            flash('Access denied.', 'error')
            return redirect(url_for('exam.dashboard'))
        
        # Check if exam is completed
        if not attempt.is_completed:
            flash('Certificate is only available for completed exams.', 'warning')
            return redirect(url_for('exam.result', attempt_id=attempt_id))
        
        # Check if exam is passed
        if not attempt.is_passed:
            flash('Certificate is only available for passed exams.', 'warning')
            return redirect(url_for('exam.result', attempt_id=attempt_id))
        
        # Log environment details for debugging
        current_app.logger.info(f"Generating certificate for {attempt.user.display_name} on {platform.system()}")
        current_app.logger.info(f"Exam: {attempt.exam.title}")
        
        # Generate certificate
        try:
            certificate_bytes = generate_certificate_for_attempt(attempt)
            certificate_size = len(certificate_bytes.getvalue())
            current_app.logger.info(f"Certificate generated successfully: {certificate_size} bytes")
        except Exception as cert_error:
            current_app.logger.error(f"Certificate generation failed: {cert_error}")
            current_app.logger.error(f"Environment: {platform.system()}")
            current_app.logger.error(f"Template path exists: {os.path.exists(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'image', 'Certificate Template.jpg'))}")
            raise
        
        # Create filename
        safe_exam_name = "".join(c for c in attempt.exam.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        safe_user_name = "".join(c for c in attempt.user.display_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename = f"Certificate_{safe_exam_name}_{safe_user_name}.jpg"
        
        current_app.logger.info(f"Sending certificate as: {filename}")
        
        # Return the certificate as download
        return send_file(
            certificate_bytes,
            mimetype='image/jpeg',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        current_app.logger.error(f"Error in download_certificate: {str(e)}")
        current_app.logger.error(f"User: {current_user.display_name}, Exam: {attempt.exam.title if 'attempt' in locals() else 'Unknown'}")
        current_app.logger.error(f"Operating System: {platform.system()}")
        import traceback
        current_app.logger.error(f"Traceback: {traceback.format_exc()}")
        flash(f'Error generating certificate. Please try again or contact support.', 'error')
        return redirect(url_for('exam.result', attempt_id=attempt_id))
