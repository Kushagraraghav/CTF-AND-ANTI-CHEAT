/**
 * Challenge categories and filtering system
 */

let allChallenges = [];
let currentFilter = 'all';
let currentSearch = '';

// Initialize categories
function initCategories() {
    // Load categories from API
    fetch('/api/categories')
        .then(response => response.json())
        .then(data => {
            if (data.categories && data.categories.length > 0) {
                renderCategoryFilters(data.categories);
            }
        })
        .catch(err => console.error('Failed to load categories:', err));
}

function renderCategoryFilters(categories) {
    const container = document.getElementById('category-filters');
    if (!container) return;
    
    categories.forEach(category => {
        const btn = document.createElement('button');
        btn.className = 'filter-btn';
        btn.textContent = category;
        btn.dataset.category = category;
        btn.onclick = () => filterByCategory(category);
        container.appendChild(btn);
    });
}

function filterByCategory(category) {
    currentFilter = category;
    applyFilters();
}

function searchChallenges(query) {
    currentSearch = query.toLowerCase();
    applyFilters();
}

function applyFilters() {
    const challenges = document.querySelectorAll('.challenge-box');
    
    challenges.forEach(challenge => {
        const name = challenge.dataset.name || '';
        const difficulty = challenge.dataset.difficulty || '';
        const solved = challenge.dataset.solved === 'true';
        const categories = challenge.dataset.categories || '';
        
        let show = true;
        
        // Search filter
        if (currentSearch && !name.includes(currentSearch)) {
            show = false;
        }
        
        // Category filter
        if (currentFilter !== 'all' && currentFilter !== 'solved' && currentFilter !== 'unsolved') {
            if (!categories.includes(currentFilter)) {
                show = false;
            }
        }
        
        // Solved/Unsolved filter
        if (currentFilter === 'solved' && !solved) {
            show = false;
        }
        if (currentFilter === 'unsolved' && solved) {
            show = false;
        }
        
        // Difficulty filter
        if (['easy', 'medium', 'hard'].includes(currentFilter)) {
            if (difficulty !== currentFilter) {
                show = false;
            }
        }
        
        challenge.style.display = show ? 'block' : 'none';
    });
}

// Initialize on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCategories);
} else {
    initCategories();
}
