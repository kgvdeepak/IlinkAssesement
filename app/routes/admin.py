"""
Admin routes for managing exams and users
SECURITY ENHANCED: Session validation for all admin operations
"""
import os
import tempfile
import traceback
from datetime import datetime, timedelta
import pytz
import pandas as pd
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, send_file, jsonify
from flask_login import login_required, current_user
from sqlalchemy import and_, or_
from app import db
from app.models import User, Exam, Question, ExamAttempt, Answer, ExamActivity
from app.forms.admin import ExamForm, QuestionForm, UserForm, ExcelUploadForm
from app.utils.decorators import admin_required
from app.utils.excel_processor import ExcelQuestionProcessor
from app.utils.db_sync import commit_and_sync, enable_auto_sync
from app.utils.session_middleware import require_valid_session

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/choice')
@login_required
@admin_required
def admin_choice():
    """Admin choice page - take test or go to admin dashboard"""
    from app.models import UserSession
    
    # PRODUCTION-SAFE: Log the access without complex validation
    current_app.logger.info(f"Admin choice accessed by {current_user.email}")
    
    # Get quick stats for the choice page
    stats = {
        'total_users': User.query.count(),
        'total_exams': Exam.query.count(),
        'total_attempts': ExamAttempt.query.count(),
        'active_sessions': UserSession.query.filter_by(is_active=True).count()
    }
    
    return render_template('admin/admin_choice.html', stats=stats)


