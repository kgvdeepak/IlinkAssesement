"""
Database models for the exam portal
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class User(UserMixin, db.Model):
    """User model for students and admins"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=True)  # For regular login users
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='student')  # student, admin
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    azure_object_id = db.Column(db.String(100), unique=True)  # Azure AD Object ID
    
    # Relationships
    exam_attempts = db.relationship('ExamAttempt', backref='user', lazy='dynamic')
    user_sessions = db.relationship('UserSession', backref='user', lazy='dynamic')
    
    @property
    def display_name(self):
        """Return full name for display"""
        return f"{self.first_name} {self.last_name}"
    
    def set_password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check password"""
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)
    
    @property
    def is_azure_user(self):
        """Check if user is Azure AD user"""
        return self.azure_object_id is not None
    
    def __repr__(self):
        return f'<User {self.email}>'


class UserSession(db.Model):
    """Track user login sessions for admin visibility"""
    __tablename__ = 'user_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    logout_time = db.Column(db.DateTime)
    ip_address = db.Column(db.String(45))  # IPv6 compatible
    user_agent = db.Column(db.Text)
    session_token = db.Column(db.String(100), unique=True)
    is_active = db.Column(db.Boolean, default=True)
    
    def __repr__(self):
        return f'<UserSession {self.user.email} at {self.login_time}>'


class Exam(db.Model):
    """Exam model"""
    __tablename__ = 'exams'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    duration_minutes = db.Column(db.Integer, nullable=False)
    total_marks = db.Column(db.Integer, nullable=False, default=100)
    passing_marks = db.Column(db.Integer, nullable=False)
    questions_to_show = db.Column(db.Integer, nullable=False, default=10)  # How many questions to show to students
    shuffle_questions = db.Column(db.Boolean, default=True)  # Whether to shuffle questions
    is_active = db.Column(db.Boolean, default=True)
    use_time_restrictions = db.Column(db.Boolean, default=False)  # Whether to use time-based scheduling
    active_from = db.Column(db.DateTime)  # When exam becomes active (IST converted to UTC)
    active_until = db.Column(db.DateTime)  # When exam becomes inactive (IST converted to UTC)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
      # Relationships
    questions = db.relationship('Question', backref='exam', lazy='dynamic', cascade='all, delete-orphan')
    attempts = db.relationship('ExamAttempt', backref='exam', lazy='dynamic')
    
    @property
    def marks_per_question(self):
        """Calculate marks per question automatically"""
        if self.questions_to_show > 0:
            # Use floating point for more accurate distribution
            return self.total_marks / self.questions_to_show
        return 0
    
    def get_random_questions(self, count=None):
        """Get random questions for the exam"""
        import random
        
        if count is None:
            count = self.questions_to_show
        
        # Get all questions for this exam
        all_questions = self.questions.all()
        
        # If we don't have enough questions, return all of them
        if len(all_questions) <= count:
            questions_to_return = all_questions
            
            # Shuffle if needed
            if self.shuffle_questions:
                # Make a copy to avoid modifying the original list
                questions_to_return = list(all_questions)
                random.shuffle(questions_to_return)
                
            return questions_to_return
        else:
            # Return a random subset with the requested count
            if self.shuffle_questions:
                return random.sample(all_questions, count)
            else:
                # If not shuffling, return the first 'count' questions in order
                return all_questions[:count]
    
    def is_currently_active(self):
        """Check if exam is currently active based on scheduling settings"""
        if not self.is_active:
            return False
            
        # If time restrictions are disabled, use only the is_active flag
        if not self.use_time_restrictions:
            return self.is_active
        
        # If time restrictions are enabled, check time boundaries
        # Get current time in IST (naive datetime for comparison)
        import pytz
        utc_now = datetime.utcnow().replace(tzinfo=pytz.UTC)
        ist = pytz.timezone('Asia/Kolkata')
        ist_now = utc_now.astimezone(ist).replace(tzinfo=None)  # Remove timezone for comparison
        
        # Stored times are already in IST, compare directly
        if self.active_from:
            if ist_now < self.active_from:
                return False
        
        if self.active_until:
            if ist_now >= self.active_until:
                return False
        
        return True
    
    def update_question_marks(self):
        """Update all question marks to match calculated marks per question"""
        marks_per_q = self.marks_per_question
        for question in self.questions:
            question.marks = marks_per_q
        db.session.commit()
    
    def __repr__(self):
        return f'<Exam {self.title}>'


class Question(db.Model):
    """Question model"""
    __tablename__ = 'questions'
    
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    question_type = db.Column(db.String(20), default='single_choice')  # 'single_choice' or 'multiple_choice'
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)
    option_e = db.Column(db.String(500))  # Optional 5th option
    correct_option = db.Column(db.String(10), nullable=False)  # 'A', 'B', 'AB', 'ABC', 'ABCDE', etc.
    marks = db.Column(db.Integer, default=1)  # Keep for backward compatibility, will be auto-calculated
    explanation = db.Column(db.Text)  # Optional explanation for the answer
    question_order = db.Column(db.Integer, nullable=False, index=True)
    
    # Relationships
    answers = db.relationship('Answer', backref='question', lazy='dynamic')
    
    @property
    def calculated_marks(self):
        """Get marks calculated from exam settings"""
        return self.exam.marks_per_question
    
    def __repr__(self):
        return f'<Question {self.id}: {self.question_text[:50]}...>'


class ExamAttempt(db.Model):
    """Exam attempt model"""
    __tablename__ = 'exam_attempts'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False, index=True)
    start_time = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    end_time = db.Column(db.DateTime, index=True)
    score = db.Column(db.Integer, default=0)
    total_marks = db.Column(db.Integer, nullable=False)
    is_completed = db.Column(db.Boolean, default=False, index=True)
    is_passed = db.Column(db.Boolean, default=False)
    questions_shown = db.Column(db.Text)  # JSON string of question IDs shown to student
    
    # Relationships
    answers = db.relationship('Answer', backref='attempt', lazy='dynamic', cascade='all, delete-orphan')
    
    def calculate_score(self):
        """Calculate and update the score using auto-calculated marks"""
        total_score = 0
        marks_per_question = self.exam.marks_per_question
        
        for answer in self.answers:
            question = answer.question
            
            if question.question_type == 'multiple_choice':
                # For multiple choice, calculate partial credit
                correct_options = set(question.correct_option)
                selected_options = set(answer.selected_option or '')
                
                if selected_options == correct_options:
                    # Full credit for exact match
                    total_score += marks_per_question
                elif selected_options and selected_options.issubset(correct_options):
                    # Partial credit for subset of correct answers
                    partial_score = (len(selected_options) / len(correct_options)) * marks_per_question
                    total_score += partial_score
                # No credit for wrong answers or superset (includes wrong options)
            else:
                # Single choice - exact match only
                if answer.selected_option == question.correct_option:
                    total_score += marks_per_question
        
        self.score = round(total_score)
        # Use the exam's configured total marks, not calculated marks
        self.total_marks = self.exam.total_marks
        
        # Check if passed
        exam = Exam.query.get(self.exam_id)
        if exam:
            self.is_passed = self.score >= exam.passing_marks
        
        return self.score
    
    def set_questions_shown(self, question_ids):
        """Set the list of question IDs that were shown to the student"""
        import json
        self.questions_shown = json.dumps(question_ids)
    
    def get_questions_shown(self):
        """Get the list of question IDs that were shown to the student"""
        import json
        if self.questions_shown:
            try:
                return json.loads(self.questions_shown)
            except json.JSONDecodeError:
                return []
        return []
    
    def get_shown_questions_objects(self):
        """Get the actual Question objects that were shown to the student"""
        question_ids = self.get_questions_shown()
        if question_ids:
            return [Question.query.get(qid) for qid in question_ids if Question.query.get(qid)]
        else:
            # Fallback: return random questions based on exam settings
            return self.exam.get_random_questions()
    
    def __repr__(self):
        return f'<ExamAttempt {self.id}: User {self.user_id}, Exam {self.exam_id}>'


class Answer(db.Model):
    """Answer model for storing user responses"""
    __tablename__ = 'answers'
    
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False, index=True)
    selected_option = db.Column(db.String(10))  # Single: A, B, C, D or Multiple: AB, ABC, etc.
    answered_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def __repr__(self):
        return f'<Answer {self.id}: Q{self.question_id} = {self.selected_option}>'


class ExamActivity(db.Model):
    """Model for tracking exam activities like tab switches, window focus loss, etc."""
    __tablename__ = 'exam_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    activity_type = db.Column(db.String(50), nullable=False, index=True)  # 'tab_switch', 'window_blur', 'window_focus', 'copy_attempt', etc.
    description = db.Column(db.String(200))  # Additional details about the activity
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    ip_address = db.Column(db.String(45))  # Store IP address for security
    user_agent = db.Column(db.String(500))  # Store browser/device info
    
    # Relationships
    attempt = db.relationship('ExamAttempt', backref='activities')
    user = db.relationship('User', backref='exam_activities')
    
    def __repr__(self):
        return f'<ExamActivity {self.id}: {self.activity_type} by User {self.user_id}>'
