-- Run in MariaDB on the populated database. No signal payloads are read.
-- A recording spans its longest channel, including auxiliary channels.
-- Return NULL for duration if any recording lacks complete channel metadata.
WITH lengths AS (
    SELECT recording_id, COUNT(*) AS channels, SUM(n_samples) AS samples,
           CASE WHEN MIN(n_samples IS NOT NULL AND n_samples > 0 AND fs_hz > 0) = 1
                THEN MAX(n_samples / fs_hz) END AS seconds
    FROM channel
    GROUP BY recording_id
)
SELECT d.acronym AS dataset, dr.version AS `release`,
       COUNT(DISTINCT CASE WHEN r.origin = 'human' THEN r.subject_id END) AS subjects,
       COUNT(*) AS recordings, SUM(r.origin = 'synthetic') AS synthetic_recordings,
       SUM(l.channels) AS channel_instances, SUM(l.samples) AS channel_samples,
       CASE WHEN COUNT(l.seconds) = COUNT(*) THEN ROUND(SUM(l.seconds), 6) END AS recording_seconds,
       CASE WHEN COUNT(l.seconds) = COUNT(*) THEN ROUND(SUM(l.seconds) / 3600, 6) END AS recording_hours
FROM dataset d
JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
LEFT JOIN lengths l USING (recording_id)
GROUP BY d.acronym, dr.version
ORDER BY d.acronym, dr.version;
