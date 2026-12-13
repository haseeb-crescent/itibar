WITH controversy AS (
SELECT distinct family,case_id,dispute,unnest(defects) defect FROM critics
), joined AS (
SELECT c.family,c.case_id,c.dispute,c.defect,
   count(distinct r.sanad_id) FILTER (WHERE r.lvl='P') raised,
   count(distinct r.sanad_id) FILTER (WHERE r.lvl<>'P') stopped,
   count(distinct r.sanad_id) FILTER (WHERE r.lvl<>'P' AND len(path)>1 AND len(path)=list_count(path) AND r.speaker=path[-1]) complete,
   count(distinct r.sanad_id) FILTER (WHERE r.lvl<>'P' AND len(path)>1 AND len(path)=list_count(path) AND r.speaker=path[-1] AND vc.version NOT IN ('unsettled','other','tie') AND NOT vc.copy) assigned
FROM controversy c LEFT JOIN routes r USING(family)
LEFT JOIN vc ON vc.sanad_id=r.sanad_id AND vc.case_id=c.case_id AND vc.dispute=c.dispute AND vc.labelset='final'
WHERE c.defect IN ('raf_waqf','wasl_irsal') GROUP BY ALL)
SELECT defect,count(*) disputes,countif(raised>0) raised,countif(stopped>0) stopped,countif(complete>0) complete,countif(assigned>0) assigned FROM joined GROUP BY ALL ORDER BY 1
