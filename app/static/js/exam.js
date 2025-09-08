// Exam Portal JavaScript - Security & Monitoring

// Global variables for activity tracking
let currentAttemptId = null;
let isExamActive = false;
let activityCounts = {
    tab_switch: 0,
    window_blur: 0,
    copy_attempt: 0,
    right_click: 0,
    keyboard_shortcut: 0
};

let examStartTime = null;
let timerInterval = null;
let isExamMode = false;

// Initialize activity tracking when exam starts
function initializeActivityTracking(attemptId) {
    currentAttemptId = attemptId;
    isExamActive = true;
    isExamMode = true;
    
    console.log('Activity tracking initialized for attempt:', attemptId);
    
    // Reset activity counts
    for (let key in activityCounts) {
        activityCounts[key] = 0;
    }
}

// Function to log activity to the server
function logActivity(activityType, description = '') {
    if (!currentAttemptId || !isExamActive) {
        return;
    }
    
    // Increment local counter
    if (activityCounts[activityType] !== undefined) {
        activityCounts[activityType]++;
    }
    
    const activityData = {
        attempt_id: currentAttemptId,
        activity_type: activityType,
        description: description
    };
    
    // Get CSRF token
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
    
    fetch('/exam/log-activity', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
        },
        body: JSON.stringify(activityData)
    })
    .then(response => response.json())
    .then(data => {
        if (data.status === 'success') {
            console.log(`Activity logged: ${activityType} - ${description}`);
            updateActivityDisplay();
        } else {
            console.error('Failed to log activity:', data.error);
        }
    })
    .catch(error => {
        console.error('Error logging activity:', error);
    });
}

// Update activity display (for development/debugging)
function updateActivityDisplay() {
    const total = Object.values(activityCounts).reduce((sum, count) => sum + count, 0);
    console.log('Activity Summary:', activityCounts, 'Total:', total);
}

// Security Functions
function preventRightClick(e) {
    e.preventDefault();
    logActivity('right_click', 'User attempted right-click');
    return false;
}

function preventShortcuts(e) {
    let shortcutDetected = false;
    let shortcutDescription = '';
    
    // Prevent common shortcuts
    if (e.ctrlKey && (e.key === 'c' || e.key === 'v' || e.key === 'a' || e.key === 's' || e.key === 'p')) {
        shortcutDetected = true;
        shortcutDescription = `Ctrl+${e.key.toUpperCase()}`;
    }
    
    // Prevent F12, F11, Alt+Tab, etc.
    if (e.key === 'F12' || e.key === 'F11' || (e.altKey && e.key === 'Tab')) {
        shortcutDetected = true;
        shortcutDescription = e.altKey ? 'Alt+Tab' : e.key;
    }
    
    // Prevent Ctrl+Shift+I (Developer Tools)
    if (e.ctrlKey && e.shiftKey && e.key === 'I') {
        shortcutDetected = true;
        shortcutDescription = 'Ctrl+Shift+I (Developer Tools)';
    }
    
    if (shortcutDetected) {
        e.preventDefault();
        logActivity('keyboard_shortcut', shortcutDescription);
        return false;
    }
}

function preventTextSelection() {
    document.addEventListener('selectstart', function(e) {
        if (!e.target.matches('input, textarea')) {
            e.preventDefault();
            logActivity('copy_attempt', 'Text selection attempt');
        }
    });
}

// Modern Activity Monitoring
let isNavigating = false; 
let isInternalNavigation = false;
let formSubmitting = false;

function handleWindowBlur() {
    console.log('Window blur event');
    
    // Don't log blur events if we're doing internal navigation
    if (isInternalNavigation || isNavigating || formSubmitting) {
        console.log('Blur ignored due to navigation');
        return;
    }

    logActivity('window_blur', 'Exam window lost focus');
    console.log('Window blur activity logged');
}

