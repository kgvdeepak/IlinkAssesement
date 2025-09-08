"""
Excel processing utilities for question import
"""
import pandas as pd
from typing import List, Dict, Any
import os
from werkzeug.utils import secure_filename


class ExcelQuestionProcessor:
    """Process Excel files containing question data"""
    
    REQUIRED_COLUMNS = [
        'Question', 'Option 1', 'Option 2', 'Option 3', 'Option 4', 
        'Single/Multi', 'Answer'
    ]
    
    OPTIONAL_COLUMNS = ['Explanation', 'Option 5']  # Option 5 (E) is optional
    
    def __init__(self, upload_folder: str):
        self.upload_folder = upload_folder
        if not os.path.exists(upload_folder):
            os.makedirs(upload_folder)
    
    def save_file(self, file) -> str:
        """Save uploaded file and return the path"""
        filename = secure_filename(file.filename)
        if filename == '':
            raise ValueError("No file selected")
        
        file_path = os.path.join(self.upload_folder, filename)
        file.save(file_path)
        return file_path
    
    def validate_excel_structure(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Validate Excel file structure and return validation results"""
        errors = []
        warnings = []
        
        # Check for required columns
        missing_columns = [col for col in self.REQUIRED_COLUMNS if col not in df.columns]
        if missing_columns:
            errors.append(f"Missing required columns: {', '.join(missing_columns)}")
        
        # Check for empty DataFrame
        if df.empty:
            errors.append("Excel file is empty")
            return {'valid': False, 'errors': errors, 'warnings': warnings}
        
        # Check for empty required fields
        for col in self.REQUIRED_COLUMNS:
            if col in df.columns:
                empty_rows = df[df[col].isna() | (df[col] == '')].index.tolist()
                if empty_rows:
                    warnings.append(f"Empty values in '{col}' at rows: {[r+2 for r in empty_rows]}")
        
        # Validate answer format
        if 'Answer' in df.columns and 'Single/Multi' in df.columns:
            for idx, row in df.iterrows():
                try:
                    answer = str(row['Answer']).strip()
                    q_type = str(row['Single/Multi']).lower().strip()
                    
                    if q_type not in ['single', 'multiple']:
                        errors.append(f"Row {idx+2}: Question type must be 'single' or 'multiple', got: {q_type}")
                        continue
                    
                    # Try to normalize the answer to check if it's valid
                    self._normalize_answer_format(answer, q_type)
                    
                except ValueError as e:
                    errors.append(f"Row {idx+2}: {str(e)}")
                except Exception as e:
                    errors.append(f"Row {idx+2}: Error validating answer format: {str(e)}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'total_questions': len(df)
        }
    
    def process_excel_file(self, file_path: str) -> Dict[str, Any]:
        """Process Excel file and return question data"""
        try:
            # Read Excel file
            df = pd.read_excel(file_path)
            
            # Clean column names (remove extra spaces)
            df.columns = df.columns.str.strip()
            
            # Validate structure
            validation = self.validate_excel_structure(df)
            if not validation['valid']:
                return validation
            
            # Process questions
            questions = []
            for idx, row in df.iterrows():
                try:
                    question_data = self._process_question_row(row, idx + 2)
                    questions.append(question_data)
                except Exception as e:
                    validation['errors'].append(f"Row {idx+2}: {str(e)}")
            
            # Update validation results
            validation['questions'] = questions
            validation['valid'] = len(validation['errors']) == 0
            
            return validation
            
        except Exception as e:
            return {
                'valid': False,
                'errors': [f"Error reading Excel file: {str(e)}"],
                'warnings': [],
                'questions': []
            }
        finally:
            # Clean up uploaded file
            if os.path.exists(file_path):
                os.remove(file_path)
    
    def _normalize_answer_format(self, answer: str, question_type: str) -> str:
        """Normalize answer format to be consistent"""
        if not answer or answer == 'nan':
            return ''
          # Remove spaces and convert to uppercase
        answer = str(answer).upper().replace(' ', '')
        
        if question_type == 'single':
            # For single choice, ensure it's a single valid letter
            answer = answer.strip()
            if len(answer) == 1 and answer in 'ABCDE':
                return answer
            else:
                raise ValueError(f"Single choice answer must be A, B, C, D, or E, got: {answer}")
        
        elif question_type == 'multiple':
            # For multiple choice, handle various formats
            # Remove commas, semicolons, spaces, and other separators
            import re
            answer = re.sub(r'[^ABCDE]', '', answer)
            
            # Remove duplicates and sort
            unique_letters = sorted(set(answer))
            
            # Validate that all letters are valid options
            for letter in unique_letters:
                if letter not in 'ABCDE':
                    raise ValueError(f"Invalid option '{letter}' in answer. Only A, B, C, D, E are allowed.")
            
            if not unique_letters:
                raise ValueError("Multiple choice answer cannot be empty")
            
            return ''.join(unique_letters)
        
        return answer
    
    def _process_question_row(self, row: pd.Series, row_num: int) -> Dict[str, Any]:
        """Process a single question row"""
        question_text = str(row['Question']).strip()
        if not question_text or question_text == 'nan':
            raise ValueError(f"Question text is empty")
        
        # Process options
        option_a = str(row['Option 1']).strip()
        option_b = str(row['Option 2']).strip()
        option_c = str(row['Option 3']).strip()
        option_d = str(row['Option 4']).strip()
        
        # Option E is optional
        option_e = None
        if 'Option 5' in row and pd.notna(row['Option 5']):
            option_e_str = str(row['Option 5']).strip()
            if option_e_str and option_e_str != 'nan':
                option_e = option_e_str
        
        if not all([option_a, option_b, option_c, option_d]):
            raise ValueError("First four options (A, B, C, D) must be provided")
        
        # Process question type and answer
        q_type = str(row['Single/Multi']).lower().strip()
        raw_answer = str(row['Answer']).strip()
        
        question_type = 'single_choice' if q_type == 'single' else 'multiple_choice'
        
        # Normalize the answer format
        try:
            normalized_answer = self._normalize_answer_format(raw_answer, q_type)
        except ValueError as e:
            raise ValueError(f"Invalid answer format: {str(e)}")
        
        # Process explanation (optional)
        explanation = ""
        if 'Explanation' in row and pd.notna(row['Explanation']):
            explanation = str(row['Explanation']).strip()
        
        return {
            'question_text': question_text,
            'question_type': question_type,
            'option_a': option_a,
            'option_b': option_b,
            'option_c': option_c,
            'option_d': option_d,
            'option_e': option_e,
            'correct_option': normalized_answer,
            'explanation': explanation        }
    
    def create_sample_excel(self, output_path: str):
        """Create a sample Excel file with correct format"""
        sample_data = {
            'Question': [
                'What is the capital of France?',
                'Which of the following are programming languages? (Select all that apply)',
                'What is 2 + 2?',
                'Which of these are web technologies? (Multiple correct)',
                'Who invented Python programming language?'
            ],
            'Option 1': ['Paris', 'Python', '3', 'HTML', 'Guido van Rossum'],
            'Option 2': ['London', 'HTML', '4', 'CSS', 'James Gosling'],
            'Option 3': ['Berlin', 'JavaScript', '5', 'MySQL', 'Brendan Eich'],
            'Option 4': ['Madrid', 'CSS', '6', 'Apache', 'Dennis Ritchie'],
            'Option 5': ['Rome', 'C++', '7', 'React', 'Linus Torvalds'],  # Optional 5th option
            'Single/Multi': ['single', 'multiple', 'single', 'multiple', 'single'],
            'Answer': ['A', 'A,C,E', 'B', 'a, b', 'A'],  # Show various formats including E
            'Explanation': [
                'Paris is the capital city of France.',
                'Python, JavaScript, and C++ are programming languages. HTML and CSS are markup/styling languages.',
                'Basic arithmetic: 2 + 2 = 4',
                'HTML and CSS are web technologies for structure and styling.',
                'Guido van Rossum created Python in the late 1980s.'
            ]
        }
        
        df = pd.DataFrame(sample_data)
        df.to_excel(output_path, index=False)
        return output_path
