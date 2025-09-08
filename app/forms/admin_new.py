"""
Admin forms for managing exams and questions
"""
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, IntegerField, SelectField, DateTimeField, BooleanField, SubmitField
from wtforms.validators import DataRequired, NumberRange, Length
from datetime import datetime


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
    ])
    passing_marks = IntegerField('Passing Marks', validators=[
        DataRequired(), 
        NumberRange(min=1, max=1000)
    ])
    start_time = DateTimeField('Start Time', 
                              default=datetime.now,
                              format='%Y-%m-%d %H:%M:%S')
    end_time = DateTimeField('End Time', 
                            format='%Y-%m-%d %H:%M:%S')
    is_active = BooleanField('Active', default=True)
    submit = SubmitField('Save Exam')


class QuestionForm(FlaskForm):
    """Form for creating/editing questions"""
    question_text = TextAreaField('Question', validators=[
        DataRequired(), 
        Length(min=10, max=2000)
    ])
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
    correct_option = SelectField('Correct Answer', 
                                choices=[('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')],
                                validators=[DataRequired()])
    marks = IntegerField('Marks', validators=[
        DataRequired(), 
        NumberRange(min=1, max=10)
    ], default=1)
    explanation = TextAreaField('Explanation', validators=[Length(max=1000)])
    submit = SubmitField('Save Question')


class UserForm(FlaskForm):
    """Form for managing users"""
    username = StringField('Username', validators=[
        DataRequired(), 
        Length(min=4, max=20)
    ])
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
