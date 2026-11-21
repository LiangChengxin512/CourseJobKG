MATCH (j:JobPosting {job_id: $job_id})-[:REQUIRES_SKILL]->(s:Skill)
WHERE NOT s.skill_id IN $known_skills
OPTIONAL MATCH (c:Course)-[:TEACHES_SKILL]->(s)
WITH DISTINCT s, c ORDER BY c.course_id
RETURN coalesce(s.display_name, s.pref_name) AS missing_skill, s.skill_id AS skill_id,
       count(c) AS course_count, head(collect(c.title)) AS example_course,
       head(collect(c.course_id)) AS example_course_id
ORDER BY course_count DESC, missing_skill
