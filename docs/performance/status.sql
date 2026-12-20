-- Run in the MariaDB viewer. Returns counts for all fifteen collections,
-- including ones with no committed recordings. No schema changes.
-- Count matches are a progress check. Reconcile the source manifests separately.
WITH planned (seq, acronym, target_recordings) AS (
    SELECT 1, 'BCICIV_1', 14
    UNION ALL SELECT 2, 'BCICIV_2a', 18
    UNION ALL SELECT 3, 'BCICIV_2b', 45
    UNION ALL SELECT 4, 'BCICIV_3', 467
    UNION ALL SELECT 5, 'BCICIV_4', 6
    UNION ALL SELECT 6, 'EEGMMI', 1526
    UNION ALL SELECT 7, 'CHB-MIT', 686
    UNION ALL SELECT 8, 'DEAP', NULL
    UNION ALL SELECT 9, 'SEED', NULL
    UNION ALL SELECT 10, 'Sleep-EDF', 197
    UNION ALL SELECT 11, 'TUEG', NULL
    UNION ALL SELECT 12, 'HGD', 28
    UNION ALL SELECT 13, 'DREAMER', NULL
    UNION ALL SELECT 14, 'TUSZ', NULL
    UNION ALL SELECT 15, 'OpenBMI', NULL
), inventory AS (
    SELECT d.acronym, dr.version, COUNT(DISTINCT r.subject_id) AS subject_codes,
           COUNT(r.recording_id) AS recordings
    FROM brain_db.dataset d
    JOIN brain_db.dataset_release dr ON dr.dataset_id = d.dataset_id
    JOIN brain_db.recording r ON r.release_id = dr.release_id
    GROUP BY d.acronym, dr.version
), progress AS (
    SELECT p.seq, p.acronym, i.version,
           COALESCE(i.subject_codes, 0) AS subject_codes,
           COALESCE(i.recordings, 0) AS recordings,
           CASE WHEN p.acronym = 'DEAP' AND i.version = 'kaggle-harshilgupta28-v1-subset'
                THEN 480 ELSE p.target_recordings END AS target
    FROM planned p LEFT JOIN inventory i ON i.acronym = p.acronym
)
SELECT acronym, version, subject_codes, recordings, target,
       CASE WHEN recordings = 0 THEN 'No recordings committed'
            WHEN target IS NULL THEN 'Check source manifest'
            WHEN recordings < target THEN 'Partial'
            WHEN recordings > target THEN 'Review count'
            WHEN acronym = 'DEAP' THEN 'Subset count reached'
            ELSE 'Target count reached' END AS import_status
FROM progress ORDER BY seq, version;
