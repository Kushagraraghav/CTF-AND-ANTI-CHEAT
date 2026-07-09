# Fix: Show Guide to New Users After Login

Status: 🔄 In Progress (0/6)

## Approved Plan Summary
- Session-based new-user detection (no DB changes)
- app.py: Set session flags on register/login, redirect new users to /guide
- overview.html: Optional guide banner

## Steps:
- [ ] 1. Backup current app.py
- [x] 2. Edit app.py register route: Set session['new_user'] = True ✅
- [x] 3. Edit app.py login route: Check new user (solves==0 or session flag) → /guide else /overview ✅
- [x] 4. Add session['showed_guide'] = True after guide redirect ✅
- [ ] 5. Test: New register/login → /guide; reload → /overview
- [ ] 6. Optional: Add promo banner to overview.html; verify no regressions; mark COMPLETE ✅

**Next**: Backup app.py then implement step-by-step.

