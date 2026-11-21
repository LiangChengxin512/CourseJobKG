MATCH (b:Course {difficulty: 'Beginner'})-[:TEACHES_SKILL]->(s:Skill)
MATCH (a:Course {difficulty: 'Advanced'})-[:REQUIRES_SKILL]->(s)
WHERE NOT EXISTS { MATCH (b)-[:REQUIRES_SKILL]->(:Skill) }
WITH DISTINCT b, s, a ORDER BY a.course_id
RETURN b.course_id AS beginner_id, b.title AS beginner_course,
       coalesce(s.display_name, s.pref_name) AS bridge_skill, s.skill_id AS skill_id,
       count(a) AS advanced_course_count, head(collect(a.title)) AS example_advanced,
       head(collect(a.course_id)) AS advanced_id
ORDER BY advanced_course_count DESC, beginner_id, skill_id
