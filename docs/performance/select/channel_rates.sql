-- Aggregate channel metadata only. A source label can occur more than once
-- per recording or with different rates or units across recordings.
-- Preserve raw unit strings, including marker codes. NULL appears blank in CSV.
SELECT d.acronym AS dataset, dr.version AS `release`, CAST(c.fs_hz AS CHAR) AS fs_hz,
       c.channel_type, c.source_label, c.mapped_label, c.unit,
       c.unit_source, c.unit_confidence, c.unit_reference,
       CASE WHEN d.acronym = 'OpenBMI' THEN
           CASE WHEN SUBSTRING_INDEX(r.part, '-', -1) IN ('pre_rest', 'post_rest') THEN 'rest'
                WHEN SUBSTRING_INDEX(r.part, '-', -1) IN ('train', 'test') THEN 'task'
           END
       END AS signal_scope,
       JSON_UNQUOTE(JSON_EXTRACT(c.details, '$.calibration')) AS calibration,
       COUNT(DISTINCT c.recording_id) AS recordings, COUNT(*) AS channel_instances
FROM dataset d
JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
JOIN channel c USING (recording_id)
GROUP BY d.acronym, dr.version, c.fs_hz, c.channel_type, c.source_label, c.mapped_label,
         c.unit, BINARY c.unit, c.unit_source, c.unit_confidence, c.unit_reference,
         BINARY c.unit_reference, signal_scope, calibration
ORDER BY d.acronym, dr.version, c.fs_hz, c.channel_type, signal_scope DESC, MIN(c.ordinal),
         c.source_label, c.mapped_label, BINARY c.unit, c.unit_source, c.unit_confidence,
         BINARY c.unit_reference, calibration;
