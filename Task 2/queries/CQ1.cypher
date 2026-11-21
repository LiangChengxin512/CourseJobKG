MATCH (j:JobPosting {job_id: $job_id})-[:REQUIRES_SKILL]->(s:Skill)
OPTIONAL MATCH (c:Course)-[:TEACHES_SKILL]->(s)
OPTIONAL MATCH (c)-[:REQUIRES_SKILL]->(pre:Skill)
WITH DISTINCT j, s, c, pre ORDER BY coalesce(pre.display_name, pre.pref_name)
WITH j, s, c, collect(coalesce(pre.display_name, pre.pref_name)) AS prerequisites
RETURN j.job_id AS job_id, coalesce(s.display_name, s.pref_name) AS needed_skill,
       s.skill_id AS skill_id, c.course_id AS course_id, c.title AS course, prerequisites
ORDER BY size(prerequisites) DESC, needed_skill, course_id
