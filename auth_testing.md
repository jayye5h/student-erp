# Auth Testing Playbook (BiglypEnroll)

Two methods share one `users` collection (custom `user_id`, never `_id`):
1. Email/password -> POST /api/auth/login sets httpOnly `access_token` (15m) + `refresh_token` (7d) cookies. Bearer access token also accepted.
2. Emergent Google -> frontend redirects to https://auth.emergentagent.com/?redirect=<origin>/app ; returns `#session_id=` ; POST /api/auth/google/session {session_id} -> stores `user_sessions` and sets `session_token` cookie. Only pre-registered emails allowed (403 otherwise).

Simulate a Google session for testing:
```
mongosh test_database --eval "
var u = db.users.findOne({email:'admin@greenfield.demo'});
db.user_sessions.insertOne({user_id:u.user_id, session_token:'test_session_123', expires_at:new Date(Date.now()+7*864e5), created_at:new Date()});"
curl -H "Authorization: Bearer test_session_123" $API/api/auth/me
```
Browser: add cookie `session_token=test_session_123` (domain of app, secure, sameSite None) and open /app.

Brute force: 5 failed logins per ip+email -> 429 for 15 minutes (collection `login_attempts`; clear it between tests).
Credentials in /app/memory/test_credentials.md.
