/**
 * Achievements system JavaScript
 */

// Fetch and display achievements
function loadAchievements() {
    fetch('/api/achievements')
        .then(response => response.json())
        .then(data => {
            if (data.achievements && data.achievements.length > 0) {
                displayAchievements(data.achievements);
            }
        })
        .catch(err => console.error('Failed to load achievements:', err));
}

function displayAchievements(achievements) {
    const container = document.getElementById('achievements-container');
    if (!container) return;
    
    container.innerHTML = '';
    
    achievements.forEach(achievement => {
        const badge = document.createElement('div');
        badge.className = 'achievement-badge';
        badge.innerHTML = `
            <i class="fas fa-trophy"></i>
            <div>
                <strong>${achievement[1]}</strong>
                <small>${new Date(achievement[2]).toLocaleDateString()}</small>
            </div>
        `;
        container.appendChild(badge);
    });
}

// Check for new achievements after solving a challenge
function checkAchievements() {
    setTimeout(() => {
        loadAchievements();
    }, 1000);
}

// Initialize on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', loadAchievements);
} else {
    loadAchievements();
}
