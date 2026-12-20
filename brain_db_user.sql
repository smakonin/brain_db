-- Run as the administrator after brain_db.sql. Requires a Linux account
-- called brain_loader. No password or other secret belongs in this file.
CREATE USER 'brain_loader'@'localhost' IDENTIFIED VIA unix_socket;
GRANT SELECT, INSERT ON `brain\_db`.* TO 'brain_loader'@'localhost';
GRANT UPDATE (n_samples) ON `brain_db`.`channel` TO 'brain_loader'@'localhost';
