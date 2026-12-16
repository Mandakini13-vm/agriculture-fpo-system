# Agriculture FPO System — Data Retention Policy

## 1. Purpose
This policy defines how farmer records are retained and protected.

## 2. Retention Period
Farmer records must be retained for a minimum of seven years from their creation date (`created_at`).

## 3. Soft Deletion
- Deleting a farmer through the application only marks the record as deleted.
- The record remains stored in the database.
- The deletion timestamp is stored in `deleted_at`.
- Soft-deleted records can be restored through the restore endpoint.

## 4. Permanent Deletion
- Automatic permanent deletion is not permitted.
- The database trigger blocks permanent DELETE operations.
- Completion of seven years does not automatically authorize deletion.
- Any future permanent deletion process requires authorized review, applicable legal and business checks, and a verified backup.

## 5. Backup and Recovery
- Database backups must be created and integrity-checked.
- Restore procedures must be tested.
- Backups must be protected from unauthorized access.

## 6. Current Implementation
- Seven-year minimum retention is protected conservatively by blocking all permanent deletion.
- Soft delete and restore functionality are available.
- No automatic purge process is implemented.

## 7. Future Improvements
- Add retention eligibility reporting.
- Define authorized data disposal approval.
- Verify scheduled backups and secure off-site backup storage.
