"""
Admin forms for managing exams and questions
"""
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import StringField, TextAreaField, IntegerField, SelectField, DateTimeLocalField, BooleanField, SubmitField, SelectMultipleField, PasswordField, DateField
from wtforms.validators import DataRequired, NumberRange, Length, Email, EqualTo, ValidationError
from wtforms.widgets import CheckboxInput, ListWidget
from datetime import datetime


class MultiCheckboxField(SelectMultipleField):
    """Custom field for multiple checkboxes"""
    widget = ListWidget(prefix_label=False)
    option_widget = CheckboxInput()


class CreateUserForm(FlaskForm):
    """Form for creating new users by admin"""
    first_name = StringField('First Name', validators=[
        DataRequired(), 
        Length(min=2, max=50)
    ], render_kw={"placeholder": "Enter first name"})
    
    last_name = StringField('Last Name', validators=[
        DataRequired(), 
        Length(min=2, max=50)
    ], render_kw={"placeholder": "Enter last name"})
    
    email = StringField('Email Address', validators=[
        DataRequired(), 
        Email(),
        Length(max=120)
    ], render_kw={"placeholder": "Enter email address"})
    
    def validate_email(self, field):
        """Check if email already exists in the database"""
        from app.models import User
        
        # Check if a user with this email already exists
        user = User.query.filter_by(email=field.data.lower()).first()
        if user:
            raise ValidationError('This email is already registered. Please use a different email address.')
    
    password = PasswordField('Password', validators=[
        DataRequired(), 
        Length(min=6, max=50)
    ], render_kw={"placeholder": "Enter password (min 6 characters)"})
    
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(),
        EqualTo('password', message='Passwords must match')
    ], render_kw={"placeholder": "Confirm password"})
    
    role = SelectField('Role', 
                      choices=[('student', 'Student'), ('admin', 'Admin')],
                      validators=[DataRequired()],
                      default='student')
    
    is_active = BooleanField('Active Status', default=True, 
                            description='User can login and take exams')
    
    joined_date = DateField('Joined Date', 
                           validators=[DataRequired()],
                           default=datetime.today,
                           description='Date when user joined the organization')
    
    submit = SubmitField('Create User')
    

class ExamForm(FlaskForm):
    """Form for creating/editing exams"""
    title = StringField('Exam Title', validators=[
        DataRequired(), 
        Length(min=5, max=200)
    ])
    description = TextAreaField('Description', validators=[Length(max=1000)])
    duration_minutes = IntegerField('Duration (minutes)', validators=[
        DataRequired(), 
        NumberRange(min=1, max=480)
    ])
    total_marks = IntegerField('Total Marks', validators=[
        DataRequired(), 
        NumberRange(min=1, max=1000)
    ], default=100)
    passing_marks = IntegerField('Passing Marks', validators=[
        DataRequired(), 
        NumberRange(min=1, max=1000)
    ])
    questions_to_show = IntegerField('Number of Questions to Show', validators=[
        DataRequired(), 
        NumberRange(min=1, max=500)
    ], default=10)
    shuffle_questions = BooleanField('Shuffle Questions for Each Student', default=True)
    use_time_restrictions = BooleanField('Enable Time-based Scheduling', default=False)
    active_from = StringField('Active From (IST)', 
                               description='Leave empty for no start time restriction')
    active_until = StringField('Active Until (IST)',
                               description='Leave empty for no end time restriction')
    is_active = BooleanField('Active')
    submit = SubmitField('Save Exam')


class QuestionForm(FlaskForm):
    """Form for creating/editing questions"""
    question_text = TextAreaField('Question', validators=[
        DataRequired(), 
        Length(min=10, max=2000)
    ])
    question_type = SelectField('Question Type', 
                               choices=[('single_choice', 'Single Choice'), ('multiple_choice', 'Multiple Choice')],
                               validators=[DataRequired()],
                               default='single_choice')
    option_a = StringField('Option A', validators=[
        DataRequired(), 
        Length(min=1, max=500)
    ])
    option_b = StringField('Option B', validators=[
        DataRequired(), 
        Length(min=1, max=500)
    ])
    option_c = StringField('Option C', validators=[
        DataRequired(), 
        Length(min=1, max=500)
    ])
    option_d = StringField('Option D', validators=[
        DataRequired(),
        Length(min=1, max=500)
    ])
    option_e = StringField('Option E (Optional)', validators=[Length(max=500)])
    # For single choice
    correct_option_single = SelectField('Correct Answer (Single Choice)', 
                                       choices=[('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D'), ('E', 'E')])
    # For multiple choice
    correct_option_multiple = MultiCheckboxField('Correct Answers (Multiple Choice)',
                                                choices=[('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D'), ('E', 'E')])
    explanation = TextAreaField('Explanation', validators=[Length(max=1000)])
    submit = SubmitField('Save Question')
    
    def validate(self, extra_validators=None):
        """Custom validation for question form"""
        if not super().validate(extra_validators):
            return False
        
        # Validate that if Option E is selected as correct answer, it must have content
        if self.question_type.data == 'single_choice':
            if not self.correct_option_single.data:
                self.correct_option_single.errors.append('Please select a correct answer for single choice question.')
                return False
            elif self.correct_option_single.data == 'E' and not self.option_e.data:
                self.option_e.errors.append('Option E cannot be empty if selected as correct answer.')
                return False
        elif self.question_type.data == 'multiple_choice':
            if not self.correct_option_multiple.data:
                self.correct_option_multiple.errors.append('Please select at least one correct answer for multiple choice question.')
                return False
            elif 'E' in self.correct_option_multiple.data and not self.option_e.data:
                self.option_e.errors.append('Option E cannot be empty if selected as correct answer.')
                return False
        
        return True


class UserForm(FlaskForm):
    """Form for managing users"""
    email = StringField('Email', validators=[DataRequired()])
    first_name = StringField('First Name', validators=[
        DataRequired(), 
        Length(min=2, max=50)
    ])
    last_name = StringField('Last Name', validators=[
        DataRequired(), 
        Length(min=2, max=50)
    ])
    role = SelectField('Role', 
                      choices=[('student', 'Student'), ('admin', 'Admin')],
                      validators=[DataRequired()])
    is_active = BooleanField('Active', default=True)
    submit = SubmitField('Save User')


class ExcelUploadForm(FlaskForm):
    """Form for uploading questions from Excel file"""
    excel_file = FileField('Excel File', validators=[
        FileRequired(message='Please select an Excel file'),
        FileAllowed(['xlsx', 'xls'], message='Only Excel files (.xlsx, .xls) are allowed!')
    ])
    submit = SubmitField('Upload Questions')


class SearchPromoteUserForm(FlaskForm):
    """Form for searching user by email and promoting to admin"""
    email = StringField('User Email', validators=[
        DataRequired(), 
        Email(),
        Length(max=120)
    ], render_kw={"placeholder": "Enter user email to search"})
    
    submit = SubmitField('Search & Promote to Admin')
