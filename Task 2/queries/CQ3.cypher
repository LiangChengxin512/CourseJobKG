MATCH (j:JobPosting)-[:BELONGS_TO_ROLE]->(:RoleCategory {role_id: $role_id})
MATCH (j)-[:REQUIRES_SKILL]->(s:Skill)
WITH s, count(DISTINCT j) AS job_demand_weight
ORDER BY job_demand_weight DESC, s.skill_id LIMIT 5
OPTIONAL MATCH (c:Course)-[:TEACHES_SKILL]->(s)
RETURN coalesce(s.display_name, s.pref_name) AS skill, s.skill_id AS skill_id,
       job_demand_weight, count(DISTINCT c) AS course_count
ORDER BY job_demand_weight DESC, skill_id