function handleWindowFocus() {
    console.log('Window focus event');
    
    // Don't log focus events during navigation
    if (isInternalNavigation || isNavigating || formSubmitting) {
        console.log('Focus ignored due to navigation');
        return;
    }
    
    logActivity('window_focus', 'Exam window gained focus');
    hideSecurityWarning();
    console.log('Window focus activity logged');
}

function handleVisibilityChange() {
    console.log('Visibility change:', document.hidden ? 'hidden' : 'visible');
    console.log('Navigation flags:', { isNavigating, isInternalNavigation, formSubmitting });
    
    if (document.hidden) {
        // Only ignore if we're doing internal navigation
        if (isInternalNavigation || isNavigating || formSubmitting) {
            console.log('Tab hidden ignored due to navigation');
            return;
        }
        
        // Real tab switch detected
        console.log('Tab switch detected - logging activity');
        logActivity('tab_switch', 'User switched to another tab or minimized window');
        
        // Show warning after delay to ensure tab is still hidden
        setTimeout(() => {
            if (document.hidden && !isInternalNavigation && !isNavigating && !formSubmitting) {
                showSecurityWarning('Warning: You have switched away from the exam. This activity has been logged.');
            }
        }, 200);
    } else {
        // Tab became visible again
        if (!isInternalNavigation && !isNavigating && !formSubmitting) {
            console.log('Tab visible again - logging activity');
            logActivity('tab_focus', 'User returned to exam tab');
            hideSecurityWarning();
        }
    }
}

// Security Warning Display
function showSecurityWarning(message) {
    // Remove existing warning
    const existingWarning = document.getElementById('securityWarning');
    if (existingWarning) {
        existingWarning.remove();
    }
    
    // Create warning overlay
    const warning = document.createElement('div');
    warning.id = 'securityWarning';
    warning.className = 'exam-alert alert alert-warning alert-dismissible fade show';
    warning.innerHTML = `
        <strong>Security Alert!</strong> ${message}
        <button type="button" class="btn-close" onclick="hideSecurityWarning()"></button>
    `;
    
    document.body.appendChild(warning);
    
    // Auto-hide after 5 seconds
    setTimeout(hideSecurityWarning, 5000);
}

function hideSecurityWarning() {
    const warning = document.getElementById('securityWarning');
    if (warning) {
        warning.remove();
    }
}

