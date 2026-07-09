# 4 New CTF Features - Implementation Plan

Status: 🔄 In Progress (0/4)

## Priority Order:
1. Challenge categories filter ✅ Ready (APIs exist)
2. Achievement badges leaderboard
3. Webcam anti-cheat dashboard
4. Export user reports CSV

## 1. Categories Filter (challenges.html)
**Info Gathered**: 
- API /api/categories ✓ 
- /api/challenges/by_category ✓ 
- Current JS search by title/desc

**Plan**:
- templates/challenges.html: Add category dropdown above search
- static/challenges.js: Fetch categories, filter grid client-side (data-category attr)
- Pass categories to template from app.py challenges() 

**Steps**:
- [ ] Edit app.py: Pass categories= to render_template
- [ ] Edit challenges.html: Add <select id='catFilter'>
- [ ] Edit challenges.js: Combo search+category filter
- [ ] Test: Filter shows/hides challenges

## 2. Leaderboard Badges
- Add top3 badges, achievement counts
- DB query achievements per user

## 3. Webcam Dashboard  
- Superadmin: Live alerts, AI scores chart

## 4. Reports CSV
- Admin export: users + stats CSV

Approve → start #1!

