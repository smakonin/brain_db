-- MariaDB. Run separately from timing tests because this reads all signal payloads.
-- Each NumPy dtype ends with the number of bytes per sample (e.g. <f8 uses 8).
-- Leave size and ratio NULL for a release with an unrecognized numeric type.
WITH per_recording AS (
    SELECT recording_id, SUM(n_samples) AS channel_samples, COUNT(*) AS signal_blocks,
           SUM(OCTET_LENGTH(payload)) AS compressed_bytes,
           SUM(CASE WHEN dtype REGEXP BINARY '^[<>|=][iuf](1|2|4|8|16)$'
                    THEN n_samples * CAST(SUBSTRING(dtype, 3) AS UNSIGNED)
                    ELSE 0 END) AS uncompressed_bytes,
           MIN(dtype REGEXP BINARY '^[<>|=][iuf](1|2|4|8|16)$') AS known_widths
    FROM signal_block
    GROUP BY recording_id
), per_release AS (
    SELECT release_id, COUNT(*) AS recordings, SUM(channel_samples) AS channel_samples,
           SUM(signal_blocks) AS signal_blocks, SUM(compressed_bytes) AS compressed_signal_bytes,
           CASE WHEN MIN(known_widths) = 1 THEN SUM(uncompressed_bytes) END AS uncompressed_signal_bytes
    FROM per_recording JOIN recording USING (recording_id)
    GROUP BY release_id
)
SELECT d.acronym AS dataset, dr.version AS `release`, recordings, channel_samples, signal_blocks,
       compressed_signal_bytes, ROUND(compressed_signal_bytes / 1048576.0, 2) AS compressed_signal_mib,
       uncompressed_signal_bytes, ROUND(uncompressed_signal_bytes / 1048576.0, 2) AS uncompressed_signal_mib,
       ROUND(CAST(uncompressed_signal_bytes AS DECIMAL(38,8)) / NULLIF(compressed_signal_bytes, 0), 6) AS compression_ratio,
       ROUND(100 * (CAST(uncompressed_signal_bytes AS DECIMAL(38,8)) - compressed_signal_bytes)
             / NULLIF(uncompressed_signal_bytes, 0), 6) AS storage_savings_pct
FROM per_release
JOIN dataset_release dr USING (release_id)
JOIN dataset d USING (dataset_id)
ORDER BY d.acronym, dr.version;