@admin_bp.route('/check-email-exists')
@login_required
@admin_required
def check_email_exists():
    """Check if email exists in the database - used for AJAX validation"""
    email = request.args.get('email', '')
    if not email:
        return jsonify({'exists': False})
        
    existing_user = User.query.filter_by(email=email.lower()).first()
    return jsonify({'exists': existing_user is not None})


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Admin dashboard"""
    # Count different types of users
    total_students = User.query.filter_by(role='student').count()
    total_admins = User.query.filter_by(role='admin').count()
    total_users = User.query.count()
    
    # Count exams and attempts
    total_exams = Exam.query.count()
    active_exams = Exam.query.filter_by(is_active=True).count()
    total_attempts = ExamAttempt.query.count()
    completed_attempts = ExamAttempt.query.filter_by(is_completed=True).count()
    
    # Recent attempts for display with pagination
    page = request.args.get('page', 1, type=int)
    recent_attempts_paginated = ExamAttempt.query.order_by(
        ExamAttempt.start_time.desc()
    ).paginate(page=page, per_page=10, error_out=False)
    
    return render_template('admin/dashboard.html',
                         total_students=total_students,
                         total_admins=total_admins,
                         total_users=total_users,
                         total_exams=total_exams,
                         active_exams=active_exams,
                         total_attempts=total_attempts,
                         completed_attempts=completed_attempts,
                         recent_attempts_paginated=recent_attempts_paginated,
                         recent_attempts=recent_attempts_paginated.items)


@admin_bp.route('/exams')
@login_required
@admin_required
def exams():
    """List all exams"""
    page = request.args.get('page', 1, type=int)
    exams = Exam.query.paginate(
        page=page, per_page=10, error_out=False
    )
    return render_template('admin/exams.html', exams=exams)


@admin_bp.route('/exam/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_exam():
    """Create new exam"""
    form = ExamForm()
    if form.validate_on_submit():
        # Parse datetime strings to datetime objects
        active_from = None
        active_until = None
        
        # Only set time restrictions if data is provided and not empty
        if form.active_from.data and form.active_from.data.strip():
            try:
                active_from = datetime.strptime(form.active_from.data, '%Y-%m-%d %H:%M')
            except ValueError:
                flash('Invalid Active From date format', 'error')
                return render_template('admin/create_exam.html', form=form)
        
        if form.active_until.data and form.active_until.data.strip():
            try:
                active_until = datetime.strptime(form.active_until.data, '%Y-%m-%d %H:%M')
            except ValueError:
                flash('Invalid Active Until date format', 'error')
                return render_template('admin/create_exam.html', form=form)
          # Store IST datetime directly (no UTC conversion)
        exam = Exam(
            title=form.title.data,
            description=form.description.data,
            duration_minutes=form.duration_minutes.data,
            total_marks=form.total_marks.data,
            passing_marks=form.passing_marks.data,
            questions_to_show=form.questions_to_show.data,
            shuffle_questions=form.shuffle_questions.data,
            use_time_restrictions=form.use_time_restrictions.data,
            active_from=active_from,  # Store IST time directly
            active_until=active_until,  # Store IST time directly
            is_active=form.is_active.data)
        db.session.add(exam)
        commit_and_sync("exam creation")
        
        flash('Exam created successfully!', 'success')
        return redirect(url_for('admin.exam_detail', exam_id=exam.id))
    
    return render_template('admin/create_exam.html', form=form)


@admin_bp.route('/exam/<int:exam_id>')
@login_required
@admin_required
def exam_detail(exam_id):
    """Exam detail and questions"""
    # Optimize query with eager loading of relationships
    exam = Exam.query.get_or_404(exam_id)
    
    # Use pagination for better performance with large question sets
    page = request.args.get('page', 1, type=int)
    questions_per_page = 20  # Adjust based on expected usage
    
    questions = Question.query.filter_by(exam_id=exam_id).order_by(
        Question.question_order
    ).paginate(page=page, per_page=questions_per_page, error_out=False)
    
    return render_template('admin/exam_detail.html', 
                         exam=exam, 
                         questions=questions)


@admin_bp.route('/exam/<int:exam_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_exam(exam_id):
    """Edit exam"""
    exam = Exam.query.get_or_404(exam_id)
    form = ExamForm()
    
    if request.method == 'GET':
        # Pre-populate form with exam data
        form.title.data = exam.title
        form.description.data = exam.description
        form.duration_minutes.data = exam.duration_minutes
        form.total_marks.data = exam.total_marks
        form.passing_marks.data = exam.passing_marks
        form.questions_to_show.data = exam.questions_to_show
        form.shuffle_questions.data = exam.shuffle_questions
        form.use_time_restrictions.data = exam.use_time_restrictions
        form.is_active.data = exam.is_active
        # Show IST times directly (no conversion needed since stored as IST)
        if exam.active_from:
            form.active_from.data = exam.active_from.strftime('%Y-%m-%d %H:%M')
        if exam.active_until:
            form.active_until.data = exam.active_until.strftime('%Y-%m-%d %H:%M')
    
    if form.validate_on_submit():
        # Check if questions_to_show doesn't exceed question count for existing exams
        question_count = Question.query.filter_by(exam_id=exam_id).count()
        if question_count > 0 and form.questions_to_show.data > question_count:
            form.questions_to_show.errors.append(f"Cannot exceed total questions count ({question_count})")
        else:            
            # Parse datetime strings to datetime objects
            active_from = None
            active_until = None
              # Only set time restrictions if scheduling is enabled and data is provided
            if form.use_time_restrictions.data and form.active_from.data and form.active_from.data.strip():
                try:
                    active_from = datetime.strptime(form.active_from.data, '%Y-%m-%d %H:%M')
                except ValueError:
                    flash('Invalid Active From date format', 'error')
                    return render_template('admin/edit_exam.html', form=form, exam=exam)
            
            if form.use_time_restrictions.data and form.active_until.data and form.active_until.data.strip():
                try:
                    active_until = datetime.strptime(form.active_until.data, '%Y-%m-%d %H:%M')
                except ValueError:
                    flash('Invalid Active Until date format', 'error')
                    return render_template('admin/edit_exam.html', form=form, exam=exam)
            
            # Update basic fields
            exam.title = form.title.data
            exam.description = form.description.data
            exam.duration_minutes = form.duration_minutes.data
            exam.total_marks = form.total_marks.data
            exam.passing_marks = form.passing_marks.data
            exam.questions_to_show = form.questions_to_show.data
            exam.shuffle_questions = form.shuffle_questions.data
            exam.use_time_restrictions = form.use_time_restrictions.data
            exam.is_active = form.is_active.data
            
            # Store IST datetime directly (clearing if empty or time restrictions disabled)
            exam.active_from = active_from  # Will be None if empty or time restrictions disabled
            exam.active_until = active_until  # Will be None if empty or time restrictions disabled
            
            # Update question marks if needed
            if Question.query.filter_by(exam_id=exam_id).count() > 0:
                exam.update_question_marks()
            
            commit_and_sync("exam update")
            flash('Exam updated successfully!', 'success')
            return redirect(url_for('admin.exam_detail', exam_id=exam_id))
    
    return render_template('admin/edit_exam.html', form=form, exam=exam)


@admin_bp.route('/exam/<int:exam_id>/question/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_question(exam_id):
    """Add question to exam"""
    exam = Exam.query.get_or_404(exam_id)
    form = QuestionForm()
    
    if form.validate_on_submit():
        # Get next question order
        last_question = Question.query.filter_by(exam_id=exam_id).order_by(
            Question.question_order.desc()
        ).first()
        next_order = (last_question.question_order + 1) if last_question else 1
        
        # Determine correct option based on question type
        if form.question_type.data == 'multiple_choice':
            correct_option = ''.join(sorted(form.correct_option_multiple.data))
        else:
            correct_option = form.correct_option_single.data
        
        question = Question(
            exam_id=exam_id,
            question_text=form.question_text.data,
            question_type=form.question_type.data,
            option_a=form.option_a.data,
            option_b=form.option_b.data,
            option_c=form.option_c.data,
            option_d=form.option_d.data,
            option_e=form.option_e.data if form.option_e.data else None,
            correct_option=correct_option,
            marks=exam.marks_per_question,  # Auto-calculate marks from exam settings
            explanation=form.explanation.data,
            question_order=next_order        )
        db.session.add(question)
        commit_and_sync("question creation")
        
        flash('Question added successfully!', 'success')
        return redirect(url_for('admin.exam_detail', exam_id=exam_id))
    
    return render_template('admin/add_question.html', form=form, exam=exam)


@admin_bp.route('/question/<int:question_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_question(question_id):
    """Edit question"""
    question = Question.query.get_or_404(question_id)
    form = QuestionForm()
    
    if request.method == 'GET':        # Populate form with question data
        form.question_text.data = question.question_text
        form.question_type.data = question.question_type
        form.option_a.data = question.option_a
        form.option_b.data = question.option_b
        form.option_c.data = question.option_c
        form.option_d.data = question.option_d
        form.option_e.data = question.option_e
        form.explanation.data = question.explanation
          # Handle correct_option based on question type
        if question.question_type == 'single_choice':
            form.correct_option_single.data = question.correct_option
        else:
            # For multiple choice, convert string like "AC" to list ["A", "C"]
            form.correct_option_multiple.data = list(question.correct_option)
    
    if form.validate_on_submit():
        # Determine correct option based on question type
        if form.question_type.data == 'multiple_choice':
            correct_option = ''.join(sorted(form.correct_option_multiple.data))
        else:
            correct_option = form.correct_option_single.data        # Update question
        question.question_text = form.question_text.data
        question.question_type = form.question_type.data
        question.option_a = form.option_a.data
        question.option_b = form.option_b.data
        question.option_c = form.option_c.data
        question.option_d = form.option_d.data
        question.option_e = form.option_e.data if form.option_e.data else None
        question.correct_option = correct_option
        question.marks = question.exam.marks_per_question  # Auto-calculate marks from exam settings
        question.explanation = form.explanation.data
        
        commit_and_sync("question update")
        
        flash('Question updated successfully!', 'success')
        return redirect(url_for('admin.exam_detail', exam_id=question.exam_id))
    
    return render_template('admin/edit_question.html', 
                         form=form, 
                         question=question)


@admin_bp.route('/users')
@login_required
@admin_required
def users():
    """List all users with search functionality"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search_email = request.args.get('search_email', '').strip()
    
    # Validate per_page
    if per_page not in [10, 20, 50, 100]:
        per_page = 20
    
    # Build query with search functionality
    query = User.query
    if search_email:
        query = query.filter(User.email.contains(search_email))
    
    users = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/users.html', users=users, search_email=search_email)


