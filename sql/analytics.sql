-- PostgreSQL. Only demonstration portfolio; no research records are mixed.
SELECT status, COUNT(*) AS applications, SUM(amount) AS requested_amount FROM applications GROUP BY status ORDER BY applications DESC;
SELECT COUNT(*) FILTER (WHERE approved)::numeric / NULLIF(COUNT(*),0) AS approval_rate FROM decisions;
SELECT category, COUNT(*) AS assessments, AVG(probability) AS average_estimated_event FROM scoring_results GROUP BY category;
SELECT a.id,a.status,a.amount,i.monthly,d.monthly_payment FROM applications a JOIN income_records i ON i.application_id=a.id JOIN debt_obligations d ON d.application_id=a.id;
SELECT application_id,previous,new,action,created FROM audit_events ORDER BY id;
