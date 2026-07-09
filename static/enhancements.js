/**
 * Comprehensive enhancements JavaScript for CTF platform
 * Includes: Tab switching detection, browser fingerprinting, copy/paste monitoring, etc.
 */

// Tab switching detection
let tabSwitchCount = 0;
let lastVisibilityChange = Date.now();
let currentChallengeId = null;

document.addEventListener('visibilitychange', function() {
    if (document.hidden) {
        tabSwitchCount++;
        lastVisibilityChange = Date.now();
        
        // Log tab switch
        if (currentChallengeId) {
            fetch('/api/log_tab_switch', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    challenge_id: currentChallengeId,
                    count: tabSwitchCount
                })
            }).catch(err => console.error('Tab switch logging failed:', err));
        }
        
        // Show warning after 3 switches
        if (tabSwitchCount >= 3) {
            showWarning('Tab switching detected! Please stay on the challenge page.');
        }
    }
});

// Copy/paste monitoring
let pasteCount = 0;
let copyCount = 0;

document.addEventListener('paste', function(e) {
    pasteCount++;
    logViolation('paste', 'Paste detected', 5);
    
    if (pasteCount > 2) {
        showWarning('Copy/paste is not allowed during challenges!');
    }
});

document.addEventListener('copy', function(e) {
    copyCount++;
    logViolation('copy', 'Copy detected', 5);
});

// Browser fingerprinting
function collectBrowserFingerprint() {
    const fingerprint = {
        screen: `${screen.width}x${screen.height}`,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        language: navigator.language,
        platform: navigator.platform,
        userAgent: navigator.userAgent,
        cookieEnabled: navigator.cookieEnabled,
        doNotTrack: navigator.doNotTrack,
        hardwareConcurrency: navigator.hardwareConcurrency || 'unknown',
        maxTouchPoints: navigator.maxTouchPoints || 0
    };
    
    fetch('/api/fingerprint', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(fingerprint)
    }).catch(err => console.error('Fingerprint logging failed:', err));
}

// Initialize fingerprinting on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', collectBrowserFingerprint);
} else {
    collectBrowserFingerprint();
}

// Right-click and context menu prevention
document.addEventListener('contextmenu', function(e) {
    e.preventDefault();
    showWarning('Right-click is disabled during challenges!');
    return false;
});

// Disable common keyboard shortcuts
document.addEventListener('keydown', function(e) {
    // Disable F12, Ctrl+Shift+I, Ctrl+Shift+J, Ctrl+U, Ctrl+S
    if (e.key === 'F12' || 
        (e.ctrlKey && e.shiftKey && (e.key === 'I' || e.key === 'J')) ||
        (e.ctrlKey && e.key === 'u') ||
        (e.ctrlKey && e.key === 's')) {
        e.preventDefault();
        showWarning('Developer tools and shortcuts are disabled!');
        return false;
    }
});

// Print screen detection (basic)
document.addEventListener('keyup', function(e) {
    if (e.key === 'PrintScreen') {
        navigator.clipboard.writeText('').then(() => {
            showWarning('Screenshot detected!');
            logViolation('screenshot', 'Screenshot attempt', 20);
        });
    }
});

// Helper function to show warnings
function showWarning(message) {
    if (typeof showToast === 'function') {
        showToast(message, 'warning');
    } else {
        alert(message);
    }
}

// Helper function to log violations
function logViolation(type, reason, riskScore) {
    fetch('/log_violation', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            type: type,
            reason: reason,
            risk_score: riskScore
        })
    }).catch(err => console.error('Violation logging failed:', err));
}

// Set current challenge ID (called from challenges page)
window.setCurrentChallenge = function(challengeId) {
    currentChallengeId = challengeId;
};

// Export functions for use in other scripts
window.enhancements = {
    setCurrentChallenge: function(id) {
        currentChallengeId = id;
    },
    getTabSwitchCount: function() {
        return tabSwitchCount;
    },
    resetCounters: function() {
        tabSwitchCount = 0;
        pasteCount = 0;
        copyCount = 0;
    }
};
