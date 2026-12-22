-- Distinct channel sampling frequencies in Hz, including auxiliary signals.
-- The CSV uses semicolons so a list of rates is a single field.
SELECT d.acronym AS dataset, dr.version AS `release`,
       GROUP_CONCAT(DISTINCT c.fs_hz ORDER BY c.fs_hz SEPARATOR ';') AS sampling_rates_hz,
       COUNT(DISTINCT r.recording_id) AS recordings, COUNT(*) AS channel_instances
FROM dataset d
JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
JOIN channel c USING (recording_id)
GROUP BY d.acronym, dr.version
ORDER BY d.acronym, dr.version;