// Timer Functions
function startTimer() {
    examStartTime = new Date();
    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

function updateTimer() {
    if (!examStartTime) return;
    
    const now = new Date();
    const elapsed = Math.floor((now - examStartTime) / 1000);
    
    const hours = Math.floor(elapsed / 3600);
    const minutes = Math.floor((elapsed % 3600) / 60);
    const seconds = elapsed % 60;
    
    const timeString = `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
    
    const timerElement = document.getElementById('examTimer');
    if (timerElement) {
        timerElement.textContent = `Time: ${timeString}`;
    }
}

function stopTimer() {
    if (timerInterval) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
}

// Initialize Exam Security
function initializeExamMonitoring() {
    isExamMode = true;
    
    // Setup form navigation tracking
    setupFormNavigation();
    
    // Disable right-click
    document.addEventListener('contextmenu', preventRightClick);
    
    // Disable keyboard shortcuts
    document.addEventListener('keydown', preventShortcuts);
    
    // Prevent text selection
    preventTextSelection();
    
    // Window focus/blur monitoring
    window.addEventListener('blur', handleWindowBlur);
    window.addEventListener('focus', handleWindowFocus);
    
    // Page visibility monitoring
    document.addEventListener('visibilitychange', handleVisibilityChange);
    
    // Prevent back button
    window.history.pushState(null, null, window.location.pathname);
    window.addEventListener('popstate', function(event) {
        window.history.pushState(null, null, window.location.pathname);
        showSecurityWarning('Navigation attempt detected. Please use the provided navigation buttons.');
    });
      // Only log exam_start for the first question (question 1)
    // Check if we're on question 1 to avoid logging exam_start on every page
    const questionText = document.querySelector('.text-muted');
    if (questionText && questionText.textContent.includes('Question 1 of')) {
        logActivity('exam_start');
    }
    
    console.log('Exam monitoring initialized');
}

// Auto-save functionality
function setupAutoSave() {
    const inputs = document.querySelectorAll('input[type="radio"], input[type="checkbox"]');
    inputs.forEach(input => {
        input.addEventListener('change', function() {
            saveAnswer();
        });
    });
}

function saveAnswer() {
    const form = document.querySelector('form');
    if (!form) return;
    
    const formData = new FormData(form);
    let answer = '';
    
    // Handle both single and multiple choice
    const questionType = form.getAttribute('data-question-type') || 'single';
    
    if (questionType === 'single') {
        answer = formData.get('answer') || '';
    } else {
        // For multiple choice, get all selected values
        const selected = document.querySelectorAll('input[name="answer"]:checked');
        answer = Array.from(selected).map(cb => cb.value).join(', ');
    }
    
    // Use asynchronous request for better performance
    fetch('/save_answer', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ answer: answer })
    }).catch(err => console.log('Auto-save failed:', err));
}

// Loading spinner
function showLoadingSpinner() {
    const spinner = document.createElement('div');
    spinner.id = 'loadingSpinner';
    spinner.className = 'spinner-overlay';
    spinner.innerHTML = `
        <div class="spinner-border text-primary" role="status">
            <span class="visually-hidden">Loading...</span>
        </div>
    `;
    document.body.appendChild(spinner);
}

function hideLoadingSpinner() {
    const spinner = document.getElementById('loadingSpinner');
    if (spinner) {
        spinner.remove();
    }
}

// Form validation
function validateForm() {
    const name = document.getElementById('name');
    const email = document.getElementById('email');
    
    if (name && name.value.trim().length < 2) {
        alert('Please enter a valid name (at least 2 characters)');
        name.focus();
        return false;
    }
    
    if (email && !isValidEmail(email.value)) {
        alert('Please enter a valid email address');
        email.focus();
        return false;
    }
    
    return true;
}

function isValidEmail(email) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
}

// Countdown timer (optional feature)
function startCountdownTimer(durationMinutes) {
    const endTime = new Date(Date.now() + durationMinutes * 60000);
    
    const countdownInterval = setInterval(function() {
        const now = new Date();
        const timeLeft = endTime - now;
        
        if (timeLeft <= 0) {
            clearInterval(countdownInterval);
            alert('Time is up! The exam will be submitted automatically.');
            document.querySelector('form[action*="submit"]')?.submit();
            return;
        }
        
        const minutes = Math.floor(timeLeft / 60000);
        const seconds = Math.floor((timeLeft % 60000) / 1000);
        
        const countdownElement = document.getElementById('countdown');
        if (countdownElement) {
            countdownElement.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
        }
    }, 1000);
}

// Keyboard navigation
function setupKeyboardNavigation() {
    document.addEventListener('keydown', function(e) {
        if (e.ctrlKey || e.altKey || e.metaKey) return;
        
        switch(e.key) {
            case 'ArrowLeft':
                const backBtn = document.querySelector('button[name="direction"][value="back"]');
                if (backBtn && !backBtn.disabled) {
                    e.preventDefault();
                    backBtn.click();
                }
                break;
                
            case 'ArrowRight':
                const nextBtn = document.querySelector('button[name="direction"][value="next"]');
                if (nextBtn && !nextBtn.disabled) {
                    e.preventDefault();
                    nextBtn.click();
                }
                break;
                
            case '1':
            case '2':
            case '3':
            case '4':
                const choiceIndex = parseInt(e.key) - 1;
                const choices = document.querySelectorAll('input[name="answer"]');
                if (choices[choiceIndex]) {
                    e.preventDefault();
                    choices[choiceIndex].checked = true;
                    choices[choiceIndex].dispatchEvent(new Event('change'));
                }
                break;
        }
    });
}

// Progress tracking
function updateProgress() {
    const progressBars = document.querySelectorAll('.progress-bar');
    progressBars.forEach(bar => {
        const width = bar.style.width;
        bar.style.transition = 'width 0.5s ease';
        setTimeout(() => {
            bar.classList.add('fade-in');
        }, 100);
    });
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    // Initialize form validation
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (form.id === 'loginForm' && !validateForm()) {
                e.preventDefault();
            }
        });
    });
    
    // Setup auto-save for question pages
    if (document.querySelector('.question-card')) {
        setupAutoSave();
        setupKeyboardNavigation();
    }
    
    // Update progress animations
    updateProgress();
    
    // Initialize tooltips and popovers if Bootstrap is available
    if (typeof bootstrap !== 'undefined') {
        const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
        tooltipTriggerList.map(function (tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    }
    
    // Disable text selection and copy functionality
    if (document.querySelector('.exam-content, .result-content')) {
        // Disable right-click context menu
        document.addEventListener('contextmenu', function(e) {
            e.preventDefault();
            return false;
        });

        // Disable text selection
        document.addEventListener('selectstart', function(e) {
            if (!e.target.matches('input[type="radio"], input[type="checkbox"], textarea, select')) {
                e.preventDefault();
                return false;
            }
        });

        // Disable drag
        document.addEventListener('dragstart', function(e) {
            e.preventDefault();
            return false;
        });

        // Disable keyboard shortcuts for copying
        document.addEventListener('keydown', function(e) {
            // Prevent Ctrl+A (Select All)
            if (e.ctrlKey && e.key === 'a') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+C (Copy)
            if (e.ctrlKey && e.key === 'c') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+X (Cut)
            if (e.ctrlKey && e.key === 'x') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+V (Paste)
            if (e.ctrlKey && e.key === 'v') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+S (Save)
            if (e.ctrlKey && e.key === 's') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+P (Print)
            if (e.ctrlKey && e.key === 'p') {
                e.preventDefault();
                return false;
            }
            
            // Prevent F12 (Developer Tools)
            if (e.key === 'F12') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+Shift+I (Developer Tools)
            if (e.ctrlKey && e.shiftKey && e.key === 'I') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+Shift+J (Console)
            if (e.ctrlKey && e.shiftKey && e.key === 'J') {
                e.preventDefault();
                return false;
            }
            
            // Prevent Ctrl+U (View Source)
            if (e.ctrlKey && e.key === 'u') {
                e.preventDefault();
                return false;
            }
        });

        // Additional protection against text selection
        document.onselectstart = function() {
            return false;
        };
        
        document.onmousedown = function() {
            return false;
        };
          // Allow mouse events only on form elements
        document.addEventListener('mousedown', function(e) {
            if (!e.target.matches('input[type="radio"], input[type="checkbox"], button, .btn')) {
                e.preventDefault();
                return false;
            }
        });
    }
    
    // Initialize activity tracking for exam pages
    const examContent = document.querySelector('.exam-content, .result-content');
    if (examContent) {
        const attemptIdElement = document.getElementById('attempt-id');
        if (attemptIdElement) {
            initializeActivityTracking(attemptIdElement.value);
        }
        
        // Set up event listeners for activity tracking
        document.addEventListener('visibilitychange', handleVisibilityChange);
        window.addEventListener('blur', handleWindowBlur);
        window.addEventListener('focus', handleWindowFocus);
        
        // Set up security event handlers
        document.addEventListener('contextmenu', preventRightClick);
        document.addEventListener('keydown', preventShortcuts);
        preventTextSelection();
        
        // Show activity warning for excessive suspicious behavior
        let warningShown = false;
        function checkSuspiciousActivity() {
            if (!warningShown && isExamActive) {
                const totalSuspicious = activityCounts.tab_switch + activityCounts.copy_attempt + activityCounts.right_click;
                if (totalSuspicious >= 5) {
                    showSecurityWarning('Warning: Multiple suspicious activities detected. Your exam session is being closely monitored.');
                    warningShown = true;
                }
            }
        }
        
        // Check every 30 seconds
        setInterval(checkSuspiciousActivity, 30000);
    }
});

// Setup form navigation handlers
function setupFormNavigation() {
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function() {
            // Set navigation flags for form submission
            console.log('Form submission - setting navigation flags');
            formSubmitting = true;
            isNavigating = true;
            isInternalNavigation = true;
            window.formSubmitting = true;
            window.isNavigating = true;
            
            // Reset flags after navigation is complete - shorter timeout
            setTimeout(() => {
                console.log('Form navigation timeout - clearing flags');
                formSubmitting = false;
                isNavigating = false;
                isInternalNavigation = false;
                // Don't reset window flags here as they're handled by the page-specific scripts
            }, 1000); // Reduced from 1500 to 1000ms
        });
    });
    
    // Handle all navigation links (Edit Answer, Back to Review, etc.)
    const navLinks = document.querySelectorAll('a[href*="question"], a[href*="review"], a[href*="navigate"], .edit-answer-btn');
    navLinks.forEach(link => {
        link.addEventListener('click', function() {
            // Set internal navigation flags
            console.log('Link click - setting internal navigation flags');
            isInternalNavigation = true;
            isNavigating = true;
            window.isNavigating = true;
            window.formSubmitting = true;
            
            // Reset flags after navigation - shorter timeout
            setTimeout(() => {
                console.log('Link navigation timeout - clearing flags');
                isInternalNavigation = false;
                isNavigating = false;
                // Window flags will be reset by the target page
            }, 1000); // Reduced from 1500 to 1000ms
        });
    });
}

// Cleanup on page unload
window.addEventListener('beforeunload', function(e) {
    // Check formSubmitting and isNavigating flags to prevent warnings during normal navigation
    // Only show warning on question pages during exam mode, not on review or other pages
    const isQuestionPage = document.querySelector('.question-card') !== null;
    
    if (isExamMode && isQuestionPage && !window.formSubmitting && !window.isNavigating && !formSubmitting && !isNavigating) {
        // Only show the warning for true page exits, not form submissions or navigation
        stopTimer();
        logActivity('page_unload');
        
        // Show warning only if not submitting a form and on a question page
        const message = 'Are you sure you want to leave? Your progress will be lost.';
        e.returnValue = message;
        return message;
    }
});

// Function to handle exam internal navigation
function setInternalNavigationFlags() {
    console.log('Setting internal navigation flags');
    isInternalNavigation = true;
    isNavigating = true;
    window.isNavigating = true;
    window.formSubmitting = true;
    
    // Clear any existing timeout
    if (navigationTimeout) {
        clearTimeout(navigationTimeout);
    }
    
    // Reset flags after navigation - shorter timeout for internal navigation
    navigationTimeout = setTimeout(() => {
        console.log('Clearing internal navigation flags');
        isInternalNavigation = false;
        isNavigating = false;
        // Window flags will be reset by the target page
    }, 1000); // Reduced from 1500 to 1000ms
}

// Function to stop activity tracking (called when exam is completed)
function stopActivityTracking() {
    isExamActive = false;
    isExamMode = false;
    console.log('Activity tracking stopped. Final counts:', activityCounts);
    
    // Remove event listeners
    document.removeEventListener('visibilitychange', handleVisibilityChange);
    window.removeEventListener('blur', handleWindowBlur);
    window.removeEventListener('focus', handleWindowFocus);
}

// Function to get activity summary (for debugging)
function getActivitySummary() {
    return {
        attempt_id: currentAttemptId,
        is_active: isExamActive,
        activity_counts: activityCounts,
        total_activities: Object.values(activityCounts).reduce((sum, count) => sum + count, 0)
    };
}

// Export functions for global access
window.examJS = {
    initializeExamMonitoring,
    startTimer,
    stopTimer,
    showLoadingSpinner,
    hideLoadingSpinner,
    validateForm,
    startCountdownTimer,
    setInternalNavigationFlags, // Add this for external use
    stopActivityTracking,
    getActivitySummary
};