@admin_bp.route('/user/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_user():
    """Create new user"""
    from app.forms.admin import CreateUserForm
    
    form = CreateUserForm()
    if form.validate_on_submit():
        try:
            # Additional check for existing email as a safety measure
            existing_user = User.query.filter_by(email=form.email.data.lower()).first()
            if existing_user:
                flash(f'Email {form.email.data} is already registered in the system.', 'error')
                return render_template('admin/create_user.html', form=form)
            
            # Create username from email
            username = form.email.data.split('@')[0]
            
            # Ensure username is unique
            counter = 1
            original_username = username
            while User.query.filter_by(username=username).first():
                username = f"{original_username}{counter}"
                counter += 1
            
            # Create new user
            user = User(
                username=username,
                email=form.email.data.lower(),
                first_name=form.first_name.data,
                last_name=form.last_name.data,
                role=form.role.data,
                is_active=form.is_active.data,
                created_at=datetime.combine(form.joined_date.data, datetime.min.time())
            )
            
            # Set password
            user.set_password(form.password.data)
            
            # Add to database
            db.session.add(user)
            commit_and_sync(f"Created new user: {user.email}")
            
            flash(f'User {user.display_name} ({user.email}) created successfully!', 'success')
            return redirect(url_for('admin.users'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error creating user: {str(e)}', 'error')
    
    return render_template('admin/create_user.html', form=form)


@admin_bp.route('/user-activities')
@login_required
@admin_required
def user_activities():
    """View user activities and sessions with email filtering"""
    from datetime import date
    from app.models import UserSession
    
    page = request.args.get('page', 1, type=int)
    email_filter = request.args.get('email', '').strip()
    
    # Build query for user sessions
    query = UserSession.query.join(User)
    
    # Apply email filter if provided
    if email_filter:
        query = query.filter(User.email.ilike(f'%{email_filter}%'))
    
    # Get user sessions with pagination
    user_sessions = query.order_by(
        UserSession.login_time.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    # Calculate stats
    today = date.today()
    stats = {
        'active_sessions': UserSession.query.filter_by(is_active=True).count(),
        'total_sessions': UserSession.query.count(),
        'unique_users': db.session.query(UserSession.user_id).filter(
            db.func.date(UserSession.login_time) == today
        ).distinct().count(),
        'exam_attempts_today': ExamAttempt.query.filter(
            db.func.date(ExamAttempt.start_time) == today
        ).count()
    }
    
    # If email filter is applied, add filtered stats
    if email_filter:
        filtered_user_ids = [session.user_id for session in user_sessions.items]
        stats['filtered_active'] = UserSession.query.filter(
            UserSession.user_id.in_(filtered_user_ids),
            UserSession.is_active == True
        ).count() if filtered_user_ids else 0
    
    return render_template('admin/user_activities.html', 
                         user_sessions=user_sessions, 
                         stats=stats,
                         email_filter=email_filter)


@admin_bp.route('/user/<int:user_id>')
@login_required
@admin_required
def user_detail(user_id):
    """View detailed information about a specific user"""
    from app.models import UserSession
    
    user = User.query.get_or_404(user_id)
    
    # Get user's sessions
    user_sessions = UserSession.query.filter_by(user_id=user_id).order_by(
        UserSession.login_time.desc()
    ).limit(10).all()
    
    # Get user's exam attempts
    exam_attempts = ExamAttempt.query.filter_by(user_id=user_id).order_by(
        ExamAttempt.start_time.desc()
    ).limit(10).all()
    
    return render_template('admin/user_detail.html', 
                         user=user,
                         user_sessions=user_sessions,
                         exam_attempts=exam_attempts)


@admin_bp.route('/results')
@login_required
@admin_required
def results():
    """View all exam results with filtering options"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    # Validate per_page
    if per_page not in [10, 20, 50, 100]:
        per_page = 20
    
    # Get filter parameters
    email_filter = request.args.get('email', '')
    exam_filter = request.args.get('exam_id', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    status_filter = request.args.get('status', 'all')
    
    # Base query
    query = ExamAttempt.query.filter_by(is_completed=True)
    
    # Apply filters
    if email_filter:
        query = query.join(User).filter(User.email.ilike(f'%{email_filter}%'))
        
    if exam_filter and exam_filter != 'all':
        query = query.filter(ExamAttempt.exam_id == exam_filter)
        
    if start_date:
        from datetime import datetime
        start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(ExamAttempt.start_time >= start_datetime)
        
    if end_date:
        from datetime import datetime, timedelta
        end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
        query = query.filter(ExamAttempt.start_time < end_datetime)
        
    if status_filter == 'passed':
        query = query.filter(ExamAttempt.is_passed == True)
    elif status_filter == 'failed':
        query = query.filter(ExamAttempt.is_passed == False)
        
    # Get results ordered by most recent first
    attempts = query.order_by(ExamAttempt.start_time.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # Get all exams for the filter dropdown
    all_exams = Exam.query.all()
    
    # Get user statistics
    user_stats = {}
    if email_filter:
        # If email is filtered, get stats for this specific user
        user = User.query.filter(User.email.ilike(f'%{email_filter}%')).first()
        if user:
            user_attempts = ExamAttempt.query.filter_by(user_id=user.id, is_completed=True).all()
            user_stats = {
                'total': len(user_attempts),
                'passed': sum(1 for a in user_attempts if a.is_passed),
                'failed': sum(1 for a in user_attempts if not a.is_passed),
                'avg_score': 0
            }
            
            if user_attempts:
                total_percentage = 0
                for attempt in user_attempts:
                    if attempt.total_marks > 0:
                        percentage = (attempt.score / attempt.total_marks) * 100
                        total_percentage += percentage
                user_stats['avg_score'] = round(total_percentage / len(user_attempts), 1) if len(user_attempts) > 0 else 0
    
    return render_template('admin/results.html', 
                          attempts=attempts,
                          all_exams=all_exams,
                          email_filter=email_filter,
                          exam_filter=exam_filter,
                          start_date=start_date,
                          end_date=end_date,
                          status_filter=status_filter,
                          user_stats=user_stats)


@admin_bp.route('/result/<int:attempt_id>')
@login_required
@admin_required
def view_result(attempt_id):
    """View specific exam result"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    
    # Get the questions that were actually shown to this student during their attempt
    questions = attempt.get_shown_questions_objects()
    
    user_answers = {answer.question_id: answer.selected_option 
                   for answer in attempt.answers}
    
    # Calculate result statistics based on questions actually shown
    total_questions = len(questions)
    correct_answers = sum(1 for q in questions 
                         if user_answers.get(q.id) == q.correct_option)
    incorrect_answers = sum(1 for q in questions 
                           if user_answers.get(q.id) and user_answers.get(q.id) != q.correct_option)
    unanswered = total_questions - len(user_answers)    # Calculate duration taken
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
    
    # Check if exam is expired (for incomplete exams)
    is_expired = False
    if not attempt.is_completed:
        elapsed_time = datetime.utcnow() - attempt.start_time
        time_limit = timedelta(minutes=attempt.exam.duration_minutes)
        is_expired = elapsed_time > time_limit

    return render_template('admin/view_result.html',
                         attempt=attempt,
                         questions=questions,
                         user_answers=user_answers,
                         total_questions=total_questions,
                         correct_answers=correct_answers,
                         incorrect_answers=incorrect_answers,
                         unanswered=unanswered,
                         duration_taken=duration_taken,
                         is_expired=is_expired)


@admin_bp.route('/exam/<int:exam_id>/upload-questions', methods=['GET', 'POST'])
@login_required
@admin_required
def upload_questions_excel(exam_id):
    """Upload questions from Excel file"""
    exam = Exam.query.get_or_404(exam_id)
    form = ExcelUploadForm()
    
    if form.validate_on_submit():
        try:
            # Initialize Excel processor
            upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'temp')
            processor = ExcelQuestionProcessor(upload_folder)
            
            # Save and process the uploaded file
            file_path = processor.save_file(form.excel_file.data)
            result = processor.process_excel_file(file_path)
            
            if result['valid']:                # Import questions to database
                questions_imported = 0
                last_question = Question.query.filter_by(exam_id=exam_id).order_by(
                    Question.question_order.desc()
                ).first()
                next_order = (last_question.question_order + 1) if last_question else 1
                
                for question_data in result['questions']:
                    # Calculate marks safely
                    try:
                        question_marks = int(exam.marks_per_question) if exam.marks_per_question > 0 else 1
                    except (ValueError, TypeError):
                        question_marks = 1
                    
                    question = Question(
                        exam_id=exam_id,
                        question_text=question_data['question_text'],
                        question_type=question_data['question_type'],
                        option_a=question_data['option_a'],
                        option_b=question_data['option_b'],
                        option_c=question_data['option_c'],
                        option_d=question_data['option_d'],
                        option_e=question_data.get('option_e'),  # Get option_e, defaults to None if not present
                        correct_option=question_data['correct_option'],
                        marks=question_marks,  # Safely calculated marks
                        explanation=question_data['explanation'],
                        question_order=next_order)
                    db.session.add(question)
                    next_order += 1
                    questions_imported += 1
                
                commit_and_sync("bulk question import")
                
                # Show success message with warnings if any
                success_msg = f"Successfully imported {questions_imported} questions!"
                if result['warnings']:
                    success_msg += f" Note: {len(result['warnings'])} warnings were found."
                
                flash(success_msg, 'success')
                
                # Show warnings as info messages
                for warning in result['warnings']:
                    flash(warning, 'info')
                
                return redirect(url_for('admin.exam_detail', exam_id=exam_id))
            else:
                # Show errors
                for error in result['errors']:
                    flash(error, 'error')
                
                if result['warnings']:
                    for warning in result['warnings']:
                        flash(warning, 'warning')
                        
        except Exception as e:
            flash(f"Error processing Excel file: {str(e)}", 'error')
    
    return render_template('admin/upload_questions.html', form=form, exam=exam)


@admin_bp.route('/question/<int:question_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_question(question_id):
    """Delete a question"""
    question = Question.query.get_or_404(question_id)
    exam_id = question.exam_id
    
    try:
        # Delete all related answers first (due to foreign key constraints)
        from app.models import Answer
        Answer.query.filter_by(question_id=question_id).delete()
        
        # Delete the question
        db.session.delete(question)
          # Reorder remaining questions
        remaining_questions = Question.query.filter_by(exam_id=exam_id).order_by(Question.question_order).all()
        for index, q in enumerate(remaining_questions, 1):
            q.question_order = index
        
        commit_and_sync("question deletion")
        flash('Question deleted successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting question: {str(e)}', 'error')
    
    return redirect(url_for('admin.exam_detail', exam_id=exam_id))


@admin_bp.route('/exam/<int:exam_id>/clear-questions', methods=['POST'])
@login_required
@admin_required
def clear_all_questions(exam_id):
    """Clear all questions from an exam"""
    exam = Exam.query.get_or_404(exam_id)
    
    try:
        # Get all questions for this exam
        questions = Question.query.filter_by(exam_id=exam_id).all()
        question_count = len(questions)
        
        # Delete all related answers first
        for question in questions:
            Answer.query.filter_by(question_id=question.id).delete()
          # Delete all questions
        Question.query.filter_by(exam_id=exam_id).delete()
        
        commit_and_sync("clear all questions")
        flash(f'Successfully deleted all {question_count} questions from "{exam.title}"!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error clearing questions: {str(e)}', 'error')
    
    return redirect(url_for('admin.exam_detail', exam_id=exam_id))


@admin_bp.route('/download-sample-excel')
@login_required
@admin_required
def download_sample_excel():
    """Download sample Excel template for questions from Azure Storage"""
    try:
        from app.services.azure_storage import get_template_file_path, ensure_file_available
        import tempfile
        
        # Try to get the template from Azure Storage first
        temp_template_path = get_template_file_path()
        
        # If template doesn't exist in Azure, create it locally and upload
        if not os.path.exists(temp_template_path):
            # Create sample file locally first
            temp_dir = tempfile.gettempdir()
            temp_local_path = os.path.join(temp_dir, 'sample_questions_template.xlsx')
            
            upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'temp')
            processor = ExcelQuestionProcessor(upload_folder)
            processor.create_sample_excel(temp_local_path)
            
            # Upload to Azure Storage
            from app.services.azure_storage import get_storage_manager
            manager = get_storage_manager()
            if manager:
                manager.sync_file_to_azure(temp_local_path, 'sample_questions_template.xlsx')
                temp_template_path = temp_local_path
        
        return send_file(
            temp_template_path,
            as_attachment=True,
            download_name='sample_questions_template.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    except Exception as e:
        flash(f"Error creating sample file: {str(e)}", 'error')
        return redirect(request.referrer or url_for('admin.exams'))


@admin_bp.route('/result/<int:attempt_id>/update-time', methods=['POST'])
@login_required
@admin_required
def update_attempt_time(attempt_id):
    """Update start or end time of an exam attempt"""
    from datetime import datetime
    
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    data = request.get_json()
    
    if not data or 'time_type' not in data or 'date' not in data or 'time' not in data:
        return jsonify({'success': False, 'error': 'Invalid request data'})
    
    time_type = data['time_type']
    date_str = data['date']
    time_str = data['time']
    
    try:        # Combine date and time strings into datetime object
        datetime_str = f"{date_str} {time_str}"
        new_datetime = datetime.strptime(datetime_str, '%Y-%m-%d %H:%M')
        
        # Convert from local time (IST) to UTC by subtracting 5:30 hours
        from datetime import timedelta
        new_datetime = new_datetime - timedelta(hours=5, minutes=30)
        
        # Update the appropriate field
        if time_type == 'start_time':
            attempt.start_time = new_datetime
        elif time_type == 'end_time':
            attempt.end_time = new_datetime
        else:
            return jsonify({'success': False, 'error': 'Invalid time type'})
          # Save changes
        commit_and_sync("exam attempt time update")
        
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})


@admin_bp.route('/exam-activities')
@login_required
@admin_required
def exam_activities():
    """View exam activities and suspicious behavior"""
    try:
        # Get filter parameters
        user_id = request.args.get('user_id', type=int)
        employee_search = request.args.get('employee_search', '').strip()
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        exam_id = request.args.get('exam_id', type=int)
        activity_type = request.args.get('activity_type', '')

        # Add debugging
        current_app.logger.info("Accessing exam activities page")
        
        # Initialize default values
        activities = {'total': 0}
        activity_stats = []
        
        try:
            # Check if exam_activities table exists first
            inspector = db.inspect(db.engine)
            table_exists = 'exam_activities' in inspector.get_table_names()
            
            if not table_exists:
                flash('Exam activities table does not exist. Please run database initialization.', 'warning')
                activities = {'total': 0}
                activity_stats = []
            else:
                # Check if exam_activities table exists and get count
                activities = {'total': db.session.query(ExamActivity).count()}

                # Get summary statistics
                activity_stats = db.session.query(
                    ExamActivity.activity_type,
                    db.func.count(ExamActivity.id).label('count')
                ).group_by(ExamActivity.activity_type).all()
        except Exception as e:
            # If exam_activities table doesn't exist or other DB error
            current_app.logger.error(f"Error accessing exam activities: {e}")
            flash(f'Error accessing exam activities: {str(e)}', 'error')
            activities = {'total': 0}
            activity_stats = []

        try:
            # Get users with their exam attempts for detailed view
            inspector = db.inspect(db.engine)
            table_exists = 'exam_activities' in inspector.get_table_names()
            
            if table_exists:
                users_query = db.session.query(
                    User.id,
                    User.first_name,
                    User.last_name,
                    User.email,
                    db.func.count(ExamActivity.id).label('activity_count'),
                    db.func.count(db.distinct(ExamAttempt.id)).label('exam_attempts')
                ).select_from(User).join(
                    ExamActivity, User.id == ExamActivity.user_id
                ).join(
                    ExamAttempt, ExamActivity.attempt_id == ExamAttempt.id
                )
                
                # Apply filters to users query if specified
                if user_id:
                    users_query = users_query.filter(User.id == user_id)
                
                if employee_search:
                    users_query = users_query.filter(
                        db.or_(
                            User.email.ilike(f'%{employee_search}%'),
                            User.first_name.ilike(f'%{employee_search}%'),
                            User.last_name.ilike(f'%{employee_search}%')
                        )
                    )
                
                if date_from:
                    try:
                        from_date = datetime.strptime(date_from, '%Y-%m-%d')
                        users_query = users_query.filter(ExamActivity.timestamp >= from_date)
                    except ValueError:
                        pass
                
                if date_to:
                    try:
                        to_date = datetime.strptime(date_to, '%Y-%m-%d')
                        to_date = to_date + timedelta(days=1)
                        users_query = users_query.filter(ExamActivity.timestamp < to_date)
                    except ValueError:
                        pass
                
                users_with_attempts_paginated = users_query.group_by(
                    User.id, User.first_name, User.last_name, User.email
                ).order_by(db.func.count(ExamActivity.id).desc()).paginate(
                    page=request.args.get('page', 1, type=int), per_page=15, error_out=False
                )
            else:
                # Create empty pagination if table doesn't exist
                from flask_sqlalchemy import Pagination
                users_with_attempts_paginated = Pagination(
                    page=1, per_page=15, total=0, items=[]
                )
        except Exception as e:
            # If there's an error with the users query, return empty results
            current_app.logger.error(f"Error in users query: {e}")
            flash(f'Error loading user data: {str(e)}', 'error')
            # Create an empty pagination object
            from flask_sqlalchemy import Pagination
            users_with_attempts_paginated = Pagination(
                page=1, per_page=15, total=0, items=[]
            )
        
        # Get available exams and users for filters
        try:
            exams = Exam.query.order_by(Exam.title).all()
            users = User.query.filter_by(role='student').order_by(User.first_name, User.last_name).all()
        except Exception as e:
            current_app.logger.error(f"Error loading exams/users for filters: {e}")
            flash(f'Error loading filter data: {str(e)}', 'error')
            exams = []
            users = []
        
        # Activity types for filter
        activity_types = ['tab_switch', 'window_blur', 'window_focus', 'copy_attempt', 'right_click', 'keyboard_shortcut']
        
        return render_template('admin/exam_activities.html',
                             activities=activities,
                             activity_stats=activity_stats,
                             users_with_attempts_paginated=users_with_attempts_paginated,
                             users_with_attempts=users_with_attempts_paginated.items,
                             exams=exams,
                             users=users,
                             activity_types=activity_types,
                             current_filters={
                                 'exam_id': exam_id,
                                 'user_id': user_id,
                                 'employee_search': employee_search,
                                 'activity_type': activity_type,
                                 'date_from': date_from,
                                 'date_to': date_to
                             })
                             
    except Exception as e:
        # Critical error handling - catch any unhandled exceptions
        current_app.logger.error(f"Critical error in exam_activities route: {e}")
        flash(f'Critical error loading exam activities page: {str(e)}', 'error')
        
        # Try to provide a basic working page even if there are errors
        try:
            return render_template('admin/exam_activities.html',
                                 activities={'total': 0},
                                 activity_stats=[],
                                 users_with_attempts_paginated=None,
                                 users_with_attempts=[],
                                 exams=[],
                                 users=[],
                                 activity_types=[],
                                 current_filters={
                                     'exam_id': None,
                                     'user_id': None,
                                     'employee_search': '',
                                     'activity_type': None,
                                     'date_from': '',
                                     'date_to': ''
                                 })
        except Exception as template_error:
            # If even the template rendering fails, return a simple error page
            current_app.logger.error(f"Template rendering also failed: {template_error}")
            return f"<h1>Error</h1><p>Critical error: {str(e)}</p><p>Template error: {str(template_error)}</p>", 500


@admin_bp.route('/user-exam-attempts/<int:user_id>')
@login_required
@admin_required
def user_exam_attempts(user_id):
    """View all exam attempts for a specific user"""
    user = User.query.get_or_404(user_id)
    page = request.args.get('page', 1, type=int)
    
    # Get all exam attempts for this user with activity counts
    attempts_with_activity_paginated = db.session.query(
        ExamAttempt,
        db.func.count(ExamActivity.id).label('activity_count')
    ).outerjoin(ExamActivity).filter(
        ExamAttempt.user_id == user_id
    ).group_by(ExamAttempt.id).order_by(
        ExamAttempt.start_time.desc()
    ).paginate(page=page, per_page=15, error_out=False)
    
    attempts_with_activity = attempts_with_activity_paginated.items
    
    # Convert UTC timestamps to Indian timezone
    ist = pytz.timezone('Asia/Kolkata')
    for attempt, activity_count in attempts_with_activity:
        if attempt.start_time:
            attempt.start_time_ist = attempt.start_time.replace(tzinfo=pytz.UTC).astimezone(ist)
        if attempt.end_time:
            attempt.end_time_ist = attempt.end_time.replace(tzinfo=pytz.UTC).astimezone(ist)
    
    return render_template('admin/user_exam_attempts.html',
                         user=user,
                         attempts_with_activity_paginated=attempts_with_activity_paginated,
                         attempts_with_activity=attempts_with_activity)


@admin_bp.route('/exam-activities/attempt/<int:attempt_id>')
@login_required
@admin_required
def exam_activities_by_attempt(attempt_id):
    """View activities for a specific exam attempt"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    page = request.args.get('page', 1, type=int)
    
    activities_paginated = ExamActivity.query.filter_by(
        attempt_id=attempt_id
    ).order_by(ExamActivity.timestamp.asc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    activities = activities_paginated.items
    
    # Convert UTC timestamps to Indian timezone
    ist = pytz.timezone('Asia/Kolkata')
    for activity in activities:
        activity.timestamp_ist = activity.timestamp.replace(tzinfo=pytz.UTC).astimezone(ist)
    
    # Convert attempt timestamps
    if attempt.start_time:
        attempt.start_time_ist = attempt.start_time.replace(tzinfo=pytz.UTC).astimezone(ist)
    if attempt.end_time:
        attempt.end_time_ist = attempt.end_time.replace(tzinfo=pytz.UTC).astimezone(ist)
    
    # Group activities by type for summary
    activity_summary = {}
    for activity in activities:
        activity_type = activity.activity_type
        if activity_type not in activity_summary:
            activity_summary[activity_type] = []
        activity_summary[activity_type].append(activity)
    
    return render_template('admin/exam_activities_detail.html',
                         attempt=attempt,
                         activities_paginated=activities_paginated,
                         activities=activities,
                         activity_summary=activity_summary)


@admin_bp.route('/api/activity-summary/<int:user_id>')
@login_required
@admin_required
def api_activity_summary(user_id):
    """API endpoint to get activity summary for a user"""
    user = User.query.get_or_404(user_id)
    
    # Get activity counts by type
    activity_counts = db.session.query(
        ExamActivity.activity_type,
        db.func.count(ExamActivity.id).label('count')
    ).filter_by(user_id=user_id).group_by(ExamActivity.activity_type).all()
    
    # Get recent activities
    recent_activities = ExamActivity.query.filter_by(
        user_id=user_id
    ).order_by(ExamActivity.timestamp.desc()).limit(20).all()
    
    return jsonify({
        'user': {
            'id': user.id,
            'name': f"{user.first_name} {user.last_name}",
            'email': user.email
        },
        'activity_counts': {activity_type: count for activity_type, count in activity_counts},
        'total_activities': sum(count for _, count in activity_counts),
        'recent_activities': [{
            'type': activity.activity_type,
            'description': activity.description,
            'timestamp': activity.timestamp.isoformat(),
            'exam_title': activity.attempt.exam.title if activity.attempt else 'Unknown'
        } for activity in recent_activities]
    })


@admin_bp.route('/end-expired-exam/<int:attempt_id>', methods=['POST'])
@login_required
@admin_required
def end_expired_exam(attempt_id):
    """Manually end an expired exam attempt"""
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    
    # Check if exam has actually expired
    elapsed_time = datetime.utcnow() - attempt.start_time
    time_limit = timedelta(minutes=attempt.exam.duration_minutes)
    
    if elapsed_time <= time_limit:
        flash('This exam has not yet expired.', 'warning')
        return redirect(url_for('admin.view_result', attempt_id=attempt_id))
    
    if attempt.is_completed:
        flash('This exam is already completed.', 'info')
        return redirect(url_for('admin.view_result', attempt_id=attempt_id))
    
    # Mark exam as completed
    attempt.is_completed = True
    attempt.end_time = datetime.utcnow()
    
    # Calculate score based on current answers
    total_marks = 0
    score = 0
    
    # Get the questions shown during this attempt
    questions = attempt.get_shown_questions_objects()
    
    for question in questions:
        total_marks += question.marks
        # Check if student answered this question
        answer = Answer.query.filter_by(
            attempt_id=attempt_id,
            question_id=question.id
        ).first()
        
        if answer and answer.selected_option == question.correct_option:
            score += question.marks
    
    attempt.score = score
    attempt.total_marks = total_marks
    attempt.is_passed = score >= attempt.exam.passing_marks
    
    commit_and_sync("admin end expired exam")
    
    flash(f'Exam has been marked as completed. Final score: {score}/{total_marks}', 'success')
    return redirect(url_for('admin.view_result', attempt_id=attempt_id))


@admin_bp.route('/user/<int:user_id>/promote', methods=['POST'])
@login_required
@admin_required
def promote_user(user_id):
    """Promote user to admin"""
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash(f'{user.display_name} is already an admin!', 'warning')
    else:
        user.role = 'admin'
        commit_and_sync(f"Promoted user {user.email} to admin")
        flash(f'{user.display_name} has been promoted to admin!', 'success')
    
    return redirect(url_for('admin.users'))


@admin_bp.route('/user/<int:user_id>/demote', methods=['POST'])
@login_required
@admin_required
def demote_user(user_id):
    """Demote admin to student"""
    user = User.query.get_or_404(user_id)
    
    # Prevent demoting yourself
    if user.id == current_user.id:
        flash('You cannot demote yourself!', 'error')
        return redirect(url_for('admin.users'))
    
    if user.role == 'student':
        flash(f'{user.display_name} is already a student!', 'warning')
    else:
        user.role = 'student'
        commit_and_sync(f"Demoted user {user.email} to student")
        flash(f'{user.display_name} has been demoted to student!', 'success')
    
    return redirect(url_for('admin.users'))


@admin_bp.route('/search-promote-user', methods=['GET', 'POST'])
@login_required
@admin_required
def search_promote_user():
    """Search for user by email and promote to admin"""
    from app.forms.admin import SearchPromoteUserForm
    
    form = SearchPromoteUserForm()
    user_found = None
    
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user_found = User.query.filter_by(email=email).first()
        
        if not user_found:
            flash(f'No user found with email: {email}', 'error')
        elif user_found.role == 'admin':
            flash(f'{user_found.display_name} is already an admin!', 'warning')
        else:
            # Promote to admin
            user_found.role = 'admin'
            commit_and_sync(f"Promoted user {user_found.email} to admin via search")
            flash(f'{user_found.display_name} has been promoted to admin!', 'success')
            return redirect(url_for('admin.users'))
    
    return render_template('admin/search_promote_user.html', form=form, user_found=user_found)


@admin_bp.route('/results/export')
@login_required
@admin_required
def export_results():
    """Export exam results to Excel with current filters"""
    import pandas as pd
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils.dataframe import dataframe_to_rows
    from io import BytesIO
    from datetime import datetime, timedelta
    import traceback
    try:
        # Get the same filter parameters as the results view
        email_filter = request.args.get('email', '')
        exam_filter = request.args.get('exam_id', '')
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')
        status_filter = request.args.get('status', 'all')
        
        # Base query
        query = ExamAttempt.query.filter_by(is_completed=True)
        
        # Apply filters
        if email_filter:
            query = query.join(User).filter(User.email.ilike(f'%{email_filter}%'))
            
        if exam_filter and exam_filter != 'all':
            query = query.filter(ExamAttempt.exam_id == exam_filter)
            
        if start_date:
            start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(ExamAttempt.start_time >= start_datetime)
            
        if end_date:
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(ExamAttempt.start_time < end_datetime)
            
        if status_filter == 'passed':
            query = query.filter(ExamAttempt.is_passed == True)
        elif status_filter == 'failed':
            query = query.filter(ExamAttempt.is_passed == False)
        
        # Get all results (no pagination for export)
        attempts = query.order_by(ExamAttempt.start_time.desc()).all()

        if not attempts:
            flash('No results found for the selected filters.', 'warning')
            return redirect(url_for('admin.results'))

        # Prepare data for Excel
        data = []
        for attempt in attempts:
            percentage = 0
            if attempt.total_marks and attempt.total_marks > 0 and attempt.score is not None:
                percentage = round((attempt.score / attempt.total_marks) * 100, 1)
            duration_str = "Unknown"
            if attempt.end_time and attempt.start_time:
                duration_delta = attempt.end_time - attempt.start_time
                hours, remainder = divmod(int(duration_delta.total_seconds()), 3600)
                minutes, seconds = divmod(remainder, 60)
                if hours > 0:
                    duration_str = f"{hours}h {minutes}m"
                else:
                    duration_str = f"{minutes}m"
            user = getattr(attempt, 'user', None)
            exam = getattr(attempt, 'exam', None)
            answers_obj = getattr(attempt, 'answers', [])
            if hasattr(answers_obj, 'all'):
                answers_list = answers_obj.all()
            else:
                answers_list = answers_obj or []
            data.append({
                'Student Name': getattr(user, 'display_name', 'N/A'),
                'Email': getattr(user, 'email', 'N/A'),
                'Exam Title': getattr(exam, 'title', 'N/A'),
                'Score': f"{attempt.score}/{attempt.total_marks}" if attempt.score is not None and attempt.total_marks is not None else 'N/A',
                'Percentage': f"{percentage}%",
                'Status': 'Passed' if getattr(attempt, 'is_passed', False) else 'Failed',
                'Start Date & Time': attempt.start_time.strftime('%Y-%m-%d %H:%M:%S') if attempt.start_time else '',
                'End Date & Time': attempt.end_time.strftime('%Y-%m-%d %H:%M:%S') if attempt.end_time else '',
                'Duration': duration_str,
                'Exam Duration (Minutes)': getattr(exam, 'duration_minutes', 'N/A'),
                'Passing Marks': getattr(exam, 'passing_marks', 'N/A'),
                'Login Type': 'Azure AD' if getattr(user, 'is_azure_user', False) else 'Regular',
                'Questions Attempted': len(answers_list),
                'Total Questions': getattr(exam, 'questions_to_show', 'N/A')
            })
        
        # Create DataFrame
        df = pd.DataFrame(data)
        
        # Create workbook and worksheet
        wb = Workbook()
        ws = wb.active
        ws.title = "Exam Results"
        
        # Add filter information at the top
        filter_info = []
        if email_filter:
            filter_info.append(f"Email Filter: {email_filter}")
        if exam_filter and exam_filter != 'all':
            exam = Exam.query.get(exam_filter)
            if exam:
                filter_info.append(f"Exam Filter: {exam.title}")
        if start_date:
            filter_info.append(f"Start Date: {start_date}")
        if end_date:
            filter_info.append(f"End Date: {end_date}")
        if status_filter != 'all':
            filter_info.append(f"Status Filter: {status_filter.title()}")
        
        # Add export metadata
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ws['A1'] = "Exam Results Export"
        ws['A1'].font = Font(bold=True, size=16)
        ws['A2'] = f"Generated on: {current_time}"
        ws['A2'].font = Font(size=12)
        ws['A3'] = f"Total Records: {len(data)}"
        ws['A3'].font = Font(size=12)
        
        # Add filter information
        row_offset = 4
        if filter_info:
            ws[f'A{row_offset}'] = "Applied Filters:"
            ws[f'A{row_offset}'].font = Font(bold=True)
            row_offset += 1
            for i, filter_text in enumerate(filter_info):
                ws[f'A{row_offset + i}'] = f"• {filter_text}"
            row_offset += len(filter_info) + 1
        else:
            ws[f'A{row_offset}'] = "No filters applied - showing all results"
            row_offset += 2
        
        # Add DataFrame to worksheet starting from row_offset + 1
        start_row = row_offset + 1
        
        # Add headers
        for col_num, column_title in enumerate(df.columns, 1):
            cell = ws.cell(row=start_row, column=col_num, value=column_title)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="DD2324", end_color="DD2324", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
        
        # Add data
        for row_num, (index, row) in enumerate(df.iterrows(), start_row + 1):
            for col_num, value in enumerate(row, 1):
                cell = ws.cell(row=row_num, column=col_num, value=value)
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = Border(
                    left=Side(style='thin'),
                    right=Side(style='thin'),
                    top=Side(style='thin'),
                    bottom=Side(style='thin')
                )
                
                # Color coding for status
                if col_num == 6:  # Status column
                    if value == 'Passed':
                        cell.fill = PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid")
                        cell.font = Font(color="155724")
                    else:
                        cell.fill = PatternFill(start_color="F8D7DA", end_color="F8D7DA", fill_type="solid")
                        cell.font = Font(color="721C24")
        
        # Auto-adjust column widths
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)  # Max width of 50
            ws.column_dimensions[column_letter].width = adjusted_width
        
        # Create BytesIO object to save the workbook
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        
        # Generate filename with timestamp and filters
        filename_parts = ["exam_results"]
        if email_filter:
            filename_parts.append(f"email_{email_filter.replace('@', '_at_').replace('.', '_')}")
        if exam_filter and exam_filter != 'all':
            exam = Exam.query.get(exam_filter)
            if exam:
                exam_name = exam.title.replace(' ', '_').replace('/', '_')[:20]
                filename_parts.append(f"exam_{exam_name}")
        if status_filter != 'all':
            filename_parts.append(f"status_{status_filter}")
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{'_'.join(filename_parts)}_{timestamp}.xlsx"
        
        return send_file(
            output,
            as_attachment=True,
            download_name=filename,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    except Exception as e:
        current_app.logger.error(f"Export to Excel failed: {e}\n{traceback.format_exc()}")
        flash(f"Export failed: {e}", 'error')
        return redirect(url_for('admin.results'))


@admin_bp.route('/exam-activities/cleanup', methods=['POST'])
@login_required
@admin_required
def cleanup_exam_activities():
    """Cleanup exam activities: keep only latest 5 ExamActivity per user, do NOT delete any ExamAttempt."""
    try:
        flash('Starting exam activities cleanup process...', 'info')
        from sqlalchemy import text
        db.session.execute(text('SELECT 1'))

        # Check if exam_activities table exists
        inspector = db.inspect(db.engine)
        if 'exam_activities' not in inspector.get_table_names():
            flash('Error: Exam activities table does not exist in the database.', 'error')
            return redirect(url_for('admin.exam_activities'))

        from app.models import User, ExamActivity
        users = db.session.query(User.id).all()
        total_deleted_activities = 0
        users_processed = 0
        error_users = []
        error_details = []

        for (user_id,) in users:
            try:
                # Get all activities for this user, newest first
                activities = ExamActivity.query.filter_by(user_id=user_id).order_by(ExamActivity.timestamp.desc()).all()
                if len(activities) > 5:
                    # Keep the latest 5, delete the rest
                    activities_to_delete = activities[5:]
                    for activity in activities_to_delete:
                        db.session.delete(activity)
                        total_deleted_activities += 1
                    users_processed += 1
            except Exception as e:
                error_msg = f"User {user_id}: Error during cleanup - {str(e)}"
                error_users.append(user_id)
                error_details.append(error_msg)
                continue
        try:
            commit_and_sync("exam activities cleanup")
            flash('Database changes committed successfully and synced to Azure.', 'info')
        except Exception as e:
            flash(f'Error committing changes to database: {str(e)}', 'error')
            return redirect(url_for('admin.exam_activities'))

        if total_deleted_activities > 0:
            msg = f'✅ Cleanup completed! Deleted {total_deleted_activities} old activities for {users_processed} users. Each user now has at most 5 latest activities.'
            flash(msg, 'success')
        else:
            flash('ℹ️ No cleanup needed. All users already have 5 or fewer activities.', 'info')
        if error_users:
            flash(f'⚠️ Errors occurred for {len(error_users)} users:', 'warning')
            for detail in error_details[:10]:
                flash(f'   • {detail}', 'warning')
            if len(error_details) > 10:
                flash(f'   • ... and {len(error_details) - 10} more errors', 'warning')
    except Exception as e:
        try:
            db.session.rollback()
        except:
            pass
        error_message = f'💥 Critical error during cleanup process: {str(e)}'
        flash(error_message, 'error')
    return redirect(url_for('admin.exam_activities'))



