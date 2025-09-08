import os
import traceback
import platform
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
import pytz
from io import BytesIO

class CertificateGenerator:
    """Generate personalized certificates for exam results"""

    def __init__(self, template_path=None):
        """Initialize with certificate template path"""
        if template_path is None:
            # Default template path
            template_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), 
                'image', 
                'Certificate Template.jpg'
            )
        self.template_path = template_path
        self.is_windows = platform.system() == 'Windows'

    def _get_font_paths(self):
        """Get font paths based on the operating system"""
        if self.is_windows:
            # Windows font paths
            return {
                'script_fonts': [
                    "C:/Windows/Fonts/MTCORSVA.TTF",
                    "C:/Windows/Fonts/BRUSHSCI.TTF",
                    "C:/Windows/Fonts/SCRIPTBL.TTF",
                    "C:/Windows/Fonts/VLADIMIR.TTF",
                    "C:/Windows/Fonts/VIVALDII.TTF",
                    "C:/Windows/Fonts/KUNSTLER.TTF",
                    "C:/Windows/Fonts/FRSCRIPT.TTF",
                    "C:/Windows/Fonts/MISTRAL.TTF",
                ],
                'regular_fonts': [
                    "C:/Windows/Fonts/calibri.ttf",
                    "C:/Windows/Fonts/arial.ttf",
                ],
                'bold_fonts': [
                    "C:/Windows/Fonts/calibrib.ttf",
                    "C:/Windows/Fonts/arialbd.ttf",
                ]
            }
        else:
            # Linux font paths (Docker container) - using only system fonts
            return {
                'script_fonts': [
                    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
                ],
                'regular_fonts': [
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                ],
                'bold_fonts': [
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                ]
            }

    def _load_font_with_fallback(self, font_list, size):
        """Load font with fallback options"""
        for font_path in font_list:
            try:
                if os.path.exists(font_path):
                    return ImageFont.truetype(font_path, size)
            except (OSError, IOError) as e:
                print(f"Failed to load font {font_path}: {e}")
                continue
        
        # Final fallback to default font with proper size
        try:
            return ImageFont.load_default()
        except:
            # Create a basic default font if all else fails
            return ImageFont.load_default()

    def generate_certificate(self, full_name, exam_name, submit_time=None):
        """
        Generate a personalized certificate matching the reference template image exactly
        """
        try:
            if not os.path.exists(self.template_path):
                raise FileNotFoundError(f"Certificate template not found: {self.template_path}")

            certificate = Image.open(self.template_path)
            draw = ImageDraw.Draw(certificate)

            # Always use current IST date
            ist_time = datetime.now(pytz.timezone('Asia/Kolkata'))
            formatted_date = ist_time.strftime('%d-%m-%Y')

            # Get font paths for current OS
            font_paths = self._get_font_paths()

            # Load fonts with proper fallbacks and consistent sizing
            name_font_size = 105
            desc_font_size = 36
            date_font_size = 24

            # For container environments, we may need to scale fonts differently
            if not self.is_windows:
                # Adjust font sizes for better rendering in container
                name_font_size = int(name_font_size * 1.2)  # Scale up for better visibility
                desc_font_size = int(desc_font_size * 1.1)
                date_font_size = int(date_font_size * 1.1)

            # Load fonts
            name_font = self._load_font_with_fallback(font_paths['script_fonts'], name_font_size)
            desc_font = self._load_font_with_fallback(font_paths['regular_fonts'], desc_font_size)
            desc_font_bold = self._load_font_with_fallback(font_paths['bold_fonts'], desc_font_size)
            date_font = self._load_font_with_fallback(font_paths['regular_fonts'], date_font_size)

            # Colors (consistent across environments)
            name_color = (193, 35, 35)  # Deep red
            text_color = (45, 45, 45)   # Dark gray
            date_color = (45, 45, 45)

            # Position settings for name and description
            name_position_y = int(certificate.height * 0.48)
            template_name_left_x = int(certificate.width * 0.115)
            description_position_y = int(certificate.height * 0.57)
            safe_left_margin = int(certificate.width * 0.10)
            safe_right_margin = int(certificate.width * 0.72)
            safe_content_width = safe_right_margin - safe_left_margin

            # Name positioning logic with improved font measurement
            bbox = draw.textbbox((0, 0), full_name, font=name_font)
            name_width = bbox[2] - bbox[0]
            name_height = bbox[3] - bbox[1]
            
            # Ensure minimum height for consistent positioning
            min_name_height = 80
            if name_height < min_name_height:
                name_height = min_name_height

            width_threshold = safe_content_width * 0.60
            if name_width > width_threshold or len(full_name) > 10:
                available_space = safe_content_width - name_width
                offset_ratio = 0.20
                name_x = template_name_left_x + (available_space * offset_ratio)
                if name_x + name_width > safe_right_margin:
                    name_x = safe_right_margin - name_width - 10
                if name_x < safe_left_margin:
                    name_x = safe_left_margin
            else:
                available_space = safe_content_width - name_width
                offset_ratio = 0.25
                name_x = template_name_left_x + (available_space * offset_ratio)
                if name_x + name_width > safe_right_margin:
                    name_x = safe_right_margin - name_width - 10
                if name_x < safe_left_margin:
                    name_x = safe_left_margin
            name_y = name_position_y - (name_height // 2)
            draw.text((name_x, name_y), full_name, font=name_font, fill=name_color)

            # Description text
            description_text = (
                f"Successfully achieved the {exam_name} certification, demonstrating mastery of its core principles and best practices, and reflecting a sustained commitment to professional growth and excellence that benefits the organization"
               
            )
            max_desc_width_first = int(certificate.width * 0.50)
            max_desc_width_rest = int(certificate.width * 0.55)
            line_height = 70
            start_y = description_position_y

            self._draw_description_with_bold_exam(
                draw,
                description_text,
                exam_name,
                desc_font,
                desc_font_bold,
                text_color,
                int(certificate.width * 0.09),
                start_y,
                line_height,
                max_desc_width_first,
                max_desc_width_rest,
                certificate.width
            )

            # ---- DATE POSITIONING (CROSS-PLATFORM COMPATIBLE) ----
            date_label_text = "Date"
            date_label_font = desc_font_bold

            # Base coordinates (measured from template)
            base_date_label_x = 185
            base_date_label_y = 1260

            # Adjust positioning for different environments if needed
            date_label_x = base_date_label_x
            date_label_y = base_date_label_y
            
            # Get accurate text measurements
            date_label_bbox = draw.textbbox((0, 0), date_label_text, font=date_label_font)
            date_label_width = date_label_bbox[2] - date_label_bbox[0]
            date_text_bbox = draw.textbbox((0, 0), formatted_date, font=date_font)
            date_text_width = date_text_bbox[2] - date_text_bbox[0]

            # Center the date text above the "Date" label
            center_x = date_label_x + (date_label_width // 2)
            date_text_x = center_x - (date_text_width // 2)
            date_text_y = date_label_y - 18   # 18px above "Date" baseline

            # Draw the date text
            draw.text((date_text_x, date_text_y), formatted_date, font=date_font, fill=date_color)

            # Save with high quality and consistent format
            img_byte_arr = BytesIO()
            certificate.save(img_byte_arr, format='JPEG', quality=95, dpi=(300, 300))
            img_byte_arr.seek(0)
            
            print(f"Certificate generated successfully for {full_name} - OS: {platform.system()}")
            return img_byte_arr

        except Exception as e:
            print(f"Error generating certificate: {str(e)}")
            print(f"Operating System: {platform.system()}")
            print(f"Template path: {self.template_path}")
            print(f"Template exists: {os.path.exists(self.template_path)}")
            traceback.print_exc()
            raise

    def _draw_description_with_bold_exam(
        self, draw, description_text, exam_name, regular_font, bold_font, text_color,
        start_x, start_y, line_height, max_desc_width_first, max_desc_width_rest, cert_width
    ):
        """
        Draw description text with bold exam names.
        All lines use the same left margin for alignment.
        """
        # First, wrap just the first line with a narrower max width (to force "demonstrating" to next line)
        words = description_text.split()
        first_line = ""
        rest_text = ""
        for i in range(1, len(words)+1):
            test_line = ' '.join(words[:i])
            bbox = draw.textbbox((0, 0), test_line, font=regular_font)
            if bbox[2] - bbox[0] > max_desc_width_first:
                first_line = ' '.join(words[:i-1])
                rest_text = ' '.join(words[i-1:])
                break
        else:
            first_line = description_text
            rest_text = ""
        lines = [first_line] if first_line else []
        if rest_text:
            lines += self._wrap_text(rest_text, regular_font, max_desc_width_rest, draw)

        # All lines use the same margin now
        for i, line in enumerate(lines):
            line_y = start_y + (i * line_height)
            current_x = start_x
            
            # Split the line by exam_name for bold rendering
            parts = line.split(exam_name)
            for j, part in enumerate(parts):
                if part:
                    draw.text((current_x, line_y), part, font=regular_font, fill=text_color)
                    bbox = draw.textbbox((0, 0), part, font=regular_font)
                    current_x += bbox[2] - bbox[0]
                # If this is not the last part, there's an exam_name after it
                if j < len(parts) - 1:
                    draw.text((current_x, line_y), exam_name, font=bold_font, fill=text_color)
                    bbox = draw.textbbox((0, 0), exam_name, font=bold_font)
                    current_x += bbox[2] - bbox[0]

    def _wrap_text(self, text, font, max_width, draw):
        """
        Wrap text to fit within specified width
        """
        words = text.split()
        lines = []
        current_line = []

        for word in words:
            test_line = ' '.join(current_line + [word])
            bbox = draw.textbbox((0, 0), test_line, font=font)
            test_width = bbox[2] - bbox[0]
            if test_width <= max_width:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
        if current_line:
            lines.append(' '.join(current_line))
        return lines

def generate_certificate_for_attempt(attempt):
    """
    Convenience function to generate certificate for an exam attempt
    """
    full_name = f"{attempt.user.first_name} {attempt.user.last_name}"
    exam_name = attempt.exam.title
    generator = CertificateGenerator()
    return generator.generate_certificate(full_name, exam_name)
