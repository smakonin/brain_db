-- MariaDB. Run after import, separately from latency benchmarks.
-- This reads all signal payloads. Only aggregate measurements are returned.
-- Sum each block once before joining the recording and release metadata.
SELECT d.acronym AS dataset, dr.version AS `release`,
       COUNT(*) AS recordings,
       SUM(b.channel_samples) AS channel_samples,
       SUM(b.signal_blocks) AS signal_blocks,
       SUM(b.compressed_bytes) AS compressed_signal_bytes,
       ROUND(SUM(b.compressed_bytes) / 1048576.0, 2) AS compressed_signal_mib
FROM (
    SELECT recording_id, SUM(n_samples) AS channel_samples,
           COUNT(*) AS signal_blocks, SUM(OCTET_LENGTH(payload)) AS compressed_bytes
    FROM signal_block
    GROUP BY recording_id
) AS b
JOIN recording r USING (recording_id)
JOIN dataset_release dr USING (release_id)
JOIN dataset d USING (dataset_id)
GROUP BY d.acronym, dr.version
ORDER BY d.acronym, dr.version;
