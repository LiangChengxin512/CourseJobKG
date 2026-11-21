MATCH (c:Course)-[:TEACHES_SKILL]->(learned:Skill)
WHERE c.course_id IN $courses
WITH collect(DISTINCT learned.skill_id) AS learned_ids
MATCH (j:JobPosting)-[:REQUIRES_SKILL]->(s:Skill)
WITH DISTINCT learned_ids, j, s ORDER BY s.skill_id
WITH j, collect(s) AS required, learned_ids
WITH j, required, [s IN required WHERE s.skill_id IN learned_ids] AS matched
WHERE 5 * size(matched) >= 4 * size(required)
RETURN j.job_id AS job_id, j.title AS job, size(matched) AS matched_count,
       size(required) AS required_count, round(100.0 * size(matched) / size(required), 2) AS match_percent,
       [s IN matched | coalesce(s.display_name,s.pref_name)] AS matched_skills,
       [s IN required WHERE NOT s IN matched | coalesce(s.display_name,s.pref_name)] AS missing_skills
ORDER BY required_count DESC, matched_count DESC, job_id
